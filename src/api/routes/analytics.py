"""Analytics endpoints — pre-built aggregations and insights."""

from collections.abc import Sequence

from fastapi import APIRouter, Depends, Query
from sqlalchemy import RowMapping, text
from sqlalchemy.orm import Session

from src.api.database import get_db
from src.api.schemas import (
    CategoryRevenue,
    CustomerSegment,
    DeliveryByState,
    MonthlyRevenue,
    ReviewDistribution,
    SellerSummary,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/revenue/monthly", response_model=list[MonthlyRevenue])
def monthly_revenue(db: Session = Depends(get_db)) -> Sequence[RowMapping]:
    """Monthly revenue, order volume, and MoM change."""
    return (
        db.execute(
            text(
                """
                WITH order_totals AS (
                    -- One row per order: item revenue and total incl. freight.
                    SELECT o.order_id, o.order_purchase_date_id,
                           SUM(i.price) AS items_value,
                           SUM(i.price + i.freight_value) AS order_value
                    FROM fact_orders o
                    JOIN fact_order_items i ON o.order_id = i.order_id
                    GROUP BY o.order_id
                ),
                monthly AS (
                    SELECT d.year, d.month, d.month_name,
                           COUNT(*) AS total_orders,
                           ROUND(SUM(ot.items_value), 2) AS gross_revenue,
                           ROUND(AVG(ot.order_value), 2) AS avg_order_value
                    FROM order_totals ot
                    JOIN dim_date d ON ot.order_purchase_date_id = d.date_id
                    GROUP BY d.year, d.month, d.month_name
                )
                SELECT year, month, month_name,
                       total_orders, gross_revenue, avg_order_value,
                       ROUND(gross_revenue - LAG(gross_revenue) OVER (
                           ORDER BY year, month), 2
                       ) AS revenue_change_mom
                FROM monthly
                ORDER BY year, month
                """
            )
        )
        .mappings()
        .all()
    )


@router.get("/categories/top", response_model=list[CategoryRevenue])
def top_categories(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> Sequence[RowMapping]:
    """Top product categories by revenue with percentage of total."""
    return (
        db.execute(
            text(
                """
                WITH category_revenue AS (
                    SELECT cat.product_category_name_english AS category,
                           ROUND(SUM(i.price), 2) AS revenue,
                           COUNT(DISTINCT o.order_id) AS order_count
                    FROM fact_order_items i
                    JOIN dim_product p ON i.product_id = p.product_id
                    JOIN dim_category cat
                        ON p.product_category_name = cat.product_category_name
                    JOIN fact_orders o ON i.order_id = o.order_id
                    GROUP BY cat.product_category_name_english
                ),
                total AS (
                    SELECT SUM(revenue) AS overall FROM category_revenue
                )
                SELECT cr.category, cr.revenue, cr.order_count,
                       ROUND(100.0 * cr.revenue / t.overall, 2) AS revenue_pct
                FROM category_revenue cr
                CROSS JOIN total t
                ORDER BY cr.revenue DESC
                LIMIT :limit
                """
            ),
            {"limit": limit},
        )
        .mappings()
        .all()
    )


@router.get("/customers/segments", response_model=list[CustomerSegment])
def customer_segments(db: Session = Depends(get_db)) -> Sequence[RowMapping]:
    """Customer segmentation by purchase frequency."""
    return (
        db.execute(
            text(
                """
                WITH customer_orders AS (
                    SELECT c.customer_unique_id,
                           COUNT(DISTINCT o.order_id) AS order_count
                    FROM fact_orders o
                    JOIN dim_customer c ON o.customer_id = c.customer_id
                    GROUP BY c.customer_unique_id
                ),
                segments AS (
                    SELECT customer_unique_id, order_count,
                        CASE
                            WHEN order_count = 1 THEN 'one-time'
                            WHEN order_count = 2 THEN 'repeat (2x)'
                            WHEN order_count BETWEEN 3 AND 5 THEN 'loyal (3-5x)'
                            ELSE 'power (6+)'
                        END AS segment
                    FROM customer_orders
                )
                SELECT segment,
                       COUNT(*) AS customer_count,
                       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)
                           AS pct_of_total
                FROM segments
                GROUP BY segment
                ORDER BY MIN(order_count)
                """
            )
        )
        .mappings()
        .all()
    )


@router.get("/sellers/top", response_model=list[SellerSummary])
def top_sellers(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Sequence[RowMapping]:
    """Top sellers by revenue with review scores."""
    return (
        db.execute(
            text(
                """
                SELECT s.seller_id, s.seller_city, s.seller_state,
                       COUNT(DISTINCT i.order_id) AS orders_fulfilled,
                       ROUND(COALESCE(SUM(i.price), 0), 2) AS total_revenue,
                       ROUND(AVG(r.review_score), 2) AS avg_review_score
                FROM dim_seller s
                JOIN fact_order_items i ON s.seller_id = i.seller_id
                LEFT JOIN fact_order_reviews r ON i.order_id = r.order_id
                GROUP BY s.seller_id
                ORDER BY total_revenue DESC
                LIMIT :limit
                """
            ),
            {"limit": limit},
        )
        .mappings()
        .all()
    )


@router.get("/delivery/by-state", response_model=list[DeliveryByState])
def delivery_by_state(db: Session = Depends(get_db)) -> Sequence[RowMapping]:
    """Delivery performance metrics by customer state."""
    return (
        db.execute(
            text(
                """
                SELECT c.customer_state,
                       COUNT(*) AS delivered_orders,
                       ROUND(AVG(o.delivery_days_actual), 1) AS avg_delivery_days,
                       ROUND(100.0 * SUM(o.is_delivered_on_time) / COUNT(*), 1)
                           AS on_time_pct
                FROM fact_orders o
                JOIN dim_customer c ON o.customer_id = c.customer_id
                WHERE o.is_delivered = 1
                GROUP BY c.customer_state
                HAVING COUNT(*) >= 100
                ORDER BY avg_delivery_days
                """
            )
        )
        .mappings()
        .all()
    )


@router.get("/reviews/distribution", response_model=list[ReviewDistribution])
def review_distribution(db: Session = Depends(get_db)) -> Sequence[RowMapping]:
    """Distribution of review scores."""
    return (
        db.execute(
            text(
                """
                SELECT review_score,
                       COUNT(*) AS review_count,
                       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)
                           AS pct_of_total
                FROM fact_order_reviews
                GROUP BY review_score
                ORDER BY review_score DESC
                """
            )
        )
        .mappings()
        .all()
    )
