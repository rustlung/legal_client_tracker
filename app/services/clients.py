from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Client
from app.schemas import ClientCreate, ClientStatusUpdate


def list_clients(db: Session) -> list[Client]:
    return list(db.scalars(select(Client).order_by(Client.created_at.desc(), Client.id.desc())).all())


def create_client(db: Session, client_data: ClientCreate) -> Client:
    client = Client(**client_data.model_dump())
    db.add(client)
    db.commit()
    db.refresh(client)
    handle_client_created(client)
    return client


def update_client_status(db: Session, client: Client, status_data: ClientStatusUpdate) -> Client:
    client.status = status_data.status
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def handle_client_created(client: Client) -> None:
    """Extension point for future notification dispatching after client creation."""
    return None
