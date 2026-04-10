from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.integration import (
    configure_evolution_webhook,
    extract_from_me,
    extract_instance_name,
    extract_message_id,
    extract_message_text,
    extract_user_id,
    is_evolution_message_event,
    send_evolution_text_message,
)
from app.services import (
    CATEGORY_LABELS,
    build_summary_payload,
    create_transaction,
    export_transactions_csv,
    get_dashboard_data,
    get_monthly_statistics,
    is_message_processed,
    list_transactions_for_period,
    mark_message_processed,
    process_user_message,
)
from app.settings import settings


router = APIRouter()


class TransactionCreate(BaseModel):
    user_id: str = Field(..., min_length=1)
    amount: Decimal = Field(..., gt=0)
    category: str = Field(..., min_length=1)
    description: str = Field(default="Sem descricao")


class WhatsAppMessagePayload(BaseModel):
    user_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    source: str = Field(default="whatsapp")


class EvolutionSetupPayload(BaseModel):
    instance_name: str | None = None
    webhook_url: str | None = None


@router.get("/health")
def healthcheck() -> dict:
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": settings.app_env,
    }


@router.post("/webhook/whatsapp")
def receive_whatsapp_message(payload: WhatsAppMessagePayload, db: Session = Depends(get_db)) -> dict:
    return process_user_message(db=db, user_id=payload.user_id, message=payload.message)


@router.post("/webhook/evolution")
async def receive_evolution_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_webhook_secret: str | None = Header(default=None),
) -> dict:
    if settings.evolution_webhook_secret and x_webhook_secret != settings.evolution_webhook_secret:
        raise HTTPException(status_code=401, detail="Webhook secret invalido.")

    payload: dict[str, Any] = await request.json()

    if not is_evolution_message_event(payload) and "message" not in payload and "data" not in payload:
        return {"status": "ignored", "reason": "unsupported_event"}

    if extract_from_me(payload):
        return {"status": "ignored", "reason": "from_me"}

    user_id = extract_user_id(payload)
    message_text = extract_message_text(payload)
    instance_name = extract_instance_name(payload)
    message_id = extract_message_id(payload)

    if not user_id or not message_text:
        raise HTTPException(status_code=400, detail="Payload da Evolution sem dados suficientes.")

    if message_id and is_message_processed(db=db, message_id=message_id):
        return {"status": "ignored", "reason": "duplicate_message"}

    result = process_user_message(db=db, user_id=user_id, message=message_text)

    if message_id:
        mark_message_processed(db=db, message_id=message_id)
    outbound_status = "skipped"
    outbound_data: dict[str, Any] | None = None

    if settings.evolution_auto_reply and result.get("message"):
        try:
            outbound_data = send_evolution_text_message(
                number=user_id,
                text=result["message"],
                instance_name=instance_name,
            )
            outbound_status = "sent"
        except RuntimeError:
            outbound_status = "not_configured"
        except httpx.HTTPError as exc:
            outbound_status = "failed"
            outbound_data = {"error": str(exc)}

    return {
        "status": "processed",
        "instance": instance_name or settings.evolution_instance,
        "input": {"user_id": user_id, "message": message_text},
        "result": result,
        "outbound": {"status": outbound_status, "data": outbound_data},
    }


@router.post("/transactions")
def create_transaction_endpoint(payload: TransactionCreate, db: Session = Depends(get_db)) -> dict:
    normalized_category = payload.category.strip().lower()
    if normalized_category not in CATEGORY_LABELS:
        raise HTTPException(status_code=400, detail="Categoria invalida.")

    transaction = create_transaction(
        db=db,
        user_id=payload.user_id,
        amount=payload.amount,
        category=normalized_category,
        description=payload.description,
    )
    return {
        "id": transaction.id,
        "user_id": transaction.user_id,
        "amount": float(transaction.amount),
        "category": transaction.category,
        "category_label": CATEGORY_LABELS[transaction.category],
        "description": transaction.description,
        "timestamp": transaction.timestamp.isoformat(),
    }


@router.get("/summary")
def get_summary(
    user_id: str = Query(..., min_length=1),
    period: str = Query("month", pattern="^(today|week|month)$"),
    db: Session = Depends(get_db),
) -> dict:
    transactions = list_transactions_for_period(db=db, user_id=user_id, period=period)
    return build_summary_payload(transactions=transactions, period=period)


@router.get("/statistics/monthly")
def monthly_statistics(user_id: str = Query(..., min_length=1), db: Session = Depends(get_db)) -> dict:
    return get_monthly_statistics(db=db, user_id=user_id)


@router.get("/categories")
def list_categories() -> dict:
    return {"categories": CATEGORY_LABELS}


@router.get("/dashboard")
def dashboard(user_id: str = Query(..., min_length=1), db: Session = Depends(get_db)) -> dict:
    return get_dashboard_data(db=db, user_id=user_id)


@router.get("/transactions/export")
def export_transactions(user_id: str = Query(..., min_length=1), db: Session = Depends(get_db)) -> PlainTextResponse:
    csv_content = export_transactions_csv(db=db, user_id=user_id)
    headers = {"Content-Disposition": f'attachment; filename="transactions-{user_id}.csv"'}
    return PlainTextResponse(content=csv_content, media_type="text/csv", headers=headers)


@router.post("/integrations/evolution/setup")
def setup_evolution_webhook(payload: EvolutionSetupPayload) -> dict:
    webhook_url = payload.webhook_url or f"{settings.app_base_url}/webhook/evolution"
    try:
        provider_response = configure_evolution_webhook(
            webhook_url=webhook_url,
            instance_name=payload.instance_name,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao configurar webhook: {exc}") from exc

    return {
        "message": "Webhook da Evolution configurado com sucesso.",
        "webhook_url": webhook_url,
        "instance_name": payload.instance_name or settings.evolution_instance,
        "provider_response": provider_response,
    }
