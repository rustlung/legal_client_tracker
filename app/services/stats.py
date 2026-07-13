from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Client, ClientStatus


def get_client_stats(db: Session) -> dict[str, int]:
    stats = {status.value: 0 for status in ClientStatus}

    rows = db.execute(select(Client.status, func.count(Client.id)).group_by(Client.status)).all()
    for status, count in rows:
        key = status.value if isinstance(status, ClientStatus) else str(status)
        stats[key] = count

    stats["total"] = sum(stats.values())
    return stats
