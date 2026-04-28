"""Dashboard views — each function renders a page section."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.db import query, query_scalar

# ── Colour palette ────────────────────────────────────────────────────────────

BLUE = "#4A90D9"
GREEN = "#27AE60"
RED = "#E74C3C"
ORANGE = "#F39C12"
PURPLE = "#8E44AD"
PALETTE = [BLUE, GREEN, ORANGE, PURPLE, RED, "#2ECC71", "#3498DB", "#E67E22"]


# ── Helpers ───────────────────────────────────────────────────────────────────


def _kpi_card(label: str, value: str, delta: str | None = None) -> None:
    """Render a KPI metric card."""
    st.metric(label=label, value=value, delta=delta)


def _style_dataframe(df: pd.DataFrame, precision: int = 1) -> None:
    """Display a styled dataframe."""
    st.dataframe(
        df.style.format(precision=precision).background_gradient(
            cmap="Blues", subset=df.select_dtypes("number").columns
        ),
        width="stretch",
        hide_index=True,
    )


# ── Overview ──────────────────────────────────────────────────────────────────


def render_overview() -> None:
    st.title("E-Commerce Analytics")
    st.caption("Olist Brazilian E-Commerce Dataset · 2016–2018")

    total_revenue = query_scalar("SELECT ROUND(SUM(price), 2) FROM fact_order_items")
    total_orders = query_scalar("SELECT COUNT(*) FROM fact_orders")
    delivered = query_scalar("SELECT COUNT(*) FROM fact_orders WHERE is_delivered = 1")
    avg_delivery = query_scalar(
        "SELECT ROUND(AVG(delivery_days_actual), 1) FROM fact_orders WHERE is_delivered = 1"
    )
    on_time = query_scalar(
        """
        SELECT ROUND(100.0 * SUM(is_delivered_on_time) / COUNT(*), 1)
        FROM fact_orders WHERE is_delivered = 1
        """
    )

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        _kpi_card("Total Revenue", f"R$ {total_revenue:,.0f}")
    with col2:
        _kpi_card("Total Orders", f"{total_orders:,}")
    with col3:
        _kpi_card("Delivered", f"{delivered:,}")
    with col4:
        _kpi_card("Avg Delivery", f"{avg_delivery} days")
    with col5:
        _kpi_card("On-Time Rate", f"{on_time}%")

    st.divider()
    st.subheader("Monthly Revenue Trend")

    monthly = query(
        """
        SELECT d.year, d.month, d.month_name,
               COUNT(DISTINCT o.order_id) AS total_orders,
               ROUND(SUM(i.price), 2) AS gross_revenue
        FROM fact_orders o
        JOIN dim_date d ON o.order_purchase_date_id = d.date_id
        JOIN fact_order_items i ON o.order_id = i.order_id
        GROUP BY d.year, d.month
        ORDER BY d.year, d.month
        """
    )
    df_monthly = pd.DataFrame(monthly)
    df_monthly["period"] = (
        df_monthly["year"].astype(str)
        + "-"
        + df_monthly["month"].astype(str).str.zfill(2)
    )

    fig = px.line(
        df_monthly,
        x="period",
        y="gross_revenue",
        markers=True,
        labels={"period": "Month", "gross_revenue": "Revenue (R$)"},
    )
    fig.update_traces(line_color=BLUE, marker_color=BLUE)
    fig.update_layout(height=350, margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, use_container_width=True)


# ── Revenue & Categories ──────────────────────────────────────────────────────


def render_revenue() -> None:
    st.title("Revenue & Categories")

    categories = query(
        """
        SELECT cat.product_category_name_english AS category,
               ROUND(SUM(i.price), 2) AS revenue,
               COUNT(DISTINCT o.order_id) AS orders,
               COUNT(i.product_id) AS units_sold
        FROM fact_order_items i
        JOIN dim_product p ON i.product_id = p.product_id
        JOIN dim_category cat ON p.product_category_name = cat.product_category_name
        JOIN fact_orders o ON i.order_id = o.order_id
        GROUP BY cat.product_category_name_english
        ORDER BY revenue DESC
        LIMIT 15
        """
    )
    df = pd.DataFrame(categories)

    col1, col2 = st.columns([3, 2])
    with col1:
        st.subheader("Top 15 Categories by Revenue")
        fig = px.bar(
            df,
            x="revenue",
            y="category",
            orientation="h",
            color="revenue",
            color_continuous_scale="Blues",
            labels={"revenue": "Revenue (R$)", "category": ""},
        )
        fig.update_layout(
            height=500,
            margin=dict(l=0, r=0, t=0, b=0),
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Payment Methods")
        payments = query(
            """
            SELECT payment_type, COUNT(*) AS count,
                   ROUND(SUM(payment_value), 2) AS total_value
            FROM fact_order_payments
            GROUP BY payment_type
            ORDER BY count DESC
            """
        )
        df_pay = pd.DataFrame(payments)
        fig = px.pie(
            df_pay,
            values="count",
            names="payment_type",
            color_discrete_sequence=PALETTE,
        )
        fig.update_layout(height=350, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("Basket Size Breakdown")
    baskets = query(
        """
        WITH oc AS (
            SELECT order_id, COUNT(*) AS items,
                   SUM(price) AS order_value
            FROM fact_order_items GROUP BY order_id
        )
        SELECT
            CASE
                WHEN items = 1 THEN '1 item'
                WHEN items = 2 THEN '2 items'
                WHEN items BETWEEN 3 AND 5 THEN '3-5 items'
                ELSE '6+ items'
            END AS basket,
            COUNT(*) AS orders,
            ROUND(AVG(order_value), 2) AS avg_order_value
        FROM oc GROUP BY basket ORDER BY MIN(items)
        """
    )
    df_basket = pd.DataFrame(baskets)
    fig = px.bar(
        df_basket,
        x="basket",
        y="orders",
        text="orders",
        color="avg_order_value",
        color_continuous_scale="Blues",
        labels={"basket": "Basket Size", "orders": "Order Count"},
    )
    fig.update_traces(texttemplate="%{text:,}", textposition="outside")
    fig.update_layout(height=350, margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, use_container_width=True)


# ── Customers ─────────────────────────────────────────────────────────────────


def render_customers() -> None:
    st.title("Customers")

    segments = query(
        """
        WITH customer_orders AS (
            SELECT c.customer_unique_id,
                   COUNT(DISTINCT o.order_id) AS order_count
            FROM fact_orders o
            JOIN dim_customer c ON o.customer_id = c.customer_id
            GROUP BY c.customer_unique_id
        ),
        segments AS (
            SELECT
                CASE
                    WHEN order_count = 1 THEN 'one-time'
                    WHEN order_count = 2 THEN 'repeat (2x)'
                    WHEN order_count BETWEEN 3 AND 5 THEN 'loyal (3-5x)'
                    ELSE 'power (6+)'
                END AS segment
            FROM customer_orders
        )
        SELECT segment, COUNT(*) AS customers,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM segments
        GROUP BY segment
        ORDER BY MIN(
            CASE segment
                WHEN 'one-time' THEN 1 WHEN 'repeat (2x)' THEN 2
                WHEN 'loyal (3-5x)' THEN 3 ELSE 4
            END
        )
        """
    )
    df_seg = pd.DataFrame(segments)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Customer Segments")
        fig = px.pie(
            df_seg,
            values="customers",
            names="segment",
            color_discrete_sequence=PALETTE,
        )
        fig.update_layout(height=400, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Top States by Customers")
        states = query(
            """
            SELECT c.customer_state, COUNT(DISTINCT c.customer_unique_id) AS customers,
                   COUNT(DISTINCT o.order_id) AS orders,
                   ROUND(SUM(i.price), 2) AS revenue
            FROM dim_customer c
            JOIN fact_orders o ON c.customer_id = o.customer_id
            JOIN fact_order_items i ON o.order_id = i.order_id
            GROUP BY c.customer_state
            ORDER BY customers DESC
            LIMIT 10
            """
        )
        df_state = pd.DataFrame(states)
        fig = px.bar(
            df_state,
            x="customer_state",
            y="customers",
            color="revenue",
            color_continuous_scale="Blues",
            labels={"customer_state": "State", "customers": "Unique Customers"},
        )
        fig.update_layout(height=400, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)


# ── Sellers ───────────────────────────────────────────────────────────────────


def render_sellers() -> None:
    st.title("Seller Performance")

    sellers = query(
        """
        SELECT s.seller_id, s.seller_city, s.seller_state,
               COUNT(DISTINCT i.order_id) AS orders,
               ROUND(SUM(i.price), 2) AS revenue,
               ROUND(AVG(r.review_score), 2) AS avg_score
        FROM dim_seller s
        JOIN fact_order_items i ON s.seller_id = i.seller_id
        LEFT JOIN fact_order_reviews r ON i.order_id = r.order_id
        GROUP BY s.seller_id
        HAVING orders >= 10
        ORDER BY revenue DESC
        LIMIT 50
        """
    )
    df_seller = pd.DataFrame(sellers)

    st.subheader("Revenue vs Review Score")
    fig = px.scatter(
        df_seller,
        x="revenue",
        y="avg_score",
        size="orders",
        hover_data=["seller_id", "seller_city", "seller_state"],
        color="avg_score",
        color_continuous_scale="Blues",
        labels={
            "revenue": "Total Revenue (R$)",
            "avg_score": "Avg Review Score",
            "orders": "Orders Fulfilled",
        },
    )
    fig.update_layout(height=450, margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("Top 20 Sellers")
    _style_dataframe(
        df_seller.head(20).rename(
            columns={
                "seller_id": "Seller ID",
                "seller_state": "State",
                "orders": "Orders",
                "revenue": "Revenue (R$)",
                "avg_score": "Avg Score",
            }
        )[["Seller ID", "State", "Orders", "Revenue (R$)", "Avg Score"]]
    )


# ── Delivery ──────────────────────────────────────────────────────────────────


def render_delivery() -> None:
    st.title("Delivery Performance")

    by_state = query(
        """
        SELECT c.customer_state,
               COUNT(*) AS orders,
               ROUND(AVG(o.delivery_days_actual), 1) AS avg_days,
               ROUND(100.0 * SUM(o.is_delivered_on_time) / COUNT(*), 1) AS on_time_pct
        FROM fact_orders o
        JOIN dim_customer c ON o.customer_id = c.customer_id
        WHERE o.is_delivered = 1
        GROUP BY c.customer_state
        HAVING COUNT(*) >= 100
        ORDER BY avg_days
        """
    )
    df_del = pd.DataFrame(by_state)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Avg Delivery Days by State")
        fig = px.bar(
            df_del,
            x="customer_state",
            y="avg_days",
            color="avg_days",
            color_continuous_scale="Reds_r",
            labels={"customer_state": "State", "avg_days": "Avg Days"},
        )
        fig.update_layout(height=400, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("On-Time Delivery % by State")
        fig = px.bar(
            df_del,
            x="customer_state",
            y="on_time_pct",
            color="on_time_pct",
            color_continuous_scale="Greens",
            labels={"customer_state": "State", "on_time_pct": "On-Time %"},
        )
        fig.update_layout(height=400, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("Delivery Time Distribution")
    hist = query(
        """
        SELECT delivery_days_actual
        FROM fact_orders
        WHERE is_delivered = 1 AND delivery_days_actual IS NOT NULL
        """
    )
    df_hist = pd.DataFrame(hist)
    fig = px.histogram(
        df_hist,
        x="delivery_days_actual",
        nbins=50,
        color_discrete_sequence=[BLUE],
        labels={"delivery_days_actual": "Delivery Days"},
    )
    fig.update_layout(height=350, margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, use_container_width=True)


# ── Reviews ───────────────────────────────────────────────────────────────────


def render_reviews() -> None:
    st.title("Reviews")

    scores = query(
        """
        SELECT review_score, COUNT(*) AS count,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM fact_order_reviews
        GROUP BY review_score
        ORDER BY review_score DESC
        """
    )
    df_scores = pd.DataFrame(scores)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Review Score Distribution")
        fig = px.bar(
            df_scores,
            x="review_score",
            y="count",
            color="review_score",
            color_continuous_scale="Blues",
            labels={"review_score": "Score", "count": "Reviews"},
        )
        fig.update_layout(height=400, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Monthly Avg Review Score")
        monthly_scores = query(
            """
            SELECT d.year, d.month,
                   ROUND(AVG(r.review_score), 2) AS avg_score,
                   COUNT(*) AS review_count
            FROM fact_order_reviews r
            JOIN fact_orders o ON r.order_id = o.order_id
            JOIN dim_date d ON o.order_purchase_date_id = d.date_id
            GROUP BY d.year, d.month
            ORDER BY d.year, d.month
            """
        )
        df_ms = pd.DataFrame(monthly_scores)
        df_ms["period"] = (
            df_ms["year"].astype(str) + "-" + df_ms["month"].astype(str).str.zfill(2)
        )
        fig = go.Figure()
        fig.add_trace(
            go.Bar(
                x=df_ms["period"],
                y=df_ms["review_count"],
                name="Review Count",
                marker_color=BLUE,
                opacity=0.4,
                yaxis="y2",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=df_ms["period"],
                y=df_ms["avg_score"],
                name="Avg Score",
                mode="lines+markers",
                line=dict(color=ORANGE, width=2),
            )
        )
        fig.update_layout(
            height=400,
            margin=dict(l=0, r=0, t=0, b=0),
            yaxis=dict(title="Avg Score", range=[3.5, 4.5]),
            yaxis2=dict(title="Review Count", overlaying="y", side="right"),
            legend=dict(x=0.01, y=0.99),
        )
        st.plotly_chart(fig, use_container_width=True)
