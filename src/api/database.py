"""Database connection and FastAPI dependency."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from src.config import DATABASE_URL

_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def _enable_fk_pragma(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


def init_db() -> None:
    """Create engine and configure session factory. Called once at startup."""
    global _engine, _SessionLocal

    _engine = create_engine(DATABASE_URL, echo=False)
    event.listen(Engine, "connect", _enable_fk_pragma)
    _SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False)


def dispose_db() -> None:
    """Dispose the connection pool. Called once at shutdown."""
    if _engine is not None:
        _engine.dispose()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a SQLAlchemy session."""
    if _SessionLocal is None:
        raise RuntimeError("Database not initialized — did the lifespan run?")
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()
