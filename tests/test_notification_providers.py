import json
from types import SimpleNamespace

import httpx
import pytest

from app.services.notifications import (
    EmailNotifier,
    NotificationConfigurationError,
    NotificationDeliveryError,
    NotificationMessage,
    NotificationService,
    TelegramNotifier,
)

GATEWAY_URL = "https://gateway.example.test/legal-client-tracker/botgateway/sendMessage"
GATEWAY_KEY = "synthetic-gateway-key"


def make_telegram_notifier(client: httpx.AsyncClient, **overrides) -> TelegramNotifier:
    options = {"gateway_url": GATEWAY_URL, "gateway_key": GATEWAY_KEY, "chat_id": "12345", "client": client}
    options.update(overrides)
    return TelegramNotifier(**options)


@pytest.mark.anyio
async def test_telegram_notifier_sends_exact_gateway_request():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await make_telegram_notifier(client).send(NotificationMessage(subject="Test", text="Hello"))

    assert len(requests) == 1
    assert str(requests[0].url) == GATEWAY_URL
    assert requests[0].method == "POST"
    assert requests[0].headers["Authorization"] == f"Bearer {GATEWAY_KEY}"
    assert requests[0].headers["Content-Type"] == "application/json"
    assert json.loads(requests[0].content) == {"chat_id": "12345", "text": "Hello"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "status_code, expected",
    [
        (401, "отклонил авторизацию"),
        (404, "недоступен"),
        (405, "недоступен"),
        (429, "ограничил частоту"),
        (502, "не смог связаться"),
        (503, "не настроен"),
        (500, "HTTP 500"),
    ],
)
async def test_telegram_notifier_http_errors_are_safe(status_code, expected):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(status_code, json={"description": GATEWAY_KEY}))
    ) as client:
        with pytest.raises(NotificationDeliveryError, match=expected) as exc:
            await make_telegram_notifier(client).send(NotificationMessage(subject="Test", text="Hello"))

    assert GATEWAY_KEY not in str(exc.value)


@pytest.mark.anyio
async def test_telegram_notifier_ok_false():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"ok": False, "description": GATEWAY_KEY}))
    ) as client:
        with pytest.raises(NotificationDeliveryError) as exc:
            await make_telegram_notifier(client).send(NotificationMessage(subject="Test", text="Hello"))
    assert GATEWAY_KEY not in str(exc.value)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"[]",
        b'"text"',
        b'{"ok":"true"}',
        b'{"ok":true}',
        b'{"ok":true,"result":[]}',
        b'{"ok":true,"result":{"message_id":"invalid"}}',
    ],
)
async def test_telegram_notifier_rejects_invalid_response(body):
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=body))) as client:
        with pytest.raises(NotificationDeliveryError):
            await make_telegram_notifier(client).send(NotificationMessage(subject="Test", text="Hello"))


