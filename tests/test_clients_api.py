from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models import Client, ClientStatus


def test_create_client_success(api):
    response = api("POST", "/api/clients", json={"name": "Ivan", "phone": "+100", "status": "new"})

    assert response.status_code == 201
    data = response.json()
    assert data["id"]
    assert data["name"] == "Ivan"
    assert data["phone"] == "+100"
    assert data["status"] == "new"


def test_created_client_is_returned_in_clients_list(api):
    created = api("POST", "/api/clients", json={"name": "Maria", "phone": "+200"}).json()

    response = api("GET", "/api/clients")

    assert response.status_code == 200
    assert any(client["id"] == created["id"] for client in response.json())


def test_clients_are_sorted_newest_first(api, db_session: Session):
    older = Client(
        name="Older",
        phone="1",
        status=ClientStatus.NEW,
        created_at=datetime.now(UTC) - timedelta(days=1),
        updated_at=datetime.now(UTC) - timedelta(days=1),
    )
    newer = Client(
        name="Newer",
        phone="2",
        status=ClientStatus.NEW,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add_all([older, newer])
    db_session.commit()

    response = api("GET", "/api/clients")

    assert response.status_code == 200
    names = [client["name"] for client in response.json()]
    assert names == ["Newer", "Older"]


def test_update_client_status_success(api):
    client = api("POST", "/api/clients", json={"name": "Case", "phone": "+300", "status": "new"}).json()

    response = api("PATCH", f"/api/clients/{client['id']}/status", json={"status": "closed"})

    assert response.status_code == 200
    assert response.json()["status"] == "closed"


def test_update_client_status_changes_only_status(api):
    client = api("POST", "/api/clients", json={"name": "Stable", "phone": "+400", "status": "new"}).json()

    response = api("PATCH", f"/api/clients/{client['id']}/status", json={"status": "in_progress"})

    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "in_progress"
    assert updated["name"] == client["name"]
    assert updated["phone"] == client["phone"]
    assert updated["id"] == client["id"]


def test_update_missing_client_status_returns_404(api):
    response = api("PATCH", "/api/clients/999/status", json={"status": "closed"})

    assert response.status_code == 404


def test_invalid_status_returns_422(api):
    response = api("POST", "/api/clients", json={"name": "Ivan", "phone": "+100", "status": "invalid"})

    assert response.status_code == 422


def test_patch_invalid_status_returns_422(api):
    client = api("POST", "/api/clients", json={"name": "Ivan", "phone": "+100", "status": "new"}).json()

    response = api("PATCH", f"/api/clients/{client['id']}/status", json={"status": "invalid"})

    assert response.status_code == 422
def test_empty_name_returns_422(api):
    response = api("POST", "/api/clients", json={"name": " ", "phone": "+100"})

    assert response.status_code == 422
    message = response.json()["detail"][0]["msg"]
    assert message == "Имя клиента обязательно для заполнения"
    assert "Value error" not in message


def test_empty_phone_returns_422(api):
    response = api("POST", "/api/clients", json={"name": "Ivan", "phone": " "})

    assert response.status_code == 422
    message = response.json()["detail"][0]["msg"]
    assert message == "Телефон обязателен для заполнения"
    assert "Value error" not in message



