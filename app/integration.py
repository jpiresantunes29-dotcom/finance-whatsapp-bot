from __future__ import annotations

import re
from typing import Any

import httpx

from app.settings import settings


def _clean_number(raw_value: str | None) -> str | None:
    if not raw_value:
        return None
    return re.sub(r"\D", "", raw_value)


def extract_message_text(payload: dict[str, Any]) -> str | None:
    message = payload.get("message") or {}
    if isinstance(message, str):
        return message.strip() or None

    data = payload.get("data") or {}
    data_message = data.get("message") or {}

    candidates = [
        message.get("conversation"),
        (message.get("extendedTextMessage") or {}).get("text"),
        (message.get("imageMessage") or {}).get("caption"),
        (message.get("videoMessage") or {}).get("caption"),
        payload.get("text"),
        data_message.get("conversation"),
        data_message.get("text"),
        payload.get("content"),
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def extract_remote_jid(payload: dict[str, Any]) -> str | None:
    key = payload.get("key") or {}
    data = payload.get("data") or {}
    data_key = data.get("key") or {}

    candidates = [
        key.get("remoteJid"),
        data_key.get("remoteJid"),
        payload.get("remoteJid"),
        payload.get("from"),
        data.get("remoteJid"),
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def extract_user_id(payload: dict[str, Any]) -> str | None:
    remote_jid = extract_remote_jid(payload)
    if remote_jid:
        return _clean_number(remote_jid)

    data = payload.get("data") or {}
    candidates = [payload.get("user_id"), payload.get("sender"), data.get("sender")]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return _clean_number(candidate) or candidate.strip()
    return None


def extract_from_me(payload: dict[str, Any]) -> bool:
    key = payload.get("key") or {}
    data = payload.get("data") or {}
    data_key = data.get("key") or {}

    for candidate in (key.get("fromMe"), data_key.get("fromMe"), payload.get("fromMe")):
        if isinstance(candidate, bool):
            return candidate
    return False


def extract_instance_name(payload: dict[str, Any]) -> str | None:
    data = payload.get("data") or {}
    sender = payload.get("sender") or {}
    candidates = [
        payload.get("instance"),
        payload.get("instanceName"),
        data.get("instanceName"),
        sender.get("instance"),
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def extract_message_id(payload: dict[str, Any]) -> str | None:
    key = payload.get("key") or {}
    data = payload.get("data") or {}
    data_key = data.get("key") or {}

    candidates = [
        key.get("id"),
        data_key.get("id"),
        payload.get("messageId"),
        payload.get("id"),
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def is_evolution_message_event(payload: dict[str, Any]) -> bool:
    event = payload.get("event")
    return event in {"MESSAGES_UPSERT", "messages.upsert", "message", "messages-upsert"}


def send_evolution_text_message(number: str, text: str, instance_name: str | None = None) -> dict[str, Any]:
    if not settings.evolution_base_url or not settings.evolution_api_key:
        raise RuntimeError("Evolution API nao configurada.")

    instance = instance_name or settings.evolution_instance
    if not instance:
        raise RuntimeError("Instancia da Evolution API nao configurada.")

    response = httpx.post(
        f"{settings.evolution_base_url}/message/sendText/{instance}",
        headers={"apikey": settings.evolution_api_key, "Content-Type": "application/json"},
        json={"number": number, "text": text, "delay": 250},
        timeout=20.0,
    )
    response.raise_for_status()
    return response.json()


def configure_evolution_webhook(webhook_url: str, instance_name: str | None = None) -> dict[str, Any]:
    if not settings.evolution_base_url or not settings.evolution_api_key:
        raise RuntimeError("Evolution API nao configurada.")

    instance = instance_name or settings.evolution_instance
    if not instance:
        raise RuntimeError("Instancia da Evolution API nao configurada.")

    response = httpx.post(
        f"{settings.evolution_base_url}/webhook/set/{instance}",
        headers={"apikey": settings.evolution_api_key, "Content-Type": "application/json"},
        json={
            "enabled": True,
            "url": webhook_url,
            "webhookByEvents": False,
            "webhookBase64": False,
            "events": list(settings.evolution_webhook_events),
        },
        timeout=20.0,
    )
    response.raise_for_status()
    return response.json()
