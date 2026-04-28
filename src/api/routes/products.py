"""Product endpoints."""

import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.database import get_db
from src.api.schemas import PaginatedResponse, ProductSummary

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=PaginatedResponse)
def list_products(
    category: str | None = Query(None, description="Filter by category (English name)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """List products with optional category filter, ranked by revenue."""
    where = ""
    params: dict = {}
    if category:
        where = "WHERE cat.product_category_name_english = :category"
        params["category"] = category

    count_sql = f"""
        SELECT COUNT(DISTINCT i.product_id)
        FROM fact_order_items i
        JOIN dim_product p ON i.product_id = p.product_id
        LEFT JOIN dim_category cat
            ON p.product_category_name = cat.product_category_name
        {where}
    """
    total = db.execute(text(count_sql), params).scalar()
    total_pages = max(1, math.ceil(total or 0 / page_size))
    offset = (page - 1) * page_size

    rows = (
        db.execute(
            text(
                f"""
            SELECT i.product_id,
                   cat.product_category_name_english AS category_english,
                   COUNT(*) AS units_sold,
                   ROUND(SUM(i.price), 2) AS total_revenue
            FROM fact_order_items i
            JOIN dim_product p ON i.product_id = p.product_id
            LEFT JOIN dim_category cat
                ON p.product_category_name = cat.product_category_name
            {where}
            GROUP BY i.product_id
            ORDER BY total_revenue DESC
            LIMIT :limit OFFSET :offset
            """
            ),
            {**params, "limit": page_size, "offset": offset},
        )
        .mappings()
        .all()
    )

    return {
        "items": [ProductSummary(**r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }
