import asyncio
from contextlib import nullcontext
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import func, select

from app.config import settings
from app.database import get_db
from app.demo_data import DEMO_CLIENT_LIMIT, seed_demo_if_empty
from app.main import create_app
from app.models import Client, NotificationSettings
from app.reset_demo import reset_demo_data
from app.services.notifications import NotificationMessage, NotificationService


@pytest.fixture()
def demo_api(db_session, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    app = create_app(init_database=False)
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db

    def request(method, path, **kwargs):
        async def run():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
                return await client.request(method, path, **kwargs)

        return asyncio.run(run())

    return request


def test_demo_seed_is_eight_clients_and_idempotent(db_session):
    seed_demo_if_empty(db_session)
    db_session.commit()
    seed_demo_if_empty(db_session)
    db_session.commit()
    assert db_session.scalar(select(func.count(Client.id))) == 8
    stored = db_session.get(NotificationSettings, 1)
    assert stored.telegram_enabled and stored.email_enabled
    assert stored.email_to.endswith("@example.com")


def test_demo_pages_show_banner_and_hide_real_integration_instructions(demo_api):
    index = demo_api("GET", "/")
    notification = demo_api("GET", "/settings/notifications")
    assert "Демонстрационная версия" in index.text
    assert "Демонстрационная версия" in notification.text
    assert "Сообщение будет только показано" in notification.text
    assert "@myid_bot" not in notification.text
    assert "тестовый домен Resend" not in notification.text


@pytest.mark.parametrize("sender, warning", [
    ("Owner <onboarding@resend.dev>", True),
    ("onboarding@resend.dev", True),
    ("Owner <mail@example.com>", False),
    ("Owner <mail@resend.dev.example.com>", False),
])
def test_resend_test_domain_warning_only_in_regular_mode(api, monkeypatch, sender, warning):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(settings, "NOTIFICATION_EMAIL_FROM", sender)
    page = api("GET", "/settings/notifications")
    assert ("Используется тестовый домен Resend" in page.text) is warning


def test_demo_preview_and_no_network_even_with_keys(demo_api, db_session, monkeypatch):
    seed_demo_if_empty(db_session)
    db_session.commit()
    monkeypatch.setattr(settings, "TELEGRAM_GATEWAY_KEY", "synthetic-gateway-key")
    monkeypatch.setattr(settings, "RESEND_API_KEY", "synthetic-resend-key")
    monkeypatch.setattr(NotificationService, "_create_telegram_provider", lambda *_: pytest.fail("real Telegram provider"))
    monkeypatch.setattr(NotificationService, "_create_email_provider", lambda *_: pytest.fail("real email provider"))

    created = demo_api("POST", "/api/clients", json={"name": "<script>alert(1)</script>", "phone": "+7 900 000-00-99"})
    assert created.status_code == 201
    preview = created.json()["notification_preview"]
    assert preview["telegram"]["simulated"] is True
    assert preview["email"]["simulated"] is True
    assert preview["email"]["preview"]["recipient"] == "recipient@example.com"
    assert "<script>alert(1)</script>" in preview["email"]["preview"]["text"]
    assert "synthetic-gateway-key" not in created.text
    assert "synthetic-resend-key" not in created.text
    assert demo_api("GET", "/api/stats").json()["total"] == 9
    changed = demo_api("PATCH", f"/api/clients/{created.json()['id']}/status", json={"status": "closed"})
    assert changed.status_code == 200
    assert demo_api("GET", "/api/stats").json()["closed"] == 3

    test = demo_api("POST", "/api/settings/notifications/test")
    assert test.status_code == 200
    assert "Имитация" in test.json()["message"]
    assert test.json()["channels"]["telegram"]["preview"]["text"]


def test_disabled_channels_do_not_generate_previews(demo_api, db_session):
    seed_demo_if_empty(db_session)
    db_session.commit()
    changed = demo_api("PUT", "/api/settings/notifications", json={
        "telegram_enabled": False, "email_enabled": False,
        "telegram_chat_id": None, "email_to": None,
    })
    assert changed.status_code == 200
    created = demo_api("POST", "/api/clients", json={"name": "No channels", "phone": "+100"})
    assert created.status_code == 201
    assert all(not value["enabled"] for value in created.json()["notification_preview"].values())
    assert demo_api("POST", "/api/settings/notifications/test").status_code == 400


def test_demo_limit_and_field_and_body_limits(demo_api, db_session):
    db_session.add_all(Client(name=f"Demo {i}", phone="+100") for i in range(DEMO_CLIENT_LIMIT))
    db_session.commit()
    assert demo_api("POST", "/api/clients", json={"name": "One more", "phone": "+100"}).status_code == 409
    assert demo_api("POST", "/api/clients", json={"name": "a" * 256, "phone": "+100"}).status_code == 422
    assert demo_api("POST", "/api/clients", json={"name": "Name", "phone": "1" * 51}).status_code == 422
    assert demo_api("POST", "/api/clients", content=b"x" * 8193, headers={"Content-Type": "application/json"}).status_code == 413
    assert demo_api("GET", "/").status_code == 200


def test_demo_limits_settings_fields_and_streamed_body(demo_api):
    settings_response = demo_api("PUT", "/api/settings/notifications", json={
        "telegram_enabled": True, "email_enabled": False,
        "telegram_chat_id": "1" * 256, "email_to": None,
    })
    assert settings_response.status_code == 422

    async def oversized_stream():
        yield b"x" * 4096
        yield b"y" * 4097

    response = demo_api(
        "POST", "/api/clients", content=oversized_stream(),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413


def test_http_input_cannot_change_demo_mode(demo_api, db_session):
    seed_demo_if_empty(db_session)
    db_session.commit()
    response = demo_api("POST", "/api/clients?DEMO_MODE=false", json={
        "name": "Test", "phone": "+100", "DEMO_MODE": False,
    }, headers={"X-Demo-Mode": "false", "Cookie": "DEMO_MODE=false"})
    assert response.status_code == 201
    assert response.json()["notification_preview"]["email"]["simulated"] is True


def test_reset_rejects_missing_confirmation_and_regular_mode(db_session, monkeypatch):
    db_session.add(Client(name="Preserved", phone="+100"))
    db_session.commit()
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    with pytest.raises(RuntimeError, match="подтверждение"):
        reset_demo_data(db_session, confirmed=False)
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    with pytest.raises(RuntimeError, match="DEMO_MODE"):
        reset_demo_data(db_session, confirmed=True)
    assert db_session.scalar(select(func.count(Client.id))) == 1


@pytest.mark.parametrize("database, role", [
    ("wrong_database", "legal_client_tracker_demo"),
    ("legal_client_tracker_demo", "wrong_role"),
])
def test_reset_rejects_actual_wrong_database_or_role_before_mutation(monkeypatch, database, role):
    monkeypatch.setattr(settings, "DEMO_MODE", True)

    class FakeSession:
        def __init__(self):
            self.executed = []

        def begin(self):
            return nullcontext()

        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def execute(self, statement):
            self.executed.append(str(statement))
            return SimpleNamespace(one=lambda: (database, role))

    db = FakeSession()
    with pytest.raises(RuntimeError, match="выделенной"):
        reset_demo_data(db, confirmed=True)
    assert db.executed == ["SELECT current_database(), current_user"]
