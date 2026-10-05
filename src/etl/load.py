"""Load: write transformed DataFrames into the SQLite warehouse."""

import sqlite3
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine

from src.config import DATABASE_PATH, ROOT

# Load order: dimensions first (respecting FK dependency chain), then facts.
_TABLE_ORDER: list[str] = [
    "dim_date",
    "dim_customer",
    "dim_category",
    "dim_product",
    "dim_seller",
    "dim_geolocation",
    "fact_orders",
    "fact_order_items",
    "fact_order_payments",
    "fact_order_reviews",
]

# Large tables benefit from chunked inserts when using pandas to_sql.
_CHUNK_SIZE = 5000


def _enable_fk_pragma(dbapi_connection, _connection_record):
    """Enable SQLite foreign-key enforcement on every connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


def _read_ddl() -> str:
    """Read the schema DDL file."""
    ddl_path = ROOT / "sql" / "schema" / "create_tables.sql"
    return ddl_path.read_text(encoding="utf-8")


def _validate_rows_before_load(target: str, df: pd.DataFrame) -> tuple[int, int]:
    """Check for nulls in non-nullable columns and duplicate primary keys.

    Returns (duplicate_pk_count, null_pk_count).
    """
    dupes = 0
    nulls = 0

    pk_map = {
        "dim_date": "date_id",
        "dim_customer": "customer_id",
        "dim_category": "product_category_name",
        "dim_product": "product_id",
        "dim_seller": "seller_id",
        "dim_geolocation": None,  # No PK
        "fact_orders": "order_id",
        "fact_order_items": ("order_id", "order_item_id"),
        "fact_order_payments": ("order_id", "payment_sequential"),
        "fact_order_reviews": "review_id",
    }

    pk = pk_map.get(target)
    if pk is None:
        return 0, 0

    if isinstance(pk, tuple):
        dupes = int(df.duplicated(subset=list(pk)).sum())
        nulls = int(df[list(pk)].isna().any(axis=1).sum())
    else:
        dupes = int(df.duplicated(subset=pk).sum())
        nulls = int(df[pk].isna().sum())

    return dupes, nulls


def load(transformed: dict[str, pd.DataFrame], db_path: Path = DATABASE_PATH) -> Engine:
    """Create the warehouse and populate all tables.

    1. Runs DDL to create tables + indexes.
    2. Inserts data in dependency-safe order (dimensions before facts).
    3. Enables SQLite foreign-key enforcement.

    Args:
        transformed: dict of target table name → DataFrame.
        db_path: SQLite file to write (defaults to the configured DATABASE_PATH).

    Returns:
        SQLAlchemy Engine connected to the populated database.
    """
    ddl = _read_ddl()
    engine = create_engine(f"sqlite:///{db_path}", echo=False)

    # Enable FK pragma on every new connection.
    event.listen(Engine, "connect", _enable_fk_pragma)

    # Execute DDL via raw sqlite3 (simpler for multi-statement SQL).
    with sqlite3.connect(db_path) as conn:
        conn.executescript(ddl)

    # Insert tables in order.
    stats: list[tuple[str, int, int, int]] = []
    for table in _TABLE_ORDER:
        df = transformed.get(table)
        if df is None:
            continue

        dupes, nulls = _validate_rows_before_load(table, df)
        row_count = len(df)

        df.to_sql(
            name=table,
            con=engine,
            if_exists="append",
            index=False,
            chunksize=_CHUNK_SIZE,
        )
        stats.append((table, row_count, dupes, nulls))

    # Print summary
    print("=" * 72)
    print("LOAD COMPLETE")
    print("=" * 72)
    print(f"{'table':<30} {'rows':>8} {'dupe_pks':>10} {'null_pks':>10}")
    print("-" * 58)
    for table, rows, dupes, nulls in stats:
        print(f"{table:<30} {rows:>8,} {dupes:>10,} {nulls:>10,}")

    return engine
