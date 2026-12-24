"""Idempotent database migration runner using SQLAlchemy metadata."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.database.connection import Base, engine, init_db  # noqa: E402
from app.database import models  # noqa: E402, F401


def run_migrations() -> None:
    init_db()
    table_names = sorted(Base.metadata.tables.keys())
    print(f"Migrations applied successfully. Tables ({len(table_names)}): {', '.join(table_names)}")


if __name__ == "__main__":
    run_migrations()
