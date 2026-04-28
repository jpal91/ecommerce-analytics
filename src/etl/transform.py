"""Transform: convert raw DataFrames into star-schema-ready DataFrames."""

import pandas as pd

# ── Helpers ───────────────────────────────────────────────────────────────────


def _date_id(series: pd.Series) -> pd.Series:
    """Convert a datetime series to date_id strings (YYYY-MM-DD)."""
    dt = pd.to_datetime(series, errors="coerce")
    return dt.dt.strftime("%Y-%m-%d")


def _parse_date(series: pd.Series) -> pd.Series:
    """Parse a string column to datetime."""
    return pd.to_datetime(series, errors="coerce")


# ── Dimension builders ────────────────────────────────────────────────────────


def build_dim_date(dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Build a date dimension from every date column found across all sources.

    Scans all known date-bearing columns, collects unique dates, and
    enriches them with calendar attributes.
    """
    date_columns: list[tuple[str, str]] = [
        ("olist_orders_dataset", "order_purchase_timestamp"),
        ("olist_orders_dataset", "order_approved_at"),
        ("olist_orders_dataset", "order_delivered_carrier_date"),
        ("olist_orders_dataset", "order_delivered_customer_date"),
        ("olist_orders_dataset", "order_estimated_delivery_date"),
        ("olist_order_items_dataset", "shipping_limit_date"),
        ("olist_order_reviews_dataset", "review_creation_date"),
        ("olist_order_reviews_dataset", "review_answer_timestamp"),
    ]

    all_dates: set[pd.Timestamp] = set()
    for table_name, col in date_columns:
        df = dfs.get(table_name)
        if df is not None and col in df.columns:
            parsed = _parse_date(df[col])
            # Normalize to date-only (drop time component) before collecting
            date_only = parsed.dropna().dt.normalize().unique()
            all_dates.update(date_only)

    dates = pd.DatetimeIndex(sorted(all_dates))

    return pd.DataFrame({
        "date_id": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "month": dates.month,
        "day": dates.day,
        "day_of_week": dates.dayofweek,  # 0=Monday
        "day_name": dates.day_name(),
        "month_name": dates.month_name(),
        "quarter": dates.quarter,
        "is_weekend": (dates.dayofweek >= 5).astype(int),
    })


def build_dim_customer(df: pd.DataFrame) -> pd.DataFrame:
    """Build customer dimension — direct 1:1 mapping."""
    return df[
        [
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ]
    ].copy()


def build_dim_category(
    translations: pd.DataFrame, all_categories: set[str]
) -> pd.DataFrame:
    """Build product category dimension (Portuguese → English).

    Ensures every category referenced by dim_product exists, filling in
    missing translations with the original name as the English equivalent.
    """
    out = translations.rename(
        columns={
            "product_category_name": "product_category_name",
            "product_category_name_english": "product_category_name_english",
        }
    ).copy()

    # Find categories from products that lack a translation row.
    existing = set(out["product_category_name"])
    missing = all_categories - existing

    if missing:
        fill = pd.DataFrame({
            "product_category_name": sorted(missing),
            "product_category_name_english": sorted(missing),
        })
        out = pd.concat([out, fill], ignore_index=True)

    return out


def build_dim_product(df: pd.DataFrame) -> pd.DataFrame:
    """Build product dimension.

    Fixes known source typos (lenght → length) and casts numeric columns.
    """
    out = df.rename(
        columns={
            "product_name_lenght": "product_name_length",
            "product_description_lenght": "product_description_length",
        }
    ).copy()

    # Cast numeric columns (currently float64 from pandas read_csv with nulls)
    for col in [
        "product_name_length",
        "product_description_length",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    return out[
        [
            "product_id",
            "product_category_name",
            "product_name_length",
            "product_description_length",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ]
    ]


def build_dim_seller(df: pd.DataFrame) -> pd.DataFrame:
    """Build seller dimension — direct 1:1 mapping."""
    return df[
        [
            "seller_id",
            "seller_zip_code_prefix",
            "seller_city",
            "seller_state",
        ]
    ].copy()


def build_dim_geolocation(df: pd.DataFrame) -> pd.DataFrame:
    """Build geolocation lookup table. Kept as-is; zip codes may repeat."""
    return df[
        [
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ]
    ].copy()


# ── Fact builders ─────────────────────────────────────────────────────────────


def build_fact_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Build the core orders fact table with derived delivery metrics."""
    out = pd.DataFrame()
    out["order_id"] = df["order_id"]
    out["customer_id"] = df["customer_id"]
    out["order_status"] = df["order_status"]

    # Convert timestamps → date_ids
    out["order_purchase_date_id"] = _date_id(df["order_purchase_timestamp"])
    out["order_approved_date_id"] = _date_id(df["order_approved_at"])
    out["order_delivered_carrier_date_id"] = _date_id(
        df["order_delivered_carrier_date"]
    )
    out["order_delivered_customer_date_id"] = _date_id(
        df["order_delivered_customer_date"]
    )
    out["order_estimated_delivery_date_id"] = _date_id(
        df["order_estimated_delivery_date"]
    )

    # Derived measures
    purchase_dt = _parse_date(df["order_purchase_timestamp"])
    delivered_dt = _parse_date(df["order_delivered_customer_date"])
    estimated_dt = _parse_date(df["order_estimated_delivery_date"])

    out["delivery_days_actual"] = (
        delivered_dt - purchase_dt
    ).dt.total_seconds() / 86400.0
    out["delivery_days_estimated"] = (
        estimated_dt - purchase_dt
    ).dt.total_seconds() / 86400.0
    out["is_delivered"] = df["order_delivered_customer_date"].notna().astype(int)
    out["is_delivered_on_time"] = (
        (delivered_dt <= estimated_dt).astype(int).where(delivered_dt.notna(), None)
    )

    return out


def build_fact_order_items(df: pd.DataFrame) -> pd.DataFrame:
    """Build order items fact table."""
    out = pd.DataFrame()
    out["order_id"] = df["order_id"]
    out["order_item_id"] = df["order_item_id"]
    out["product_id"] = df["product_id"]
    out["seller_id"] = df["seller_id"]
    out["price"] = df["price"]
    out["freight_value"] = df["freight_value"]
    out["shipping_limit_date_id"] = _date_id(df["shipping_limit_date"])
    return out


def build_fact_order_payments(df: pd.DataFrame) -> pd.DataFrame:
    """Build payments fact table."""
    return df[
        [
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ]
    ].copy()


def build_fact_order_reviews(df: pd.DataFrame) -> pd.DataFrame:
    """Build reviews fact table.

    Source data contains duplicate review_id values; we keep the first
    occurrence and drop the rest.
    """
    deduped = df.drop_duplicates(subset="review_id", keep="first").copy()

    out = pd.DataFrame()
    out["review_id"] = deduped["review_id"]
    out["order_id"] = deduped["order_id"]
    out["review_score"] = deduped["review_score"]
    out["review_comment_title"] = deduped["review_comment_title"]
    out["review_comment_message"] = deduped["review_comment_message"]
    out["review_creation_date_id"] = _date_id(deduped["review_creation_date"])
    out["review_answer_date_id"] = _date_id(deduped["review_answer_timestamp"])
    return out


# ── Orchestrator ──────────────────────────────────────────────────────────────


def transform(
    dfs: dict[str, pd.DataFrame],
) -> dict[str, pd.DataFrame]:
    """Run the full transformation phase.

    Args:
        dfs: dict of raw DataFrames keyed by source table name.

    Returns:
        dict mapping target table name → transformed DataFrame.
    """
    result: dict[str, pd.DataFrame] = {}

    # Collect all product categories (needed for dim_category coverage).
    all_categories: set[str] = set(
        dfs["olist_products_dataset"]["product_category_name"].dropna().unique()
    )

    # Dimension tables
    result["dim_date"] = build_dim_date(dfs)
    result["dim_customer"] = build_dim_customer(dfs["olist_customers_dataset"])
    result["dim_category"] = build_dim_category(
        dfs["product_category_name_translation"], all_categories
    )
    result["dim_product"] = build_dim_product(dfs["olist_products_dataset"])
    result["dim_seller"] = build_dim_seller(dfs["olist_sellers_dataset"])
    result["dim_geolocation"] = build_dim_geolocation(dfs["olist_geolocation_dataset"])

    # Fact tables
    result["fact_orders"] = build_fact_orders(dfs["olist_orders_dataset"])
    result["fact_order_items"] = build_fact_order_items(
        dfs["olist_order_items_dataset"]
    )
    result["fact_order_payments"] = build_fact_order_payments(
        dfs["olist_order_payments_dataset"]
    )
    result["fact_order_reviews"] = build_fact_order_reviews(
        dfs["olist_order_reviews_dataset"]
    )

    return result
