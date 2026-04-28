"""Streamlit dashboard entry point."""

import sys
from pathlib import Path

# Streamlit changes CWD to the script's directory, so the project root
# is two levels up from this file. Add it to sys.path so `src.*` imports work.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from src.dashboard.views import (
    render_customers,
    render_delivery,
    render_overview,
    render_revenue,
    render_reviews,
    render_sellers,
)

st.set_page_config(
    page_title="E-Commerce Analytics",
    page_icon="📊",
    layout="wide",
)

# Sidebar navigation
with st.sidebar:
    st.title("📊 Navigation")
    page = st.radio(
        "Go to",
        [
            "Overview",
            "Revenue & Categories",
            "Customers",
            "Sellers",
            "Delivery",
            "Reviews",
        ],
        label_visibility="collapsed",
    )

# Route to the selected view
match page:
    case "Overview":
        render_overview()
    case "Revenue & Categories":
        render_revenue()
    case "Customers":
        render_customers()
    case "Sellers":
        render_sellers()
    case "Delivery":
        render_delivery()
    case "Reviews":
        render_reviews()
