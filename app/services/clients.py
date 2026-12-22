import asyncio
import logging
from contextlib import nullcontext
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Client, ClientStatus
from app.config import settings as app_settings
from app.demo_data import DEMO_CLIENT_LIMIT
from app.demo_guard import demo_mutation_lock
from app.schemas import ClientCreate, ClientStatusUpdate
from app.services.notification_settings import get_or_create_notification_settings
from app.services.notifications import NotificationMessage, NotificationService

logger = logging.getLogger(__name__)

STATUS_LABELS = {
    ClientStatus.NEW: "Новый",
    ClientStatus.IN_PROGRESS: "В работе",
    ClientStatus.CLOSED: "Закрыт",
}


def list_clients(db: Session) -> list[Client]:
    return list(db.scalars(select(Client).order_by(Client.created_at.desc(), Client.id.desc())).all())


def create_client(db: Session, client_data: ClientCreate) -> Client:
    with demo_mutation_lock(db) if app_settings.DEMO_MODE else nullcontext():
        if app_settings.DEMO_MODE and db.scalar(select(func.count(Client.id))) >= DEMO_CLIENT_LIMIT:
            raise HTTPException(status_code=409, detail="Достигнут лимит демонстрационной базы: 100 клиентов")
        client = Client(**client_data.model_dump())
        db.add(client)
        db.commit()
    db.refresh(client)
    result = handle_client_created(db, client)
    if app_settings.DEMO_MODE and result is not None:
        client.notification_preview = result
    return client


def update_client_status(db: Session, client: Client, status_data: ClientStatusUpdate) -> Client:
    client.status = status_data.status
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def handle_client_created(db: Session, client: Client) -> dict | None:
    try:
        settings = get_or_create_notification_settings(db)
        message = build_new_client_notification_message(client)
        result = asyncio.run(NotificationService().send(settings, message))
    except Exception:
        logger.error("Notification dispatch failed after client creation client_id=%s", client.id)
        return

    for channel, channel_result in result.items():
        logger.info(
            "Client notification client_id=%s channel=%s enabled=%s success=%s error=%s",
            client.id,
            channel,
            channel_result["enabled"],
            channel_result["success"],
            channel_result["error"],
        )
    return result


def build_new_client_notification_message(client: Client) -> NotificationMessage:
    created_at = format_datetime(client.created_at)
    status_label = STATUS_LABELS.get(client.status, str(client.status))
    text = (
        "Новый клиент\n\n"
        f"Имя: {client.name}\n"
        f"Телефон: {client.phone}\n"
        f"Статус: {status_label}\n"
        f"Дата добавления: {created_at}"
    )

    return NotificationMessage(
        subject=f"Новый клиент: {client.name}",
        text=text,
        html=None,
    )


def format_datetime(value: datetime | None) -> str:
    if value is None:
        return "-"
    return value.strftime("%d.%m.%Y %H:%M")
