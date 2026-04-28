"""Customer endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.database import get_db
from src.api.schemas import CustomerDetail

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("/{customer_unique_id}", response_model=CustomerDetail)
def get_customer(
    customer_unique_id: str, db: Session = Depends(get_db)
) -> CustomerDetail:
    """Get a customer by their unique_id with order history summary."""
    row = (
        db.execute(
            text(
                """
            SELECT c.customer_id, c.customer_unique_id,
                   c.customer_city, c.customer_state,
                   COUNT(DISTINCT o.order_id) AS total_orders,
                   COALESCE(SUM(i.price), 0) AS total_spent,
                   ROUND(AVG(r.review_score), 2) AS avg_review_score
            FROM dim_customer c
            JOIN fact_orders o ON c.customer_id = o.customer_id
            JOIN fact_order_items i ON o.order_id = i.order_id
            LEFT JOIN fact_order_reviews r ON o.order_id = r.order_id
            WHERE c.customer_unique_id = :uid
            GROUP BY c.customer_id
            """
            ),
            {"uid": customer_unique_id},
        )
        .mappings()
        .first()
    )

    if not row:
        raise HTTPException(status_code=404, detail="Customer not found")

    return CustomerDetail(**row)
