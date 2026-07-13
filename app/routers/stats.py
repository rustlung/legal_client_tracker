from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.stats import get_client_stats

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", status_code=status.HTTP_200_OK)
def get_stats(db: Annotated[Session, Depends(get_db)]):
    return get_client_stats(db)
