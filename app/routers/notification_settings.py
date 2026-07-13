from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import NotificationSettingsRead, NotificationSettingsUpdate
from app.services.notification_settings import (
    build_test_notification_response,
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


@router.post("/test", status_code=status.HTTP_200_OK)
def post_test_notification_settings(db: Annotated[Session, Depends(get_db)]):
    response = build_test_notification_response(db)
    if not response["channels"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Не выбран ни один канал уведомлений",
        )
    return response
