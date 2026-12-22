from typing import Annotated
from contextlib import nullcontext

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings as app_settings
from app.demo_guard import demo_mutation_lock
from app.models import Client
from app.schemas import ClientCreate, ClientRead, ClientStatusUpdate
from app.services.clients import create_client, list_clients, update_client_status

router = APIRouter(prefix="/api/clients", tags=["clients"])


@router.get("", response_model=list[ClientRead], status_code=status.HTTP_200_OK)
def get_clients(db: Annotated[Session, Depends(get_db)]):
    return list_clients(db)


@router.post("", response_model=ClientRead, response_model_exclude_none=True, status_code=status.HTTP_201_CREATED)
def post_client(client_data: ClientCreate, db: Annotated[Session, Depends(get_db)]):
    return create_client(db, client_data)


@router.patch("/{client_id}/status", response_model=ClientRead, status_code=status.HTTP_200_OK)
def patch_client_status(
    client_id: int,
    status_data: ClientStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
):
    with demo_mutation_lock(db) if app_settings.DEMO_MODE else nullcontext():
        client = db.get(Client, client_id)
        if client is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
        return update_client_status(db, client, status_data)
