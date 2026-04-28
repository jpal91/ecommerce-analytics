"""Unit tests for the transform module."""

import pandas as pd

from src.etl.transform import (
    build_dim_category,
    build_dim_customer,
    build_dim_date,
    build_dim_product,
    build_fact_order_reviews,
    build_fact_orders,
    transform,
)


class TestDimDate:
    def test_collects_dates_from_all_columns(self, all_source_dfs):
        result = build_dim_date(all_source_dfs)

        # Should find dates from orders, items, and reviews
        assert len(result) >= 10  # multiple unique dates across sources

    def test_date_id_is_yyyy_mm_dd(self, all_source_dfs):
        result = build_dim_date(all_source_dfs)
        assert result["date_id"].str.match(r"^\d{4}-\d{2}-\d{2}$").all()

    def test_calendar_attributes(self, all_source_dfs):
        result = build_dim_date(all_source_dfs)
        row = result[result["date_id"] == "2017-10-01"].iloc[0]

        assert row["year"] == 2017
        assert row["month"] == 10
        assert row["day"] == 1
        assert row["month_name"] == "October"
        assert row["quarter"] == 4
        # 2017-10-01 was a Sunday → day_of_week 6, is_weekend = 1
        assert row["day_of_week"] == 6
        assert row["is_weekend"] == 1

    def test_no_duplicate_dates(self, all_source_dfs):
        result = build_dim_date(all_source_dfs)
        assert result["date_id"].is_unique


class TestDimCustomer:
    def test_preserves_columns(self, sample_customers):
        result = build_dim_customer(sample_customers)
        expected_cols = [
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ]
        assert list(result.columns) == expected_cols
        assert len(result) == 4


class TestDimCategory:
    def test_includes_existing_translations(self, sample_category_translations):
        result = build_dim_category(sample_category_translations, {"beleza_saude"})
        assert "beleza_saude" in result["product_category_name"].values
        assert "health_beauty" in result["product_category_name_english"].values

    def test_fills_missing_categories(self, sample_category_translations):
        # "cool_stuff" doesn't exist in translations
        result = build_dim_category(
            sample_category_translations,
            {"cama_mesa_banho", "beleza_saude", "cool_stuff"},
        )
        assert len(result) == 3
        cool_row = result[result["product_category_name"] == "cool_stuff"].iloc[0]
        assert cool_row["product_category_name_english"] == "cool_stuff"


class TestDimProduct:
    def test_fixes_name_typo(self, sample_products):
        result = build_dim_product(sample_products)
        assert "product_name_length" in result.columns
        assert "product_name_lenght" not in result.columns
        assert "product_description_length" in result.columns
        assert "product_description_lenght" not in result.columns

    def test_keeps_all_product_ids(self, sample_products):
        result = build_dim_product(sample_products)
        assert set(result["product_id"]) == {"p1", "p2", "p3"}


class TestFactOrders:
    def test_date_ids_converted(self, sample_orders):
        result = build_fact_orders(sample_orders)
        assert result.loc[0, "order_purchase_date_id"] == "2017-10-01"
        assert result.loc[0, "order_approved_date_id"] == "2017-10-01"

    def test_null_date_when_missing(self, sample_orders):
        result = build_fact_orders(sample_orders)
        # ord4 is canceled, never approved
        assert pd.isna(result.loc[3, "order_approved_date_id"])
        assert pd.isna(result.loc[3, "order_delivered_customer_date_id"])

    def test_is_delivered_flag(self, sample_orders):
        result = build_fact_orders(sample_orders)
        assert result.loc[0, "is_delivered"] == 1  # delivered
        assert result.loc[1, "is_delivered"] == 0  # shipped, not delivered
        assert result.loc[3, "is_delivered"] == 0  # canceled

    def test_delivery_days_actual(self, sample_orders):
        result = build_fact_orders(sample_orders)
        # ord1: purchased Oct 1 08:00, delivered Oct 15 14:00 → 14.25 days
        assert result.loc[0, "delivery_days_actual"] == 14.25
        # ord2: not delivered → NaN
        assert pd.isna(result.loc[1, "delivery_days_actual"])

    def test_is_delivered_on_time(self, sample_orders):
        result = build_fact_orders(sample_orders)
        # ord1: delivered Oct 15, estimated Oct 20 → on time (1)
        assert result.loc[0, "is_delivered_on_time"] == 1
        # ord3: delivered Oct 20, estimated Oct 18 → late (0)
        assert result.loc[2, "is_delivered_on_time"] == 0
        # ord2: not yet delivered → None
        assert pd.isna(result.loc[1, "is_delivered_on_time"])
        # ord4: canceled → None
        assert pd.isna(result.loc[3, "is_delivered_on_time"])

    def test_derived_delivery_days_estimated(self, sample_orders):
        result = build_fact_orders(sample_orders)
        # ord1: purchased Oct 1 08:00, estimated Oct 20 00:00 → 18.67 days
        assert abs(result.loc[0, "delivery_days_estimated"] - 18.667) < 0.001


class TestFactOrderReviews:
    def test_deduplicates_review_ids(self, sample_reviews):
        result = build_fact_order_reviews(sample_reviews)
        # 4 input rows, r2 duplicated → 3 output rows
        assert len(result) == 3
        assert result["review_id"].is_unique
        assert set(result["review_id"]) == {"r1", "r2", "r3"}

    def test_keeps_first_occurrence(self, sample_reviews):
        result = build_fact_order_reviews(sample_reviews)
        r2 = result[result["review_id"] == "r2"].iloc[0]
        # First r2 had review_score=4
        assert r2["review_score"] == 4


class TestTransformOrchestrator:
    def test_returns_all_expected_tables(self, all_source_dfs):
        result = transform(all_source_dfs)
        expected = {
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
        }
        assert set(result.keys()) == expected

    def test_fact_orders_have_derived_columns(self, all_source_dfs):
        result = transform(all_source_dfs)
        orders = result["fact_orders"]
        for col in [
            "delivery_days_actual",
            "delivery_days_estimated",
            "is_delivered",
            "is_delivered_on_time",
        ]:
            assert col in orders.columns

    def test_dim_category_covers_all_products(self, all_source_dfs):
        result = transform(all_source_dfs)
        product_categories = set(
            all_source_dfs["olist_products_dataset"]["product_category_name"].dropna()
        )
        dim_categories = set(result["dim_category"]["product_category_name"])
        assert product_categories <= dim_categories