@pytest.mark.anyio
@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadTimeout])
async def test_telegram_notifier_network_errors_do_not_retry_or_leak(error_type):
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        raise error_type(f"private detail {GATEWAY_KEY}", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(NotificationDeliveryError) as exc:
            await make_telegram_notifier(client).send(NotificationMessage(subject="Test", text="Private client"))

    assert len(requests) == 1
    assert GATEWAY_KEY not in str(exc.value)
    assert "Private client" not in str(exc.value)


@pytest.mark.anyio
async def test_telegram_notifier_does_not_follow_redirects():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(302, headers={"Location": "https://elsewhere.example.test/receive"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
        with pytest.raises(NotificationDeliveryError, match="HTTP 302"):
            await make_telegram_notifier(client).send(NotificationMessage(subject="Test", text="Hello"))

    assert len(requests) == 1


@pytest.mark.anyio
@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({"gateway_url": ""}, "адрес"),
        ({"gateway_url": "http://gateway.example.test/sendMessage"}, "Некорректный адрес"),
        ({"gateway_url": "https://user:pass@gateway.example.test/sendMessage"}, "Некорректный адрес"),
        ({"gateway_key": ""}, "ключ"),
        ({"chat_id": None}, "Chat ID"),
    ],
)
async def test_telegram_notifier_missing_or_unsafe_configuration(overrides, expected):
    def unexpected_request(_request):
        raise AssertionError("No request should be sent")

    async with httpx.AsyncClient(transport=httpx.MockTransport(unexpected_request)) as client:
        notifier = make_telegram_notifier(client, **overrides)
        with pytest.raises(NotificationConfigurationError, match=expected) as exc:
            await notifier.send(NotificationMessage(subject="Test", text="Hello"))

    assert GATEWAY_KEY not in str(exc.value)


@pytest.mark.anyio
async def test_telegram_gateway_error_is_safe_in_service_result_and_log(caplog):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(401, json={"detail": GATEWAY_KEY}))
    ) as client:
        service = NotificationService(telegram_factory=lambda settings: make_telegram_notifier(client))
        settings = SimpleNamespace(telegram_enabled=True, email_enabled=False, telegram_chat_id="12345", email_to=None)
        result = await service.send(settings, NotificationMessage(subject="Test", text="Private client"))

    assert result["telegram"]["success"] is False
    assert GATEWAY_KEY not in str(result)
    assert GATEWAY_KEY not in caplog.text
    assert "Private client" not in str(result)
    assert "Private client" not in caplog.text


def test_notification_service_factory_uses_gateway_configuration(monkeypatch):
    monkeypatch.setattr("app.services.notifications.service.app_settings.TELEGRAM_GATEWAY_URL", GATEWAY_URL)
    monkeypatch.setattr("app.services.notifications.service.app_settings.TELEGRAM_GATEWAY_KEY", GATEWAY_KEY)
    settings = SimpleNamespace(telegram_chat_id="12345")
    notifier = NotificationService()._create_telegram_provider(settings)

    assert notifier.gateway_url == GATEWAY_URL
    assert notifier.gateway_key == GATEWAY_KEY
    assert notifier.chat_id == "12345"
    assert not hasattr(notifier, "token")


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
@pytest.mark.parametrize("status_code", [401, 429, 500])
async def test_email_notifier_http_error(status_code):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(status_code, json={"error": "secret-key"}))
    ) as client:
        notifier = EmailNotifier("secret-key", "Legal <noreply@example.com>", "client@example.com", client=client)
        with pytest.raises(NotificationDeliveryError) as exc:
            await notifier.send(NotificationMessage(subject="Subject", text="Body"))

    assert "secret-key" not in str(exc.value)
    assert str(status_code) in str(exc.value)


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


@pytest.mark.anyio
async def test_email_notifier_missing_recipient():
    notifier = EmailNotifier("secret-key", "Legal <noreply@example.com>", None)
    with pytest.raises(NotificationConfigurationError, match="получателя"):
        await notifier.send(NotificationMessage(subject="Subject", text="Body"))


@pytest.mark.anyio
@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadTimeout])
async def test_email_notifier_network_error_is_safe(error_type):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise error_type("private secret-key client@example.com", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        notifier = EmailNotifier("secret-key", "Legal <noreply@example.com>", "client@example.com", client=client)
        with pytest.raises(NotificationDeliveryError) as exc:
            await notifier.send(NotificationMessage(subject="Subject", text="Body"))

    assert len(calls) == 1
    assert "secret-key" not in str(exc.value)
    assert "client@example.com" not in str(exc.value)


@pytest.mark.anyio
async def test_email_error_is_safe_in_service_result_and_log(caplog):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(401, json={"error": "secret-key"}))
    ) as client:
        service = NotificationService(
            email_factory=lambda settings: EmailNotifier(
                "secret-key", "Legal <noreply@example.com>", settings.email_to, client=client
            )
        )
        settings = SimpleNamespace(telegram_enabled=False, email_enabled=True, telegram_chat_id=None, email_to="client@example.com")
        result = await service.send(settings, NotificationMessage(subject="Subject", text="Private client"))

    assert result["email"]["success"] is False
    assert "secret-key" not in str(result)
    assert "secret-key" not in caplog.text
    assert "Private client" not in str(result)
    assert "Private client" not in caplog.text
