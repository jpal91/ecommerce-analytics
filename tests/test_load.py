"""Tests for the load step: idempotency and pre-load data quality checks."""

import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from src.etl.load import DataQualityError, load
from src.etl.transform import transform
from tests.conftest import make_source_dfs


def _row_counts(db_path) -> dict[str, int]:
    with closing(sqlite3.connect(db_path)) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


@pytest.fixture
def transformed() -> dict[str, pd.DataFrame]:
    return transform(make_source_dfs())


def _load(transformed, db_path) -> None:
    load(transformed, db_path=db_path).dispose()


class TestIdempotentLoad:
    def test_second_run_succeeds_without_duplicating_rows(self, transformed, tmp_path):
        db_path = tmp_path / "warehouse.db"
        _load(transformed, db_path)
        first = _row_counts(db_path)

        _load(transformed, db_path)

        assert _row_counts(db_path) == first
        assert first["fact_orders"] == len(transformed["fact_orders"])

    def test_no_temp_file_left_behind(self, transformed, tmp_path):
        _load(transformed, tmp_path / "warehouse.db")
        assert [p.name for p in tmp_path.iterdir()] == ["warehouse.db"]

    def test_failed_load_keeps_previous_database(self, transformed, tmp_path):
        db_path = tmp_path / "warehouse.db"
        _load(transformed, db_path)
        before = _row_counts(db_path)

        # An order item pointing at a nonexistent product fails the FK check mid-load.
        broken = dict(transformed)
        broken["fact_order_items"] = transformed["fact_order_items"].assign(product_id="missing")
        with pytest.raises(Exception, match="FOREIGN KEY"):
            _load(broken, db_path)

        assert _row_counts(db_path) == before
        assert [p.name for p in tmp_path.iterdir()] == ["warehouse.db"]


class TestPrimaryKeyValidation:
    def test_duplicate_pk_raises(self, transformed, tmp_path):
        sellers = transformed["dim_seller"]
        transformed["dim_seller"] = pd.concat([sellers, sellers.iloc[:1]], ignore_index=True)

        with pytest.raises(DataQualityError, match="dim_seller: 1 duplicate / 0 null"):
            _load(transformed, tmp_path / "warehouse.db")
        assert not any(tmp_path.iterdir())

    def test_null_pk_raises(self, transformed, tmp_path):
        transformed["fact_orders"].loc[0, "order_id"] = None

        with pytest.raises(DataQualityError, match="fact_orders: 0 duplicate / 1 null"):
            _load(transformed, tmp_path / "warehouse.db")

    def test_composite_pk_duplicate_raises(self, transformed, tmp_path):
        transformed["fact_order_items"].loc[1, "order_item_id"] = 1  # ord1 now has item 1 twice

        with pytest.raises(DataQualityError, match="fact_order_items: 1 duplicate"):
            _load(transformed, tmp_path / "warehouse.db")

    def test_intentional_review_dedup_passes(self, transformed, tmp_path):
        # The raw sample reviews contain a duplicate review_id; transform() drops it.
        _load(transformed, tmp_path / "warehouse.db")
