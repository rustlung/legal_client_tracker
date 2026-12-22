from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.demo_data import seed_demo_if_empty
from app.demo_guard import require_demo_database
from app.models import Client, ClientStatus, NotificationSettings


def init_db() -> None:
    if settings.DEMO_MODE:
        with SessionLocal() as db:
            require_demo_database(db)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if settings.DEMO_MODE:
            seed_demo_if_empty(db)
        else:
            create_initial_notification_settings(db)
            create_demo_clients(db)
        db.commit()


def create_initial_notification_settings(db: Session) -> None:
    if db.get(NotificationSettings, 1) is not None:
        return

    db.add(
        NotificationSettings(
            id=1,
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

