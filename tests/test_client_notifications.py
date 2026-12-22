import asyncio

import httpx

from app.services.notifications import EmailNotifier, TelegramNotifier
from app.services.notifications.service import NotificationService


class SuccessfulNotificationService:
    called = False

    async def send(self, settings, message):
        SuccessfulNotificationService.called = True
        return {
            "telegram": {"enabled": False, "success": False, "error": None},
            "email": {"enabled": False, "success": False, "error": None},
        }


class FailingNotificationService:
    async def send(self, settings, message):
        raise RuntimeError("notification failed")


def test_client_creation_calls_notification_service(api, monkeypatch):
    SuccessfulNotificationService.called = False
    monkeypatch.setattr("app.services.clients.NotificationService", SuccessfulNotificationService)

    response = api("POST", "/api/clients", json={"name": "Notify", "phone": "+100"})

    assert response.status_code == 201
    assert SuccessfulNotificationService.called is True


def test_notification_error_does_not_cancel_client_creation(api, monkeypatch):
    monkeypatch.setattr("app.services.clients.NotificationService", FailingNotificationService)

    response = api("POST", "/api/clients", json={"name": "Saved", "phone": "+200"})

    assert response.status_code == 201
    created = response.json()
    clients = api("GET", "/api/clients").json()
    assert any(client["id"] == created["id"] for client in clients)


def test_gateway_failure_does_not_cancel_client_creation(api, monkeypatch, caplog):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(502, json={"error": "synthetic-private-key"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(
        NotificationService,
        "_create_telegram_provider",
        lambda self, settings: TelegramNotifier(
            gateway_url="https://gateway.example.test/legal-client-tracker/botgateway/sendMessage",
            gateway_key="synthetic-private-key",
            chat_id=settings.telegram_chat_id,
            client=client,
        ),
    )
    api(
        "PUT",
        "/api/settings/notifications",
        json={"telegram_enabled": True, "email_enabled": False, "telegram_chat_id": "12345", "email_to": None},
    )

    try:
        response = api("POST", "/api/clients", json={"name": "Synthetic", "phone": "+100"})
    finally:
        asyncio.run(client.aclose())

    assert response.status_code == 201
    assert any(item["id"] == response.json()["id"] for item in api("GET", "/api/clients").json())
    assert len(requests) == 1
    assert "synthetic-private-key" not in caplog.text


def test_resend_failure_does_not_cancel_client_creation(api, monkeypatch, caplog):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(500, json={"error": "synthetic-resend-key"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(
        NotificationService,
        "_create_email_provider",
        lambda self, settings: EmailNotifier(
            api_key="synthetic-resend-key",
            email_from="Sender <sender@example.com>",
            email_to=settings.email_to,
            client=client,
        ),
    )
    api(
        "PUT",
        "/api/settings/notifications",
        json={"telegram_enabled": False, "email_enabled": True, "telegram_chat_id": None, "email_to": "saved@example.com"},
    )

    try:
        response = api("POST", "/api/clients", json={"name": "Synthetic", "phone": "+100"})
    finally:
        asyncio.run(client.aclose())

    assert response.status_code == 201
    assert any(item["id"] == response.json()["id"] for item in api("GET", "/api/clients").json())
    assert len(requests) == 1
    assert "synthetic-resend-key" not in caplog.text
