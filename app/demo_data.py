from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Client, ClientStatus, NotificationSettings

DEMO_DATABASE_NAME = "legal_client_tracker_demo"
DEMO_DATABASE_ROLE = "legal_client_tracker_demo"
DEMO_CLIENT_LIMIT = 100

DEMO_CLIENTS = (
    ("Демо: Анна Лесная", "+7 900 000-00-11", ClientStatus.NEW),
    ("Демо: Игорь Речной", "+7 900 000-00-12", ClientStatus.NEW),
    ("Демо: ООО Пример Право", "+7 900 000-00-13", ClientStatus.NEW),
    ("Демо: Марина Соколова", "+7 900 000-00-14", ClientStatus.IN_PROGRESS),
    ("Демо: Алексей Берегов", "+7 900 000-00-15", ClientStatus.IN_PROGRESS),
    ("Демо: ООО Тестовый Договор", "+7 900 000-00-16", ClientStatus.IN_PROGRESS),
    ("Демо: Ольга Полевая", "+7 900 000-00-17", ClientStatus.CLOSED),
    ("Демо: Кирилл Северный", "+7 900 000-00-18", ClientStatus.CLOSED),
)


def add_demo_clients(db: Session) -> None:
    db.add_all(Client(name=name, phone=phone, status=status) for name, phone, status in DEMO_CLIENTS)


def seed_demo_if_empty(db: Session) -> None:
    if db.scalar(select(Client.id).limit(1)) is None:
        add_demo_clients(db)
    if db.get(NotificationSettings, 1) is None:
        db.add(demo_notification_settings())


def demo_notification_settings() -> NotificationSettings:
    return NotificationSettings(
        id=1,
        telegram_enabled=True,
        email_enabled=True,
        telegram_chat_id="000000001",
        email_to="recipient@example.com",
    )


def replace_demo_data(db: Session) -> None:
    db.execute(delete(Client))
    db.execute(delete(NotificationSettings))
    add_demo_clients(db)
    db.add(demo_notification_settings())
