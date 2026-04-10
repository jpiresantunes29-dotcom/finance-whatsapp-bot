import csv
import io
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ProcessedMessage, Transaction
from app.parser import ParsedMessage, parse_message

BRT = timezone(timedelta(hours=-3))


CATEGORY_LABELS = {
    "alimentacao": "Alimentação",
    "transporte": "Transporte",
    "lazer": "Lazer",
    "mercado": "Mercado",
    "contas": "Contas",
    "outros": "Outros",
}


def format_currency(value: Decimal | float) -> str:
    amount = Decimal(value).quantize(Decimal("0.01"))
    inteiro, decimal = f"{amount:.2f}".split(".")
    return f"R${inteiro},{decimal}"


def create_transaction(
    db: Session,
    user_id: str,
    amount: Decimal,
    category: str,
    description: str,
) -> Transaction:
    transaction = Transaction(
        user_id=user_id,
        amount=amount,
        category=category,
        description=description,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


def resolve_period_range(period: str) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    now_brt = now.astimezone(BRT)

    if period == "today":
        start_brt = datetime(now_brt.year, now_brt.month, now_brt.day, tzinfo=BRT)
    elif period == "week":
        start_brt = datetime(now_brt.year, now_brt.month, now_brt.day, tzinfo=BRT) - timedelta(
            days=now_brt.weekday()
        )
    else:
        start_brt = datetime(now_brt.year, now_brt.month, 1, tzinfo=BRT)

    return start_brt.astimezone(timezone.utc), now


def list_transactions_for_period(db: Session, user_id: str, period: str) -> list[Transaction]:
    start, end = resolve_period_range(period)
    query = (
        select(Transaction)
        .where(Transaction.user_id == user_id)
        .where(Transaction.timestamp >= start)
        .where(Transaction.timestamp <= end)
        .order_by(Transaction.timestamp.desc())
    )
    return list(db.scalars(query))


def build_summary_payload(transactions: list[Transaction], period: str) -> dict:
    totals_by_category: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    totals_by_day: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    grand_total = Decimal("0.00")

    for transaction in transactions:
        amount = Decimal(transaction.amount)
        totals_by_category[transaction.category] += amount
        totals_by_day[transaction.timestamp.astimezone(BRT).date().isoformat()] += amount
        grand_total += amount

    category_summary = [
        {
            "category": category,
            "label": CATEGORY_LABELS.get(category, category.title()),
            "total": float(total),
        }
        for category, total in sorted(
            totals_by_category.items(),
            key=lambda item: item[1],
            reverse=True,
        )
    ]

    daily_summary = [
        {"date": date, "total": float(total)}
        for date, total in sorted(totals_by_day.items(), reverse=True)
    ]

    return {
        "period": period,
        "total": float(grand_total),
        "by_category": category_summary,
        "by_day": daily_summary,
        "transaction_count": len(transactions),
    }


def build_summary_text(period: str, payload: dict) -> str:
    period_label = {
        "today": "hoje",
        "week": "esta semana",
        "month": "este mês",
        "categories": "por categoria",
    }.get(period, "selecionado")

    if payload["transaction_count"] == 0:
        return f"Nenhum gasto encontrado para {period_label}."

    lines = [f"Gastos de {period_label}:"]
    for category in payload["by_category"]:
        lines.append(f"{category['label']}: {format_currency(category['total'])}")
    lines.append(f"Total: {format_currency(payload['total'])}")
    return "\n".join(lines)


def process_user_message(db: Session, user_id: str, message: str) -> dict:
    parsed: ParsedMessage = parse_message(message)

    if parsed.kind == "transaction" and parsed.amount is not None and parsed.category is not None:
        transaction = create_transaction(
            db=db,
            user_id=user_id,
            amount=parsed.amount,
            category=parsed.category,
            description=parsed.description or "Sem descrição",
        )
        response_text = (
            f"Gasto registrado: {CATEGORY_LABELS.get(transaction.category, transaction.category.title())}"
            f" - {format_currency(transaction.amount)}"
        )
        return {
            "type": "transaction",
            "message": response_text,
            "transaction": {
                "id": transaction.id,
                "user_id": transaction.user_id,
                "amount": float(transaction.amount),
                "category": transaction.category,
                "description": transaction.description,
                "timestamp": transaction.timestamp.isoformat(),
            },
            "parsed": asdict(parsed),
        }

    if parsed.kind == "summary" and parsed.period is not None:
        period = "month" if parsed.period == "categories" else parsed.period
        transactions = list_transactions_for_period(db=db, user_id=user_id, period=period)
        payload = build_summary_payload(transactions, period=period)
        response_text = build_summary_text(period=parsed.period, payload=payload)
        return {
            "type": "summary",
            "message": response_text,
            "summary": payload,
            "parsed": asdict(parsed),
        }

    return {
        "type": "help",
        "message": (
            "Não entendi sua mensagem. Envie algo como 'café 12', 'uber 40', "
            "'hoje', 'semana', 'mês' ou 'categorias'."
        ),
        "parsed": asdict(parsed),
    }


def export_transactions_csv(db: Session, user_id: str) -> str:
    query = (
        select(Transaction)
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.timestamp.desc())
    )
    transactions = list(db.scalars(query))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "user_id", "amount", "category", "description", "timestamp"])
    for transaction in transactions:
        writer.writerow(
            [
                transaction.id,
                transaction.user_id,
                f"{Decimal(transaction.amount):.2f}",
                transaction.category,
                transaction.description,
                transaction.timestamp.isoformat(),
            ]
        )
    return output.getvalue()


def is_message_processed(db: Session, message_id: str) -> bool:
    return db.get(ProcessedMessage, message_id) is not None


def mark_message_processed(db: Session, message_id: str) -> None:
    db.add(ProcessedMessage(message_id=message_id))
    db.commit()


def get_monthly_statistics(db: Session, user_id: str) -> dict:
    now_brt = datetime.now(timezone.utc).astimezone(BRT)
    start = datetime(now_brt.year, now_brt.month, 1, tzinfo=BRT).astimezone(timezone.utc)

    transactions = list_transactions_for_period(db=db, user_id=user_id, period="month")
    summary = build_summary_payload(transactions, period="month")

    average_ticket = (
        Decimal(str(summary["total"])) / Decimal(summary["transaction_count"])
        if summary["transaction_count"]
        else Decimal("0.00")
    )

    return {
        "month": start.strftime("%Y-%m"),
        "total": summary["total"],
        "transaction_count": summary["transaction_count"],
        "average_ticket": float(average_ticket.quantize(Decimal("0.01"))),
        "top_category": summary["by_category"][0] if summary["by_category"] else None,
        "daily_totals": summary["by_day"],
        "category_totals": summary["by_category"],
    }


def get_dashboard_data(db: Session, user_id: str) -> dict:
    month_stats = get_monthly_statistics(db=db, user_id=user_id)

    recent_query = (
        select(Transaction)
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.timestamp.desc())
        .limit(5)
    )
    recent_transactions = list(db.scalars(recent_query))

    total_all_time = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(Transaction.user_id == user_id)
    )

    return {
        "user_id": user_id,
        "all_time_total": float(total_all_time or 0),
        "monthly_stats": month_stats,
        "recent_transactions": [
            {
                "id": transaction.id,
                "amount": float(transaction.amount),
                "category": transaction.category,
                "description": transaction.description,
                "timestamp": transaction.timestamp.isoformat(),
            }
            for transaction in recent_transactions
        ],
    }

