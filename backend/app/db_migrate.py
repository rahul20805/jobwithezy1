from sqlalchemy import text
from .database import Base, engine


def run_migrations() -> None:
    """Create normalized Phase 1 tables and record schema version idempotently."""
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version VARCHAR(64) PRIMARY KEY, "
                "applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        conn.execute(
            text("INSERT OR IGNORE INTO schema_migrations (version) VALUES (:v)")
            if engine.dialect.name == "sqlite"
            else text(
                "INSERT INTO schema_migrations (version) VALUES (:v) ON CONFLICT (version) DO NOTHING"
            ),
            {"v": "0002_phase2"},
        )
