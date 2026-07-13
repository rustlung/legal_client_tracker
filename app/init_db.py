from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import Client, ClientStatus, NotificationSettings


def init_db() -> None:
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        create_initial_notification_settings(db)
        create_demo_clients(db)
        db.commit()


def create_initial_notification_settings(db: Session) -> None:
    exists = db.scalar(select(NotificationSettings.id).limit(1))
    if exists is not None:
        return

    db.add(
        NotificationSettings(
            telegram_enabled=False,
            email_enabled=False,
            telegram_chat_id=settings.TELEGRAM_CHAT_ID or None,
            email_to=settings.NOTIFICATION_EMAIL_TO or None,
        )
    )


def create_demo_clients(db: Session) -> None:
    exists = db.scalar(select(Client.id).limit(1))
    if exists is not None:
        return

    db.add_all(
        [
            Client(name="Иван Петров", phone="+7 900 000-00-01", status=ClientStatus.NEW),
            Client(
                name="Мария Смирнова",
                phone="+7 900 000-00-02",
                status=ClientStatus.IN_PROGRESS,
            ),
            Client(
                name="ООО Правовой Вектор",
                phone="+7 900 000-00-03",
                status=ClientStatus.CLOSED,
            ),
        ]
    )
