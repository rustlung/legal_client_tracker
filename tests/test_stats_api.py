from sqlalchemy.orm import Session

from app.models import Client, ClientStatus


def test_stats_counts_all_statuses(api, db_session: Session):
    db_session.add_all(
        [
            Client(name="A", phone="1", status=ClientStatus.NEW),
            Client(name="B", phone="2", status=ClientStatus.IN_PROGRESS),
            Client(name="C", phone="3", status=ClientStatus.IN_PROGRESS),
            Client(name="D", phone="4", status=ClientStatus.CLOSED),
        ]
    )
    db_session.commit()

    response = api("GET", "/api/stats")

    assert response.status_code == 200
    assert response.json() == {"new": 1, "in_progress": 2, "closed": 1, "total": 4}


def test_stats_returns_zeroes_without_clients(api):
    response = api("GET", "/api/stats")

    assert response.status_code == 200
    assert response.json() == {"new": 0, "in_progress": 0, "closed": 0, "total": 0}
