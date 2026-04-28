"""Pydantic models for API responses."""

from datetime import date as date_type

from pydantic import BaseModel

# ── Orders ────────────────────────────────────────────────────────────────────


class OrderSummary(BaseModel):
    order_id: str
    order_status: str
    purchase_date: date_type
    delivery_days_actual: float | None = None
    is_delivered: bool
    is_delivered_on_time: bool | None = None
    customer_state: str

    model_config = {"from_attributes": True}


class OrderItem(BaseModel):
    product_id: str
    product_category: str | None = None
    price: float
    freight_value: float
    seller_id: str

    model_config = {"from_attributes": True}


class OrderDetail(BaseModel):
    order_id: str
    order_status: str
    purchase_date: date_type
    delivery_days_actual: float | None = None
    is_delivered: bool
    is_delivered_on_time: bool | None = None
    customer_state: str
    customer_city: str
    items: list[OrderItem] = []

    model_config = {"from_attributes": True}


# ── Customers ─────────────────────────────────────────────────────────────────


class CustomerDetail(BaseModel):
    customer_id: str
    customer_unique_id: str
    customer_city: str
    customer_state: str
    total_orders: int
    total_spent: float
    avg_review_score: float | None = None

    model_config = {"from_attributes": True}


# ── Products ──────────────────────────────────────────────────────────────────


class ProductSummary(BaseModel):
    product_id: str
    category_english: str | None = None
    units_sold: int
    total_revenue: float

    model_config = {"from_attributes": True}


# ── Sellers ───────────────────────────────────────────────────────────────────


class SellerSummary(BaseModel):
    seller_id: str
    seller_city: str
    seller_state: str
    orders_fulfilled: int
    total_revenue: float
    avg_review_score: float | None = None

    model_config = {"from_attributes": True}


# ── Analytics ─────────────────────────────────────────────────────────────────


class MonthlyRevenue(BaseModel):
    year: int
    month: int
    month_name: str
    total_orders: int
    gross_revenue: float
    avg_order_value: float
    revenue_change_mom: float | None = None

    model_config = {"from_attributes": True}


class CategoryRevenue(BaseModel):
    category: str
    revenue: float
    order_count: int
    revenue_pct: float

    model_config = {"from_attributes": True}


class CustomerSegment(BaseModel):
    segment: str
    customer_count: int
    pct_of_total: float

    model_config = {"from_attributes": True}


class DeliveryByState(BaseModel):
    customer_state: str
    delivered_orders: int
    avg_delivery_days: float
    on_time_pct: float

    model_config = {"from_attributes": True}


class ReviewDistribution(BaseModel):
    review_score: int
    review_count: int
    pct_of_total: float

    model_config = {"from_attributes": True}


class PaginatedResponse(BaseModel):
    items: list
    total: int
    page: int
    page_size: int
    total_pages: int
