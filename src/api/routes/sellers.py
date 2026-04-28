"""Seller endpoints."""

import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.database import get_db
from src.api.schemas import PaginatedResponse, SellerSummary

router = APIRouter(prefix="/sellers", tags=["sellers"])


@router.get("", response_model=PaginatedResponse)
def list_sellers(
    state: str | None = Query(None, description="Filter by seller_state (e.g. 'SP')"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """List sellers ranked by revenue, with performance metrics."""
    where = ""
    params: dict = {}
    if state:
        where = "WHERE s.seller_state = :state"
        params["state"] = state.upper()

    count_sql = f"SELECT COUNT(*) FROM dim_seller s {where}"
    total = db.execute(text(count_sql), params).scalar()
    total_pages = max(1, math.ceil(total or 0 / page_size))
    offset = (page - 1) * page_size

    rows = (
        db.execute(
            text(
                f"""
            SELECT s.seller_id, s.seller_city, s.seller_state,
                   COUNT(DISTINCT i.order_id) AS orders_fulfilled,
                   ROUND(COALESCE(SUM(i.price), 0), 2) AS total_revenue,
                   ROUND(AVG(r.review_score), 2) AS avg_review_score
            FROM dim_seller s
            LEFT JOIN fact_order_items i ON s.seller_id = i.seller_id
            LEFT JOIN fact_order_reviews r ON i.order_id = r.order_id
            {where}
            GROUP BY s.seller_id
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
        "items": [SellerSummary(**r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }
