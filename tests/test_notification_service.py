from types import SimpleNamespace

import pytest

from app.config import settings as app_settings
from app.services.notifications import NotificationMessage, NotificationService


class FakeProvider:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.sent = False

    async def send(self, message: NotificationMessage) -> None:
        self.sent = True
        if self.should_fail:
            raise RuntimeError("safe failure")


def make_settings(telegram_enabled=False, email_enabled=False):
    return SimpleNamespace(
        telegram_enabled=telegram_enabled,
        email_enabled=email_enabled,
        telegram_chat_id="12345" if telegram_enabled else None,
        email_to="client@example.com" if email_enabled else None,
    )


@pytest.mark.anyio
async def test_notification_service_both_channels_disabled():
    def unexpected_provider(_settings):
        raise AssertionError("Disabled channel must not create a provider")

    service = NotificationService(
        telegram_factory=unexpected_provider,
        email_factory=unexpected_provider,
    )
    result = await service.send(make_settings(), NotificationMessage("Subject", "Text"))

    assert result["telegram"] == {"enabled": False, "success": False, "error": None}
    assert result["email"] == {"enabled": False, "success": False, "error": None}


@pytest.mark.anyio
async def test_notification_service_only_telegram():
    telegram = FakeProvider()
    service = NotificationService(telegram_factory=lambda settings: telegram)

    result = await service.send(make_settings(telegram_enabled=True), NotificationMessage("Subject", "Text"))

    assert telegram.sent is True
    assert result["telegram"]["success"] is True
    assert result["email"]["enabled"] is False


@pytest.mark.anyio
async def test_notification_service_only_email():
    email = FakeProvider()
    service = NotificationService(email_factory=lambda settings: email)

    result = await service.send(make_settings(email_enabled=True), NotificationMessage("Subject", "Text"))

    assert email.sent is True
    assert result["email"]["success"] is True
    assert result["telegram"]["enabled"] is False


@pytest.mark.anyio
async def test_notification_service_both_channels():
    telegram = FakeProvider()
    email = FakeProvider()
    service = NotificationService(
        telegram_factory=lambda settings: telegram,
        email_factory=lambda settings: email,
    )

    result = await service.send(make_settings(True, True), NotificationMessage("Subject", "Text"))

    assert telegram.sent is True
    assert email.sent is True
    assert result["telegram"]["success"] is True
    assert result["email"]["success"] is True


@pytest.mark.anyio
async def test_notification_service_telegram_failed_email_sent():
    telegram = FakeProvider(should_fail=True)
    email = FakeProvider()
    service = NotificationService(
        telegram_factory=lambda settings: telegram,
        email_factory=lambda settings: email,
    )

    result = await service.send(make_settings(True, True), NotificationMessage("Subject", "Text"))

    assert telegram.sent is True
    assert email.sent is True
    assert result["telegram"]["success"] is False
    assert result["email"]["success"] is True


@pytest.mark.anyio
async def test_notification_service_email_failed_telegram_sent():
    telegram = FakeProvider()
    email = FakeProvider(should_fail=True)
    service = NotificationService(
        telegram_factory=lambda settings: telegram,
        email_factory=lambda settings: email,
    )

    result = await service.send(make_settings(True, True), NotificationMessage("Subject", "Text"))

    assert telegram.sent is True
    assert email.sent is True
    assert result["telegram"]["success"] is True
    assert result["email"]["success"] is False


@pytest.mark.anyio
async def test_notification_service_both_failed():
    service = NotificationService(
        telegram_factory=lambda settings: FakeProvider(should_fail=True),
        email_factory=lambda settings: FakeProvider(should_fail=True),
    )

    result = await service.send(make_settings(True, True), NotificationMessage("Subject", "Text"))

    assert result["telegram"]["success"] is False
    assert result["email"]["success"] is False
    assert result["telegram"]["error"] == "safe failure"
    assert result["email"]["error"] == "safe failure"


def test_email_provider_uses_saved_recipient_over_environment(monkeypatch):
    monkeypatch.setattr(app_settings, "RESEND_API_KEY", "synthetic-resend-key")
    monkeypatch.setattr(app_settings, "NOTIFICATION_EMAIL_FROM", "Sender <sender@example.com>")
    monkeypatch.setattr(app_settings, "NOTIFICATION_EMAIL_TO", "seed@example.com")

    provider = NotificationService()._create_email_provider(SimpleNamespace(email_to="saved@example.com"))

    assert provider.api_key == "synthetic-resend-key"
    assert provider.email_from == "Sender <sender@example.com>"
    assert provider.email_to == "saved@example.com"
