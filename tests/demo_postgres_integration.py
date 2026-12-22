"""Destructive checks only for a dedicated, disposable M3 PostgreSQL volume.

Run with LCT_RUN_DEMO_POSTGRES_TESTS=1 inside the isolated demo Compose network.
This module is intentionally outside default pytest discovery.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database import Base, engine
from app.demo_guard import require_demo_database
from app.init_db import init_db
from app.models import Client, NotificationSettings
from app.reset_demo import reset_demo_data
from app.schemas import ClientCreate
from app.services.clients import create_client


@pytest.fixture(scope="module")
def sessions():
    assert os.getenv("LCT_RUN_DEMO_POSTGRES_TESTS") == "1"
    assert os.getenv("POSTGRES_HOST") == "db"
    assert os.getenv("POSTGRES_DB") == "legal_client_tracker_demo"
    assert os.getenv("POSTGRES_USER") == "legal_client_tracker_demo"
    assert settings.DEMO_MODE is True
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT current_database()")) == "legal_client_tracker_demo"
        assert connection.scalar(text("SELECT current_user")) == "legal_client_tracker_demo"
    init_db()
    yield sessionmaker(bind=engine, expire_on_commit=False)


def count_clients(sessions):
    with sessions() as db:
        return db.scalar(select(func.count(Client.id)))


def test_seed_reset_guards_and_transaction(sessions, monkeypatch):
    with sessions() as db:
        require_demo_database(db)
        assert db.get(NotificationSettings, 1) is not None
    with sessions() as db:
        reset_demo_data(db, confirmed=True)
    assert count_clients(sessions) == 8

    with sessions() as db:
        db.add(Client(name="Temporary demo", phone="+100"))
        db.commit()
    assert count_clients(sessions) == 9

    with sessions() as db:
        with pytest.raises(RuntimeError, match="подтверждение"):
            reset_demo_data(db, confirmed=False)
    assert count_clients(sessions) == 9

    monkeypatch.setattr(settings, "DEMO_MODE", False)
    with sessions() as db:
        with pytest.raises(RuntimeError, match="DEMO_MODE"):
            reset_demo_data(db, confirmed=True)
    assert count_clients(sessions) == 9
    monkeypatch.setattr(settings, "DEMO_MODE", True)

    with sessions() as db:
        with pytest.raises(RuntimeError, match="injected failure"):
            reset_demo_data(db, confirmed=True, before_commit=lambda: (_ for _ in ()).throw(RuntimeError("injected failure")))
    assert count_clients(sessions) == 9

    with sessions() as db:
        reset_demo_data(db, confirmed=True)
    with sessions() as db:
        reset_demo_data(db, confirmed=True)
        initial = db.get(NotificationSettings, 1)
        assert initial.telegram_enabled and initial.email_enabled
        assert initial.email_to == "recipient@example.com"
    assert count_clients(sessions) == 8


def test_wrong_actual_database_is_refused_without_changes(sessions):
    url = URL.create(
        "postgresql+psycopg", username="legal_client_tracker_demo",
        password=os.environ["POSTGRES_PASSWORD"], host="db", database="postgres",
    )
    from sqlalchemy import create_engine
    wrong_engine = create_engine(url)
    try:
        with Session(wrong_engine) as db:
            with pytest.raises(RuntimeError, match="выделенной"):
                reset_demo_data(db, confirmed=True)
    finally:
        wrong_engine.dispose()
    assert count_clients(sessions) == 8


def test_wrong_actual_role_is_refused_without_changes(sessions):
    url = URL.create(
        "postgresql+psycopg", username=os.environ["POSTGRES_BOOTSTRAP_USER"],
        password=os.environ["POSTGRES_BOOTSTRAP_PASSWORD"], host="db", database="legal_client_tracker_demo",
    )
    from sqlalchemy import create_engine
    wrong_engine = create_engine(url)
    try:
        with Session(wrong_engine) as db:
            with pytest.raises(RuntimeError, match="выделенной"):
                reset_demo_data(db, confirmed=True)
    finally:
        wrong_engine.dispose()
    assert count_clients(sessions) == 8


def test_concurrent_client_limit_on_postgres(sessions):
    with sessions() as db:
        reset_demo_data(db, confirmed=True)
    with sessions() as db:
        db.add_all(Client(name=f"Near limit {i}", phone="+100") for i in range(91))
        db.commit()
    assert count_clients(sessions) == 99
    barrier = Barrier(2)

    def create_one(index):
        barrier.wait()
        with sessions() as db:
            try:
                create_client(db, ClientCreate(name=f"Concurrent {index}", phone="+100"))
                return 201
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create_one, range(2)))
    assert sorted(results) == [201, 409]
    assert count_clients(sessions) == 100
    with sessions() as db:
        reset_demo_data(db, confirmed=True)
    assert count_clients(sessions) == 8
