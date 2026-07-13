from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import NotificationSettingsRead, NotificationSettingsUpdate
from app.services.notification_settings import (
    get_or_create_notification_settings,
    update_notification_settings,
)

router = APIRouter(prefix="/api/settings/notifications", tags=["notification settings"])


@router.get("", response_model=NotificationSettingsRead, status_code=status.HTTP_200_OK)
def get_notification_settings(db: Annotated[Session, Depends(get_db)]):
    return get_or_create_notification_settings(db)


@router.put("", response_model=NotificationSettingsRead, status_code=status.HTTP_200_OK)
def put_notification_settings(
    settings_data: NotificationSettingsUpdate,
    db: Annotated[Session, Depends(get_db)],
):
    return update_notification_settings(db, settings_data)
