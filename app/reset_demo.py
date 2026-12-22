"""Reset only the dedicated demonstration PostgreSQL database.

Run inside the web container: python -m app.reset_demo --confirm-reset-demo
"""

import argparse
import sys
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.demo_data import replace_demo_data
from app.demo_guard import demo_mutation_lock, require_demo_database


def reset_demo_data(
    db: Session,
    *,
    confirmed: bool,
    before_commit: Callable[[], None] | None = None,
) -> None:
    if not confirmed:
        raise RuntimeError("Требуется явное подтверждение --confirm-reset-demo")
    if not settings.DEMO_MODE:
        raise RuntimeError("Сброс разрешён только при DEMO_MODE=true")

    with db.begin():
        require_demo_database(db)
        with demo_mutation_lock(db):
            replace_demo_data(db)
            db.flush()
            if before_commit is not None:
                before_commit()


def main() -> int:
    parser = argparse.ArgumentParser(description="Восстановить исходные демонстрационные данные")
    parser.add_argument("--confirm-reset-demo", action="store_true")
    args = parser.parse_args()
    try:
        with SessionLocal() as db:
            reset_demo_data(db, confirmed=args.confirm_reset_demo)
    except Exception:
        print("Сброс не выполнен: проверьте DEMO_MODE, подтверждение, базу, роль и доступность PostgreSQL.", file=sys.stderr)
        return 1
    print("Демонстрационные данные восстановлены.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
