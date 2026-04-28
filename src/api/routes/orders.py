"""Order endpoints."""

import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.database import get_db
from src.api.schemas import OrderDetail, OrderItem, OrderSummary, PaginatedResponse

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=PaginatedResponse)
def list_orders(
    status: str | None = Query(None, description="Filter by order_status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """List orders with optional status filter and pagination."""
    where = "WHERE o.order_status = :status" if status else ""
    count_sql = f"SELECT COUNT(*) FROM fact_orders o {where}"
    params = {"status": status} if status else {}

    total = db.execute(text(count_sql), params).scalar()
    total_pages = max(1, math.ceil(total or 0 / page_size))
    offset = (page - 1) * page_size

    rows = (
        db.execute(
            text(
                f"""
            SELECT o.order_id, o.order_status,
                   o.order_purchase_date_id AS purchase_date,
                   o.delivery_days_actual,
                   o.is_delivered, o.is_delivered_on_time,
                   c.customer_state
            FROM fact_orders o
            JOIN dim_customer c ON o.customer_id = c.customer_id
            {where}
            ORDER BY o.order_purchase_date_id DESC
            LIMIT :limit OFFSET :offset
            """
            ),
            {**params, "limit": page_size, "offset": offset},
        )
        .mappings()
        .all()
    )

    return {
        "items": [OrderSummary(**r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/{order_id}", response_model=OrderDetail)
def get_order(order_id: str, db: Session = Depends(get_db)) -> dict:
    """Get a single order with its line items."""
    order = (
        db.execute(
            text(
                """
            SELECT o.order_id, o.order_status,
                   o.order_purchase_date_id AS purchase_date,
                   o.delivery_days_actual,
                   o.is_delivered, o.is_delivered_on_time,
                   c.customer_state, c.customer_city
            FROM fact_orders o
            JOIN dim_customer c ON o.customer_id = c.customer_id
            WHERE o.order_id = :order_id
            """
            ),
            {"order_id": order_id},
        )
        .mappings()
        .first()
    )

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    items = (
        db.execute(
            text(
                """
            SELECT i.product_id, i.price, i.freight_value, i.seller_id,
                   cat.product_category_name_english AS product_category
            FROM fact_order_items i
            JOIN dim_product p ON i.product_id = p.product_id
            LEFT JOIN dim_category cat
                ON p.product_category_name = cat.product_category_name
            WHERE i.order_id = :order_id
            """
            ),
            {"order_id": order_id},
        )
        .mappings()
        .all()
    )

    result = dict(order)
    result["items"] = [OrderItem(**it) for it in items]
    return result
