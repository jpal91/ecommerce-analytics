"""The standalone analytics queries in sql/queries/analytics.sql run and return sane results."""

import re
import sqlite3
from contextlib import closing

import pytest

from src.config import ROOT


def _queries() -> list[str]:
    sql = (ROOT / "sql" / "queries" / "analytics.sql").read_text(encoding="utf-8")
    sql = re.sub(r"--[^\n]*", "", sql)
    return [q.strip() for q in sql.split(";") if q.strip()]


QUERIES = _queries()


def test_file_has_ten_queries():
    assert len(QUERIES) == 10


@pytest.mark.parametrize("index", range(len(QUERIES)), ids=lambda i: f"query_{i + 1}")
def test_query_runs(test_db_path, index):
    with closing(sqlite3.connect(test_db_path)) as conn:
        rows = conn.execute(QUERIES[index]).fetchall()
    assert rows


def test_monthly_avg_order_value_is_per_order(test_db_path):
    with closing(sqlite3.connect(test_db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(QUERIES[0]).fetchall()
    oct_2017 = next(r for r in rows if (r["year"], r["month"]) == (2017, 10))
    assert oct_2017["avg_order_value"] == 205.0
