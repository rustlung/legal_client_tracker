"""Explicit PostgreSQL check for a disposable M1 Compose project.

Run only with LCT_RUN_POSTGRES_TESTS=1 and a database named
legal_client_tracker_m1_test on the Compose service named db.
This file is intentionally outside pytest's default test_*.py discovery.
"""

import os

import httpx
import pytest
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.init_db import create_demo_clients, create_initial_notification_settings
from app.main import create_app
from app.models import Client, NotificationSettings


@pytest.mark.anyio
async def test_fresh_postgres_schema_seed_and_api(monkeypatch):
    assert os.getenv("LCT_RUN_POSTGRES_TESTS") == "1", "Explicit opt-in required"
    assert os.getenv("POSTGRES_HOST") == "db", "Only the isolated Compose db service is allowed"
    assert os.getenv("POSTGRES_DB") == "legal_client_tracker_m1_test", "Dedicated test database required"
    password = os.getenv("POSTGRES_PASSWORD")
    assert password, "Dedicated database password required"

    url = URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "legal_client_tracker"),
        password=password,
        host="db",
        port=5432,
        database="legal_client_tracker_m1_test",
    )
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT current_database()")) == "legal_client_tracker_m1_test"

        Base.metadata.create_all(bind=engine)
        inspector = inspect(engine)
        assert {"clients", "notification_settings"}.issubset(inspector.get_table_names())
        assert "client_status" in {item["name"] for item in inspector.get_enums()}

        Session = sessionmaker(bind=engine, expire_on_commit=False)
        with Session() as db:
            create_initial_notification_settings(db)
            create_demo_clients(db)
            db.flush()
            settings = db.get(NotificationSettings, 1)
            assert settings is not None
            settings.telegram_enabled = False
            settings.email_enabled = False
            db.commit()
            initial_count = db.scalar(select(func.count(Client.id)))
            assert initial_count >= 3
            assert settings.telegram_enabled is False
            assert settings.email_enabled is False

        with Session() as db:
            create_initial_notification_settings(db)
            create_demo_clients(db)
            db.commit()
            assert db.scalar(select(func.count(Client.id))) == initial_count

        app = create_app(init_database=False)
        monkeypatch.setattr("app.main.SessionLocal", Session)

        def override_db():
            with Session() as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            assert (await client.get("/ready")).status_code == 200
            assert len((await client.get("/api/clients")).json()) == initial_count
            before = (await client.get("/api/stats")).json()
            created = await client.post("/api/clients", json={"name": "M1 Test Client", "phone": "+100"})
            assert created.status_code == 201
            client_id = created.json()["id"]
            changed = await client.patch(f"/api/clients/{client_id}/status", json={"status": "in_progress"})
            assert changed.status_code == 200
            assert changed.json()["status"] == "in_progress"
            after = (await client.get("/api/stats")).json()
            assert after["total"] == before["total"] + 1
            assert after["in_progress"] == before["in_progress"] + 1
            assert (await client.post("/api/clients", json={"name": "Bad", "phone": "1", "status": "bad"})).status_code == 422
            assert (await client.post("/api/clients", json={"name": " ", "phone": "1"})).status_code == 422
            assert (await client.get("/api/settings/notifications")).status_code == 200
            updated = await client.put(
                "/api/settings/notifications",
                json={"telegram_enabled": False, "email_enabled": False, "telegram_chat_id": None, "email_to": None},
            )
            assert updated.status_code == 200

        with Session() as db:
            assert db.get(Client, client_id).status.value == "in_progress"
            assert db.scalar(select(func.count(Client.id))) == initial_count + 1
    finally:
        engine.dispose()
