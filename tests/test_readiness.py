from sqlalchemy.exc import OperationalError


def test_readiness_with_database(api):
    response = api("GET", "/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_hides_database_error(api, monkeypatch):
    def unavailable_session():
        raise OperationalError("SELECT 1", {}, Exception("private connection detail"))

    monkeypatch.setattr("app.main.SessionLocal", unavailable_session)
    response = api("GET", "/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "private connection detail" not in response.text
