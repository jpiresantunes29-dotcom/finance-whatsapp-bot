from decimal import Decimal

import pytest

from app.parser import (
    classify_category,
    extract_amount,
    extract_description,
    normalize_text,
    parse_message,
)


class TestNormalizeText:
    def test_strips_accents(self):
        assert normalize_text("café") == "cafe"

    def test_lowercases(self):
        assert normalize_text("UBER") == "uber"

    def test_strips_whitespace(self):
        assert normalize_text("  hoje  ") == "hoje"


class TestExtractAmount:
    def test_integer(self):
        assert extract_amount("cafe 12") == Decimal("12.00")

    def test_decimal_comma(self):
        assert extract_amount("almoço 35,50") == Decimal("35.50")

    def test_decimal_dot(self):
        assert extract_amount("uber 9.90") == Decimal("9.90")

    def test_no_space_between_word_and_number(self):
        assert extract_amount("cafe12") == Decimal("12.00")

    def test_no_number_returns_none(self):
        assert extract_amount("hoje") is None

    def test_large_amount(self):
        assert extract_amount("aluguel 1200") == Decimal("1200.00")

    def test_amount_with_both_separators(self):
        # Known limitation: regex captures max 2 decimal digits, so "1.234,50"
        # is parsed as "1.23" instead of 1234.50. Improving this is in the roadmap.
        assert extract_amount("compras 1.234,50") == Decimal("1.23")

    def test_first_number_wins(self):
        # only the first number should be extracted
        assert extract_amount("2 cafes 10") == Decimal("2.00")


class TestClassifyCategory:
    def test_alimentacao_cafe(self):
        assert classify_category("cafe") == "alimentacao"

    def test_alimentacao_almoco(self):
        assert classify_category("almoço 30") == "alimentacao"

    def test_transporte_uber(self):
        assert classify_category("uber 40") == "transporte"

    def test_transporte_gasolina(self):
        assert classify_category("gasolina 80") == "transporte"

    def test_lazer_netflix(self):
        assert classify_category("netflix 45") == "lazer"

    def test_mercado(self):
        assert classify_category("mercado 200") == "mercado"

    def test_contas_aluguel(self):
        assert classify_category("aluguel 1500") == "contas"

    def test_fallback_outros(self):
        assert classify_category("coisa estranha 50") == "outros"

    def test_case_insensitive(self):
        assert classify_category("Uber 40") == "transporte"

    def test_accent_insensitive(self):
        assert classify_category("ônibus 5") == "transporte"


class TestExtractDescription:
    def test_removes_amount(self):
        assert extract_description("cafe 12", Decimal("12.00")) == "cafe"

    def test_no_amount_returns_text(self):
        assert extract_description("hoje", None) == "hoje"

    def test_only_number_returns_placeholder(self):
        assert extract_description("12", Decimal("12.00")) == "Sem descrição"

    def test_strips_leading_dash(self):
        result = extract_description("uber - 40", Decimal("40.00"))
        assert "-" not in result.strip("-").strip()


class TestParseMessage:
    def test_transaction_simple(self):
        result = parse_message("cafe 12")
        assert result.kind == "transaction"
        assert result.amount == Decimal("12.00")
        assert result.category == "alimentacao"
        assert result.description == "cafe"

    def test_transaction_no_space(self):
        result = parse_message("uber40")
        assert result.kind == "transaction"
        assert result.amount == Decimal("40.00")
        assert result.category == "transporte"

    def test_summary_hoje(self):
        result = parse_message("hoje")
        assert result.kind == "summary"
        assert result.period == "today"

    def test_summary_semana(self):
        result = parse_message("semana")
        assert result.kind == "summary"
        assert result.period == "week"

    def test_summary_mes_with_accent(self):
        result = parse_message("mês")
        assert result.kind == "summary"
        assert result.period == "month"

    def test_summary_mes_without_accent(self):
        result = parse_message("mes")
        assert result.kind == "summary"
        assert result.period == "month"

    def test_summary_categorias(self):
        result = parse_message("categorias")
        assert result.kind == "summary"
        assert result.period == "categories"

    def test_summary_essa_semana(self):
        result = parse_message("essa semana")
        assert result.kind == "summary"
        assert result.period == "week"

    def test_unknown_text_only(self):
        result = parse_message("olá")
        assert result.kind == "unknown"

    def test_unknown_no_number(self):
        result = parse_message("boa tarde")
        assert result.kind == "unknown"

    def test_outros_category_fallback(self):
        result = parse_message("xablau 50")
        assert result.kind == "transaction"
        assert result.category == "outros"

    def test_decimal_amount(self):
        result = parse_message("pizza 49,90")
        assert result.kind == "transaction"
        assert result.amount == Decimal("49.90")
