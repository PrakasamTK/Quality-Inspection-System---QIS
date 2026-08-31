"""Create tables and make sure reference data exists."""

from __future__ import annotations

from sqlalchemy import text

from app.core.config import settings
from app.core.logging import get_logger
from app.db.base import Base
from app.db.session import engine, session_scope

log = get_logger(__name__)


def _ensure_sqlite_columns() -> None:
    """Repair stale SQLite databases created before a field was added."""
    if not settings.DATABASE_URL.startswith("sqlite"):
        return

    from app import models  # noqa: F401  (registers every mapper)

    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            result = conn.execute(text(f"PRAGMA table_info({table.name})")).mappings().all()
            existing = {row["name"] for row in result}
            for column in table.columns:
                if column.name in existing:
                    continue
                column_type = column.type.compile(dialect=conn.dialect)
                sql = f"ALTER TABLE {table.name} ADD COLUMN {column.name} {column_type}"
                if not column.nullable and not column.primary_key and column.default is None:
                    sql += " NOT NULL"
                conn.execute(text(sql))
                log.warning("Added missing SQLite column %s.%s", table.name, column.name)


def create_tables() -> None:
    from app import models  # noqa: F401  (registers every mapper)

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_columns()
    log.info("Database schema ready (%d tables)", len(Base.metadata.tables))


def init_db(seed: bool = True) -> None:
    create_tables()
    if seed:
        from app.db.seed import seed_reference_data, seed_history

        with session_scope() as db:
            seed_reference_data(db)
            seed_history(db)
