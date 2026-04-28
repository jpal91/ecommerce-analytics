# E-Commerce Analytics Platform

A full-stack data engineering project that ingests, transforms, and analyzes the [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (~100k orders) through a complete pipeline: **ETL → star schema warehouse → REST API → interactive dashboard**.

## Architecture

```
┌──────────────┐     ┌──────────────────┐     ┌───────────────────┐
│  9 raw CSVs  │ ──▶ │   ETL Pipeline   │ ──▶ │  SQLite Warehouse  │
│  (Olist)     │     │  extract·transf·  │     │  (star schema)     │
└──────────────┘     │  orm·load         │     └───────┬───────────┘
                     └──────────────────┘             │
                                                      ├──────▶  REST API
                                                      │        (FastAPI)
                                                      │
                                                      ├──────▶  Dashboard
                                                      │        (Streamlit)
                                                      │
                                                      └──────▶  SQL Queries
                                                               (analytics.sql)
```

### Star Schema

```
dim_date · dim_customer · dim_product · dim_category · dim_seller · dim_geolocation
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
              fact_orders    fact_order_items   fact_order_payments
                    │
                    ▼
            fact_order_reviews
```

## Tech Stack

| Layer | Tools |
|---|---|
| **Pipeline** | Python 3.13, pandas, SQLAlchemy |
| **Database** | SQLite (star schema: 6 dims + 4 facts) |
| **API** | FastAPI (12 endpoints + auto-generated Swagger docs) |
| **Dashboard** | Streamlit + Plotly (6 interactive pages) |
| **Testing** | pytest (49 tests), httpx |
| **CI/CD** | GitHub Actions (lint + format + test + coverage) |
| **Package mgmt** | uv |

## Project Structure

```
├── .github/workflows/ci.yml     # CI: ruff → pipeline → pytest
├── data/
│   ├── raw/                     # 9 Olist CSVs (gitignored)
│   └── processed/               # Transformed output
├── sql/
│   ├── schema/create_tables.sql # Star schema DDL + indexes
│   └── queries/analytics.sql    # 10 business queries
├── src/
│   ├── config.py                # Paths, DB URL
│   ├── etl/
│   │   ├── extract.py           # CSV ingestion + profiling
│   │   ├── transform.py         # Raw → star schema transforms
│   │   ├── load.py              # SQLite load with FK validation
│   │   └── pipeline.py          # End-to-end orchestrator
│   ├── api/
│   │   ├── main.py              # FastAPI app + lifespan
│   │   ├── database.py          # Engine + session dependency
│   │   ├── schemas.py           # Pydantic response models
│   │   └── routes/              # orders, customers, products,
│   │       ...                  #   sellers, analytics
│   └── dashboard/
│       ├── app.py               # Streamlit entry point
│       ├── db.py                # Cached queries
│       └── views.py             # 6 page renderers
└── tests/
    ├── conftest.py              # Shared fixtures + TestClient
    ├── test_extract.py          # Snake case + profiling
    ├── test_transform.py        # All builder functions
    └── test_api.py              # All API endpoints
```

## Setup

**Prerequisites:** Python 3.13+

### Option A: uv (recommended)

```bash
git clone https://github.com/jpal91/ecommerce-analytics
cd data-project

# Install dependencies
uv sync

# Download the dataset from Kaggle and unzip into data/raw/
# https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

# Run the ETL pipeline
uv run python -m src.etl.pipeline
```

### Option B: pip + venv

```bash
git clone https://github.com/jpal91/ecommerce-analytics
cd data-project

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows

# Install dependencies
pip install -e .

# Download the dataset from Kaggle and unzip into data/raw/
# https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

# Run the ETL pipeline
python -m src.etl.pipeline
```

## Usage

> **Note:** Commands are shown with `uv run` prefix. If you're using pip + venv,
> activate your venv first (`source .venv/bin/activate`) and omit the `uv run` prefix.

### REST API

```bash
# uv
uv run uvicorn src.api.main:app --reload

# pip (with venv activated)
python -m uvicorn src.api.main:app --reload
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) for the auto-generated Swagger UI.

**Example endpoints:**

```bash
# Paginated orders
curl "http://localhost:8000/orders?status=delivered&page_size=5"

# Monthly revenue trend
curl "http://localhost:8000/analytics/revenue/monthly"

# Customer segments
curl "http://localhost:8000/analytics/customers/segments"

# Top categories
curl "http://localhost:8000/analytics/categories/top?limit=5"
```

### Dashboard

```bash
# uv
uv run streamlit run src/dashboard/app.py

# pip (with venv activated)
streamlit run src/dashboard/app.py
```

6 interactive pages: **Overview** (KPIs), **Revenue & Categories**, **Customers**, **Sellers**, **Delivery**, **Reviews**.

### SQL Queries

Run any of the 10 analytical queries directly:

```bash
sqlite3 ecommerce.db < sql/queries/analytics.sql
```

### Tests

```bash
# uv
uv run pytest tests/ -v

# pip (with venv activated)
pytest tests/ -v
```

49 tests: 15 extract + 20 transform + 14 API.

## Key Features

- **End-to-end pipeline** — extract from 9 CSVs, transform through 16 builder functions, load with referential integrity
- **Star schema** — properly modeled with surrogate date keys, derived metrics, and 10 indexes
- **Data quality handling** — deduplication, null handling, typo fixes, missing FK coverage
- **API with pagination** — all list endpoints support `?page=&page_size=`, filtering by status/category/state
- **Cached dashboard** — `@st.cache_resource` and `@st.cache_data` for responsive charts
- **CI-ready** — lint, format check, ETL run, and 49 tests on every push

## Data

This project uses the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), released under CC BY-NC-SA 4.0. The dataset contains approximately 100,000 orders from 2016 to 2018 across multiple marketplaces in Brazil.
