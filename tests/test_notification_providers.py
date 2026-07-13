import pytest
import httpx

from app.services.notifications import (
    EmailNotifier,
    NotificationConfigurationError,
    NotificationDeliveryError,
    NotificationMessage,
    TelegramNotifier,
)


@pytest.mark.anyio
async def test_telegram_notifier_success_uses_chat_id():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["payload"] = request.read()
        return httpx.Response(200, json={"ok": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        notifier = TelegramNotifier(token="secret-token", chat_id="12345", client=client)
        await notifier.send(NotificationMessage(subject="Test", text="Hello"))

    assert b'"chat_id":"12345"' in captured["payload"]
    assert b'"text":"Hello"' in captured["payload"]


@pytest.mark.anyio
async def test_telegram_notifier_http_error():
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(500))) as client:
        notifier = TelegramNotifier(token="secret-token", chat_id="12345", client=client)
        with pytest.raises(NotificationDeliveryError) as exc:
            await notifier.send(NotificationMessage(subject="Test", text="Hello"))

    assert "secret-token" not in str(exc.value)


@pytest.mark.anyio
async def test_telegram_notifier_ok_false():
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"ok": False}))) as client:
        notifier = TelegramNotifier(token="secret-token", chat_id="12345", client=client)
        with pytest.raises(NotificationDeliveryError):
            await notifier.send(NotificationMessage(subject="Test", text="Hello"))


@pytest.mark.anyio
async def test_telegram_notifier_missing_token():
    notifier = TelegramNotifier(token="", chat_id="12345")
    with pytest.raises(NotificationConfigurationError) as exc:
        await notifier.send(NotificationMessage(subject="Test", text="Hello"))

    assert "token" not in str(exc.value).lower()


@pytest.mark.anyio
async def test_email_notifier_success_uses_recipient_and_subject():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["payload"] = request.read()
        captured["authorization"] = request.headers.get("Authorization")
        return httpx.Response(200, json={"id": "email-id"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        notifier = EmailNotifier(
            api_key="secret-key",
            email_from="Legal <noreply@example.com>",
            email_to="client@example.com",
            client=client,
        )
        await notifier.send(NotificationMessage(subject="Subject", text="Body"))

    assert captured["authorization"] == "Bearer secret-key"
    assert b'"to":["client@example.com"]' in captured["payload"]
    assert b'"subject":"Subject"' in captured["payload"]


@pytest.mark.anyio
async def test_email_notifier_http_error():
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(401))) as client:
        notifier = EmailNotifier("secret-key", "Legal <noreply@example.com>", "client@example.com", client=client)
        with pytest.raises(NotificationDeliveryError) as exc:
            await notifier.send(NotificationMessage(subject="Subject", text="Body"))

    assert "secret-key" not in str(exc.value)


@pytest.mark.anyio
async def test_email_notifier_missing_api_key():
    notifier = EmailNotifier("", "Legal <noreply@example.com>", "client@example.com")
    with pytest.raises(NotificationConfigurationError) as exc:
        await notifier.send(NotificationMessage(subject="Subject", text="Body"))

    assert "secret" not in str(exc.value).lower()


@pytest.mark.anyio
async def test_email_notifier_missing_sender():
    notifier = EmailNotifier("secret-key", "", "client@example.com")
    with pytest.raises(NotificationConfigurationError):
        await notifier.send(NotificationMessage(subject="Subject", text="Body"))
