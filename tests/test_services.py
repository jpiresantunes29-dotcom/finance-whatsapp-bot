from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.services import (
    BRT,
    build_summary_payload,
    build_summary_text,
    create_transaction,
    format_currency,
    is_message_processed,
    list_transactions_for_period,
    mark_message_processed,
    process_user_message,
    resolve_period_range,
)

USER = "5511999990000"


class TestFormatCurrency:
    def test_whole_number(self):
        assert format_currency(Decimal("12.00")) == "R$12,00"

    def test_decimal(self):
        assert format_currency(Decimal("35.50")) == "R$35,50"

    def test_large(self):
        assert format_currency(Decimal("1234.56")) == "R$1234,56"


class TestResolvePeriodRange:
    def test_today_aligns_with_brt_midnight(self):
        start, end = resolve_period_range("today")
        now_brt = datetime.now(timezone.utc).astimezone(BRT)
        expected_start = datetime(now_brt.year, now_brt.month, now_brt.day, tzinfo=BRT).astimezone(
            timezone.utc
        )
        assert start == expected_start

    def test_end_is_close_to_now(self):
        start, end = resolve_period_range("today")
        delta = datetime.now(timezone.utc) - end
        assert abs(delta.total_seconds()) < 2

    def test_week_start_is_monday(self):
        start, _ = resolve_period_range("week")
        start_brt = start.astimezone(BRT)
        # weekday() == 0 means Monday
        assert start_brt.weekday() == 0

    def test_month_start_is_first(self):
        start, _ = resolve_period_range("month")
        start_brt = start.astimezone(BRT)
        assert start_brt.day == 1
        assert start_brt.hour == 0
        assert start_brt.minute == 0


class TestCreateTransaction:
    def test_creates_and_returns(self, db):
        tx = create_transaction(db, USER, Decimal("15.00"), "alimentacao", "cafe")
        assert tx.id is not None
        assert float(tx.amount) == 15.0
        assert tx.category == "alimentacao"
        assert tx.description == "cafe"
        assert tx.user_id == USER

    def test_timestamp_is_recent(self, db):
        before = datetime.now(timezone.utc).replace(tzinfo=None)
        tx = create_transaction(db, USER, Decimal("10.00"), "outros", "teste")
        # SQLite strips tzinfo on retrieval; compare naive datetimes.
        ts = tx.timestamp.replace(tzinfo=None) if tx.timestamp.tzinfo else tx.timestamp
        assert ts >= before


class TestListTransactionsForPeriod:
    def test_returns_transactions_in_period(self, db):
        create_transaction(db, USER, Decimal("10.00"), "alimentacao", "cafe")
        txs = list_transactions_for_period(db, USER, "today")
        assert len(txs) == 1

    def test_filters_by_user(self, db):
        create_transaction(db, USER, Decimal("10.00"), "alimentacao", "cafe")
        txs = list_transactions_for_period(db, "outro_usuario", "today")
        assert len(txs) == 0

    def test_empty_period(self, db):
        txs = list_transactions_for_period(db, USER, "today")
        assert txs == []


class TestBuildSummaryPayload:
    def test_grand_total(self, db):
        create_transaction(db, USER, Decimal("10.00"), "alimentacao", "cafe")
        create_transaction(db, USER, Decimal("40.00"), "transporte", "uber")
        txs = list_transactions_for_period(db, USER, "today")
        payload = build_summary_payload(txs, "today")
        assert payload["total"] == pytest.approx(50.0)
        assert payload["transaction_count"] == 2

    def test_by_category(self, db):
        create_transaction(db, USER, Decimal("10.00"), "alimentacao", "cafe")
        create_transaction(db, USER, Decimal("5.00"), "alimentacao", "lanche")
        txs = list_transactions_for_period(db, USER, "today")
        payload = build_summary_payload(txs, "today")
        alimentacao = next(c for c in payload["by_category"] if c["category"] == "alimentacao")
        assert alimentacao["total"] == pytest.approx(15.0)

    def test_empty_list(self):
        payload = build_summary_payload([], "today")
        assert payload["total"] == 0.0
        assert payload["transaction_count"] == 0
        assert payload["by_category"] == []


class TestBuildSummaryText:
    def test_no_transactions(self):
        payload = build_summary_payload([], "today")
        text = build_summary_text("today", payload)
        assert "Nenhum gasto" in text

    def test_with_transactions(self, db):
        create_transaction(db, USER, Decimal("12.00"), "alimentacao", "cafe")
        txs = list_transactions_for_period(db, USER, "today")
        payload = build_summary_payload(txs, "today")
        text = build_summary_text("today", payload)
        assert "hoje" in text
        assert "R$12,00" in text or "12" in text


class TestProcessUserMessage:
    def test_transaction_message(self, db):
        result = process_user_message(db=db, user_id=USER, message="cafe 12")
        assert result["type"] == "transaction"
        assert "Gasto registrado" in result["message"]
        assert "Alimentação" in result["message"]

    def test_transaction_stores_in_db(self, db):
        process_user_message(db=db, user_id=USER, message="uber 40")
        txs = list_transactions_for_period(db, USER, "today")
        assert len(txs) == 1
        assert float(txs[0].amount) == 40.0

    def test_summary_hoje(self, db):
        result = process_user_message(db=db, user_id=USER, message="hoje")
        assert result["type"] == "summary"

    def test_summary_semana(self, db):
        result = process_user_message(db=db, user_id=USER, message="semana")
        assert result["type"] == "summary"

    def test_summary_mes(self, db):
        result = process_user_message(db=db, user_id=USER, message="mes")
        assert result["type"] == "summary"

    def test_unknown_returns_help(self, db):
        result = process_user_message(db=db, user_id=USER, message="olá tudo bem")
        assert result["type"] == "help"
        assert "Não entendi" in result["message"]


class TestIdempotency:
    def test_new_message_not_processed(self, db):
        assert not is_message_processed(db, "msg-abc-123")

    def test_mark_then_check(self, db):
        mark_message_processed(db, "msg-xyz-456")
        assert is_message_processed(db, "msg-xyz-456")

    def test_different_ids_are_independent(self, db):
        mark_message_processed(db, "msg-1")
        assert not is_message_processed(db, "msg-2")
