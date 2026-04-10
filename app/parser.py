import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


CATEGORY_KEYWORDS = {
    "alimentacao": [
        "cafe",
        "almoço",
        "almoco",
        "janta",
        "jantinha",
        "lanche",
        "restaurante",
        "ifood",
        "pizza",
        "padaria",
        "comida",
        "bebida",
    ],
    "transporte": [
        "uber",
        "99",
        "taxi",
        "ônibus",
        "onibus",
        "metro",
        "gasolina",
        "combustivel",
        "estacionamento",
        "pedagio",
    ],
    "lazer": [
        "cinema",
        "bar",
        "show",
        "netflix",
        "spotify",
        "viagem",
        "jogo",
        "festa",
    ],
    "mercado": [
        "mercado",
        "supermercado",
        "feira",
        "hortifruti",
        "sacolao",
        "compras",
    ],
    "contas": [
        "aluguel",
        "agua",
        "luz",
        "energia",
        "internet",
        "telefone",
        "condominio",
        "fatura",
        "boleto",
    ],
}

SUMMARY_COMMANDS = {
    "hoje": "today",
    "resumo hoje": "today",
    "semana": "week",
    "essa semana": "week",
    "mes": "month",
    "mês": "month",
    "resumo mes": "month",
    "resumo mês": "month",
    "resumo": "month",
    "categorias": "categories",
}


@dataclass
class ParsedMessage:
    kind: str
    amount: Decimal | None = None
    category: str | None = None
    description: str | None = None
    period: str | None = None


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(char for char in normalized if not unicodedata.combining(char))


def extract_amount(text: str) -> Decimal | None:
    match = re.search(r"(\d+(?:[.,]\d{1,2})?)", text)
    if not match:
        return None

    raw_amount = match.group(1)
    if "," in raw_amount and "." in raw_amount:
        raw_amount = raw_amount.replace(".", "").replace(",", ".")
    elif "," in raw_amount:
        raw_amount = raw_amount.replace(",", ".")
    try:
        return Decimal(raw_amount).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def classify_category(text: str) -> str:
    normalized = normalize_text(text)
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in normalized for keyword in keywords):
            return category
    return "outros"


def extract_description(text: str, amount: Decimal | None) -> str:
    if amount is None:
        return text.strip()

    description = re.sub(r"\d+(?:[.,]\d{1,2})?", "", text, count=1).strip(" -:")
    return description or "Sem descrição"


def parse_message(message: str) -> ParsedMessage:
    normalized = normalize_text(message)

    if normalized in SUMMARY_COMMANDS:
        return ParsedMessage(kind="summary", period=SUMMARY_COMMANDS[normalized])

    amount = extract_amount(message)
    if amount is None:
        return ParsedMessage(kind="unknown")

    return ParsedMessage(
        kind="transaction",
        amount=amount,
        category=classify_category(message),
        description=extract_description(message, amount),
    )
