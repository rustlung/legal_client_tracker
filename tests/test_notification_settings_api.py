from sqlalchemy.orm import Session

from app.models import NotificationSettings


def test_get_notification_settings_returns_id_1(api):
    response = api("GET", "/api/settings/notifications")

    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_put_enables_telegram_with_chat_id(api):
    response = api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": True,
            "email_enabled": False,
            "telegram_chat_id": "12345",
            "email_to": None,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["telegram_enabled"] is True
    assert data["telegram_chat_id"] == "12345"


def test_put_enables_email_with_valid_email(api):
    response = api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": False,
            "email_enabled": True,
            "telegram_chat_id": None,
            "email_to": "admin@example.com",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["email_enabled"] is True
    assert data["email_to"] == "admin@example.com"


def test_put_enables_both_channels(api):
    response = api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": True,
            "email_enabled": True,
            "telegram_chat_id": "12345",
            "email_to": "admin@example.com",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["telegram_enabled"] is True
    assert data["email_enabled"] is True


def test_put_disables_both_channels(api):
    response = api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": False,
            "email_enabled": False,
            "telegram_chat_id": "",
            "email_to": "",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["telegram_enabled"] is False
    assert data["email_enabled"] is False
    assert data["telegram_chat_id"] is None
    assert data["email_to"] is None


def test_telegram_enabled_without_chat_id_returns_422(api):
    response = api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": True,
            "email_enabled": False,
            "telegram_chat_id": "",
            "email_to": None,
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Укажите Telegram Chat ID, если Telegram-уведомления включены"


def test_email_enabled_without_email_returns_422(api):
    response = api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": False,
            "email_enabled": True,
            "telegram_chat_id": None,
            "email_to": "",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Укажите email получателя, если email-уведомления включены"


def test_invalid_email_returns_422(api):
    response = api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": False,
            "email_enabled": True,
            "telegram_chat_id": None,
            "email_to": "not-an-email",
        },
    )

    assert response.status_code == 422


def test_get_creates_id_1_if_missing(api, db_session: Session):
    existing = db_session.get(NotificationSettings, 1)
    if existing is not None:
        db_session.delete(existing)
        db_session.commit()

    response = api("GET", "/api/settings/notifications")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert db_session.get(NotificationSettings, 1) is not None


def test_test_notification_returns_400_when_all_channels_disabled(api):
    api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": False,
            "email_enabled": False,
            "telegram_chat_id": None,
            "email_to": None,
        },
    )

    response = api("POST", "/api/settings/notifications/test")

    assert response.status_code == 400
    assert response.json() == {"detail": "Не выбран ни один канал уведомлений"}


def test_test_notification_returns_only_telegram_channel(api):
    api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": True,
            "email_enabled": False,
            "telegram_chat_id": "12345",
            "email_to": None,
        },
    )

    response = api("POST", "/api/settings/notifications/test")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "stub"
    assert data["channels"] == ["telegram"]


def test_test_notification_returns_only_email_channel(api):
    api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": False,
            "email_enabled": True,
            "telegram_chat_id": None,
            "email_to": "admin@example.com",
        },
    )

    response = api("POST", "/api/settings/notifications/test")

    assert response.status_code == 200
    assert response.json()["channels"] == ["email"]


def test_test_notification_returns_both_channels(api):
    api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": True,
            "email_enabled": True,
            "telegram_chat_id": "12345",
            "email_to": "admin@example.com",
        },
    )

    response = api("POST", "/api/settings/notifications/test")

    assert response.status_code == 200
    assert response.json()["channels"] == ["telegram", "email"]


def test_test_notification_endpoint_returns_no_secrets(api):
    api(
        "PUT",
        "/api/settings/notifications",
        json={
            "telegram_enabled": True,
            "email_enabled": True,
            "telegram_chat_id": "12345",
            "email_to": "admin@example.com",
        },
    )

    response = api("POST", "/api/settings/notifications/test")

    assert response.status_code == 200
    data = response.json()
    assert "token" not in data
    assert "api_key" not in data
    assert "status" in data
    assert data["message"] == "Тестовый режим: сервисы уведомлений еще не подключены"
