"""Shared fixtures for the test suite."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api.database import dispose_db, init_db


@pytest.fixture
def sample_orders() -> pd.DataFrame:
    """Minimal orders DataFrame covering key edge cases."""
    return pd.DataFrame(
        {
            "order_id": ["ord1", "ord2", "ord3", "ord4"],
            "customer_id": ["cust1", "cust2", "cust3", "cust4"],
            "order_status": ["delivered", "shipped", "delivered", "canceled"],
            "order_purchase_timestamp": [
                "2017-10-01 08:00:00",
                "2017-10-02 09:00:00",
                "2017-10-03 10:00:00",
                "2017-10-04 11:00:00",
            ],
            "order_approved_at": [
                "2017-10-01 09:00:00",
                "2017-10-02 10:00:00",
                "2017-10-03 11:00:00",
                None,  # canceled order, never approved
            ],
            "order_delivered_carrier_date": [
                "2017-10-10 12:00:00",
                None,  # not yet delivered to carrier
                "2017-10-15 12:00:00",
                None,
            ],
            "order_delivered_customer_date": [
                "2017-10-15 14:00:00",
                None,  # not yet delivered
                "2017-10-20 14:00:00",
                None,
            ],
            "order_estimated_delivery_date": [
                "2017-10-20 00:00:00",
                "2017-10-20 00:00:00",
                "2017-10-18 00:00:00",  # delivered late (actual > estimated)
                "2017-10-20 00:00:00",
            ],
        }
    )


@pytest.fixture
def sample_products() -> pd.DataFrame:
    """Products with the known source typo (lenght)."""
    return pd.DataFrame(
        {
            "product_id": ["p1", "p2", "p3"],
            "product_category_name": ["cama_mesa_banho", "beleza_saude", None],
            "product_name_lenght": [50.0, 40.0, None],
            "product_description_lenght": [200.0, 150.0, None],
            "product_photos_qty": [3.0, 2.0, None],
            "product_weight_g": [1000.0, 500.0, None],
            "product_length_cm": [50.0, 30.0, None],
            "product_height_cm": [20.0, 15.0, None],
            "product_width_cm": [30.0, 20.0, None],
        }
    )


@pytest.fixture
def sample_customers() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_id": ["cust1", "cust2", "cust3", "cust4"],
            "customer_unique_id": ["uniq1", "uniq2", "uniq3", "uniq4"],
            "customer_zip_code_prefix": [12345, 23456, 34567, 45678],
            "customer_city": ["sao paulo", "rio de janeiro", "belo horizonte", "curitiba"],
            "customer_state": ["SP", "RJ", "MG", "PR"],
        }
    )


@pytest.fixture
def sample_reviews() -> pd.DataFrame:
    """Reviews with a duplicate review_id to test dedup logic."""
    return pd.DataFrame(
        {
            "review_id": ["r1", "r2", "r2", "r3"],  # r2 is duplicated
            "order_id": ["ord1", "ord2", "ord2", "ord3"],
            "review_score": [5, 4, 4, 1],
            "review_comment_title": ["Great", "Good", "Good", None],
            "review_comment_message": ["Loved it", "Nice product", "Nice product", None],
            "review_creation_date": [
                "2017-10-16",
                "2017-10-17",
                "2017-10-17",
                "2017-10-21",
            ],
            "review_answer_timestamp": [
                "2017-10-17 10:00:00",
                "2017-10-18 10:00:00",
                "2017-10-18 10:00:00",
                "2017-10-22 10:00:00",
            ],
        }
    )


@pytest.fixture
def sample_order_payments() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": ["ord1", "ord1", "ord3"],
            "payment_sequential": [1, 2, 1],
            "payment_type": ["credit_card", "voucher", "boleto"],
            "payment_installments": [3, 1, 1],
            "payment_value": [85.0, 85.0, 150.0],
        }
    )


@pytest.fixture
def sample_order_items() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": ["ord1", "ord1", "ord2", "ord3"],
            "order_item_id": [1, 2, 1, 1],
            "product_id": ["p1", "p2", "p3", "p1"],
            "seller_id": ["s1", "s2", "s1", "s3"],
            "price": [150.0, 45.0, 200.0, 150.0],
            "freight_value": [20.0, 10.0, 25.0, 15.0],
            "shipping_limit_date": [
                "2017-10-05",
                "2017-10-05",
                "2017-10-06",
                "2017-10-07",
            ],
        }
    )


@pytest.fixture
def sample_sellers() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "seller_id": ["s1", "s2", "s3"],
            "seller_zip_code_prefix": [11111, 22222, 33333],
            "seller_city": ["sao paulo", "campinas", "belo horizonte"],
            "seller_state": ["SP", "SP", "MG"],
        }
    )


@pytest.fixture
def sample_category_translations() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "product_category_name": ["cama_mesa_banho", "beleza_saude"],
            "product_category_name_english": ["bed_bath_table", "health_beauty"],
        }
    )


@pytest.fixture
def sample_geolocation() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "geolocation_zip_code_prefix": [12345, 23456],
            "geolocation_lat": [-23.5, -22.9],
            "geolocation_lng": [-46.6, -43.2],
            "geolocation_city": ["sao paulo", "rio de janeiro"],
            "geolocation_state": ["SP", "RJ"],
        }
    )


@pytest.fixture
def all_source_dfs(
    sample_orders,
    sample_products,
    sample_customers,
    sample_reviews,
    sample_order_items,
    sample_order_payments,
    sample_sellers,
    sample_category_translations,
    sample_geolocation,
) -> dict[str, pd.DataFrame]:
    """All source DataFrames keyed by their raw table names."""
    return {
        "olist_orders_dataset": sample_orders,
        "olist_products_dataset": sample_products,
        "olist_customers_dataset": sample_customers,
        "olist_order_reviews_dataset": sample_reviews,
        "olist_order_items_dataset": sample_order_items,
        "olist_order_payments_dataset": sample_order_payments,
        "olist_sellers_dataset": sample_sellers,
        "product_category_name_translation": sample_category_translations,
        "olist_geolocation_dataset": sample_geolocation,
    }


@pytest.fixture
def api_client():
    """FastAPI TestClient with DB initialized."""
    init_db()
    from src.api.main import app

    client = TestClient(app)
    yield client
    dispose_db()
