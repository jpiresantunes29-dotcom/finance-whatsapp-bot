import pytest


EVOLUTION_PAYLOAD = {
    "event": "MESSAGES_UPSERT",
    "key": {
        "id": "UNIQUE-MSG-ID-001",
        "fromMe": False,
        "remoteJid": "5511999990000@s.whatsapp.net",
    },
    "message": {"conversation": "uber 40"},
}


class TestHealthcheck:
    def test_returns_ok(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "timestamp" in data

    def test_has_environment(self, client):
        response = client.get("/health")
        assert "environment" in response.json()


class TestWebhookWhatsapp:
    def test_transaction(self, client):
        response = client.post("/webhook/whatsapp", json={"user_id": "5511", "message": "cafe 12"})
        assert response.status_code == 200
        assert response.json()["type"] == "transaction"

    def test_summary(self, client):
        response = client.post("/webhook/whatsapp", json={"user_id": "5511", "message": "mes"})
        assert response.status_code == 200
        assert response.json()["type"] == "summary"

    def test_unknown(self, client):
        response = client.post("/webhook/whatsapp", json={"user_id": "5511", "message": "oiiiii"})
        assert response.status_code == 200
        assert response.json()["type"] == "help"

    def test_missing_user_id(self, client):
        response = client.post("/webhook/whatsapp", json={"message": "cafe 12"})
        assert response.status_code == 422

    def test_missing_message(self, client):
        response = client.post("/webhook/whatsapp", json={"user_id": "5511"})
        assert response.status_code == 422


class TestWebhookEvolution:
    def test_processes_valid_message(self, client):
        response = client.post("/webhook/evolution", json=EVOLUTION_PAYLOAD)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "processed"
        assert data["result"]["type"] == "transaction"

    def test_ignores_from_me(self, client):
        payload = {
            **EVOLUTION_PAYLOAD,
            "key": {"id": "x", "fromMe": True, "remoteJid": "5511@s.whatsapp.net"},
        }
        response = client.post("/webhook/evolution", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "ignored"
        assert response.json()["reason"] == "from_me"

    def test_ignores_unsupported_event(self, client):
        # Without "message" or "data" keys, the route recognizes this as a non-message event.
        payload = {"event": "CONNECTION_UPDATE"}
        response = client.post("/webhook/evolution", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "ignored"

    def test_idempotency_second_call_is_duplicate(self, client):
        client.post("/webhook/evolution", json=EVOLUTION_PAYLOAD)
        response2 = client.post("/webhook/evolution", json=EVOLUTION_PAYLOAD)
        assert response2.status_code == 200
        data = response2.json()
        assert data["status"] == "ignored"
        assert data["reason"] == "duplicate_message"

    def test_different_message_ids_are_processed_independently(self, client):
        payload2 = {
            **EVOLUTION_PAYLOAD,
            "key": {**EVOLUTION_PAYLOAD["key"], "id": "UNIQUE-MSG-ID-002"},
        }
        r1 = client.post("/webhook/evolution", json=EVOLUTION_PAYLOAD)
        r2 = client.post("/webhook/evolution", json=payload2)
        assert r1.json()["status"] == "processed"
        assert r2.json()["status"] == "processed"

    def test_returns_outbound_status(self, client):
        response = client.post("/webhook/evolution", json=EVOLUTION_PAYLOAD)
        data = response.json()
        assert "outbound" in data
        assert data["outbound"]["status"] in ("sent", "skipped", "not_configured", "failed")


class TestCategories:
    def test_lists_all_categories(self, client):
        response = client.get("/categories")
        assert response.status_code == 200
        categories = response.json()["categories"]
        for key in ("alimentacao", "transporte", "lazer", "mercado", "contas", "outros"):
            assert key in categories


class TestSummaryEndpoint:
    def test_returns_summary(self, client):
        client.post("/webhook/whatsapp", json={"user_id": "5511", "message": "cafe 12"})
        response = client.get("/summary", params={"user_id": "5511", "period": "today"})
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert data["transaction_count"] >= 1

    def test_invalid_period(self, client):
        response = client.get("/summary", params={"user_id": "5511", "period": "invalido"})
        assert response.status_code == 422


class TestTransactionsEndpoint:
    def test_create_transaction(self, client):
        response = client.post(
            "/transactions",
            json={"user_id": "5511", "amount": 25.0, "category": "alimentacao", "description": "almoço"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["amount"] == 25.0
        assert data["category"] == "alimentacao"

    def test_invalid_category(self, client):
        response = client.post(
            "/transactions",
            json={"user_id": "5511", "amount": 10.0, "category": "inexistente"},
        )
        assert response.status_code == 400
