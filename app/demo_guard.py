from contextlib import contextmanager
from threading import RLock

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.demo_data import DEMO_DATABASE_NAME, DEMO_DATABASE_ROLE

_local_lock = RLock()
_ADVISORY_LOCK_KEY = 738219456


def require_demo_database(db: Session) -> None:
    if db.get_bind().dialect.name != "postgresql":
        raise RuntimeError("Демонстрационный режим требует PostgreSQL")
    identity = db.execute(text("SELECT current_database(), current_user")).one()
    if identity[0] != DEMO_DATABASE_NAME or identity[1] != DEMO_DATABASE_ROLE:
        raise RuntimeError("Подключение не принадлежит выделенной демонстрационной базе и роли")
    is_superuser = db.scalar(text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user"))
    if is_superuser:
        raise RuntimeError("Роль демонстрационного приложения не должна иметь права суперпользователя")


@contextmanager
def demo_mutation_lock(db: Session):
    # PostgreSQL serializes writers across web processes and the reset CLI.
    # The local lock only supports isolated SQLite unit tests.
    with _local_lock:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _ADVISORY_LOCK_KEY})
        yield
