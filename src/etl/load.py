"""Load: write transformed DataFrames into the SQLite warehouse."""

import os
import sqlite3
from contextlib import closing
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


class DataQualityError(ValueError):
    """Raised when transformed data violates warehouse constraints before loading."""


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
    """Count duplicate and null primary keys.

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


def validate(transformed: dict[str, pd.DataFrame]) -> list[tuple[str, int, int, int]]:
    """Check every table's primary keys before anything is written.

    Runs after transform(), i.e. after the intentional cleanups (such as
    de-duplicating review_id), so any remaining duplicate or null PK is a bug
    or an unexpected change in the source data. SQLite alone would not catch
    null PKs: it allows NULL in non-INTEGER PRIMARY KEY columns.

    Returns:
        (table, rows, duplicate_pks, null_pks) for each table present.

    Raises:
        DataQualityError: if any table has duplicate or null primary keys.
    """
    stats: list[tuple[str, int, int, int]] = []
    for table in _TABLE_ORDER:
        df = transformed.get(table)
        if df is None:
            continue
        dupes, nulls = _validate_rows_before_load(table, df)
        stats.append((table, len(df), dupes, nulls))

    problems = [
        f"{table}: {dupes} duplicate / {nulls} null PKs"
        for table, _, dupes, nulls in stats
        if dupes or nulls
    ]
    if problems:
        raise DataQualityError("Primary key validation failed:\n  " + "\n  ".join(problems))
    return stats


def load(transformed: dict[str, pd.DataFrame], db_path: Path = DATABASE_PATH) -> Engine:
    """Build the warehouse from scratch and atomically replace any existing one.

    1. Validates primary keys for every table (raises before writing anything).
    2. Builds a fresh database in a temp file next to db_path: runs the DDL,
       then inserts in dependency-safe order (dimensions before facts) with
       SQLite foreign-key enforcement on.
    3. Swaps the temp file into place with os.replace, so reruns are safe and
       a failed run leaves the previous database untouched.

    Args:
        transformed: dict of target table name → DataFrame.
        db_path: SQLite file to write (defaults to the configured DATABASE_PATH).

    Returns:
        SQLAlchemy Engine connected to the populated database.
    """
    stats = validate(transformed)

    db_path = Path(db_path)
    tmp_path = db_path.with_name(db_path.name + ".tmp")
    tmp_path.unlink(missing_ok=True)

    try:
        # Execute DDL via raw sqlite3 (simpler for multi-statement SQL).
        with closing(sqlite3.connect(tmp_path)) as conn:
            conn.executescript(_read_ddl())

        tmp_engine = create_engine(f"sqlite:///{tmp_path}", echo=False)
        event.listen(tmp_engine, "connect", _enable_fk_pragma)
        try:
            for table in _TABLE_ORDER:
                df = transformed.get(table)
                if df is None:
                    continue
                df.to_sql(
                    name=table,
                    con=tmp_engine,
                    if_exists="append",
                    index=False,
                    chunksize=_CHUNK_SIZE,
                )
        finally:
            tmp_engine.dispose()

        os.replace(tmp_path, db_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise

    # Print summary
    print("=" * 72)
    print("LOAD COMPLETE")
    print("=" * 72)
    print(f"{'table':<30} {'rows':>8} {'dupe_pks':>10} {'null_pks':>10}")
    print("-" * 58)
    for table, rows, dupes, nulls in stats:
        print(f"{table:<30} {rows:>8,} {dupes:>10,} {nulls:>10,}")

    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    event.listen(engine, "connect", _enable_fk_pragma)
    return engine
