"""Database connection for PostgreSQL (Neon).

Gives the app:
- `engine`      : the live connection to Postgres
- `SessionLocal`: a factory for short-lived database sessions
- `Base`        : the parent class all table models inherit from
- `init_db()`   : creates the tables if they don't exist yet
- `get_db()`    : a FastAPI dependency that hands a session to a route
"""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.config import settings

# prepare_threshold=None keeps things safe with Neon's connection pooler.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args={"prepare_threshold": None},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def init_db():
    """Create all tables that don't exist yet (and apply small column additions)."""
    import backend.models  # noqa: F401 — import so the models register on Base
    Base.metadata.create_all(bind=engine)
    # Lightweight migration: add columns introduced after a table already existed.
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE tenants ADD COLUMN IF NOT EXISTS info VARCHAR(1000) DEFAULT ''"))
        conn.execute(text("ALTER TABLE invites ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'pending'"))
        # Backfill: invites that were already accepted should not show as 'pending'.
        conn.execute(text("UPDATE invites SET status='accepted' WHERE accepted = true AND status <> 'accepted'"))


def get_db():
    """Yield a database session, and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
