import asyncio
from contextlib import nullcontext

from sqlalchemy.orm import Session

from app.models import NotificationSettings
from app.config import settings as app_settings
from app.demo_guard import demo_mutation_lock
from app.schemas import NotificationSettingsUpdate
from app.services.notifications import NotificationMessage, NotificationResult, NotificationService

SETTINGS_ID = 1


def get_or_create_notification_settings(db: Session) -> NotificationSettings:
    settings = db.get(NotificationSettings, SETTINGS_ID)
    if settings is not None:
        return settings

    settings = NotificationSettings(
        id=SETTINGS_ID,
        telegram_enabled=False,
        email_enabled=False,
        telegram_chat_id=None,
        email_to=None,
    )
    db.add(settings)
    db.commit()
    db.refresh(settings)
    return settings


def update_notification_settings(
    db: Session,
    settings_data: NotificationSettingsUpdate,
) -> NotificationSettings:
    with demo_mutation_lock(db) if app_settings.DEMO_MODE else nullcontext():
        settings = get_or_create_notification_settings(db)
        data = settings_data.model_dump()

        settings.telegram_enabled = data["telegram_enabled"]
        settings.email_enabled = data["email_enabled"]
        settings.telegram_chat_id = data["telegram_chat_id"]
        settings.email_to = str(data["email_to"]) if data["email_to"] is not None else None

        db.add(settings)
        db.commit()
    db.refresh(settings)
    return settings


def get_active_notification_channels(settings: NotificationSettings) -> list[str]:
    channels = []
    if settings.telegram_enabled:
        channels.append("telegram")
    if settings.email_enabled:
        channels.append("email")
    return channels


def send_test_notification(db: Session) -> NotificationResult:
    settings = get_or_create_notification_settings(db)
    message = NotificationMessage(
        subject="Тестовое уведомление Legal Client Tracker",
        text="Тестовое уведомление Legal Client Tracker",
    )
    return asyncio.run(NotificationService().send(settings, message))
