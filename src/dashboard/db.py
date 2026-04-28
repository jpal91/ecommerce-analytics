"""Cached database connection for the Streamlit dashboard."""

import streamlit as st
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session

from src.config import DATABASE_URL


def _enable_fk_pragma(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


@st.cache_resource
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine."""
    engine = create_engine(DATABASE_URL, echo=False)
    event.listen(Engine, "connect", _enable_fk_pragma)
    return engine


@st.cache_data(ttl="10m")
def query(sql: str, params: dict | None = None) -> list[dict]:
    """Run a SQL query and return results as a list of dicts.

    Results are cached for 10 minutes.
    """
    engine = get_engine()
    with Session(engine) as session:
        rows = session.execute(text(sql), params or {}).mappings().all()
        return [dict(r) for r in rows]


def query_scalar(sql: str, params: dict | None = None):
    """Run a query that returns a single scalar value."""
    engine = get_engine()
    with Session(engine) as session:
        return session.execute(text(sql), params or {}).scalar()
