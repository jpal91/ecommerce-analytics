# E-Commerce Analytics Platform

[![CI](https://github.com/jpal91/ecommerce-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/jpal91/ecommerce-analytics/actions/workflows/ci.yml)

A full-stack data engineering project that ingests, transforms, and analyzes the [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (~100k orders) through a complete pipeline: **ETL → star schema warehouse → REST API → interactive dashboard**.

![Dashboard overview: KPIs and monthly revenue trend](docs/screenshots/overview.png)

<table>
  <tr>
    <td><img src="docs/screenshots/revenue.png" alt="Revenue and categories page"></td>
    <td><img src="docs/screenshots/sellers.png" alt="Seller performance page"></td>
  </tr>
</table>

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
| **Testing** | pytest (75 tests), httpx, Streamlit AppTest |
| **CI** | GitHub Actions (ruff lint + format check, pytest + coverage) |
| **Package mgmt** | uv (`uv.lock` committed) |

## Design Decisions

**Why a star schema.** The questions this project answers ("revenue by month",
"on-time rate by state", "seller revenue vs. review score") are all "aggregate a measure,
sliced by some attributes". A star schema maps directly onto that: measures live in
narrow fact tables and descriptive attributes in dimensions, so every analytical query is
a fact table joined to a few dimensions, with no multi-hop joins through normalized
source tables.

**Grain of each fact table.** Each fact table has one explicit grain, enforced by its
primary key:

| Fact table | Grain (one row per…) | Primary key |
|---|---|---|
| `fact_orders` | order | `order_id` |
| `fact_order_items` | line item within an order | `(order_id, order_item_id)` |
| `fact_order_payments` | payment within an order | `(order_id, payment_sequential)` |
| `fact_order_reviews` | review | `review_id` |

Order-level metrics are computed at order grain. For example, `avg_order_value` sums an
order's line items (price + freight) per `order_id` before averaging across orders.
Averaging line items directly would understate it, because multi-item orders get split up.
The basket-size and AOV-by-state queries report merchandise value only (price, without
freight).

**Data quality.** Source issues are fixed explicitly in `transform.py`: duplicate
`review_id`s are de-duplicated (keep first), the `lenght` column-name typos are renamed,
categories missing from the translation table are added so every product's FK resolves,
and timestamps become `date_id` keys into `dim_date`. Before anything is written,
`load.py` validates every table's primary key and **raises** on any duplicate or null key
(SQLite alone would accept a NULL in a `TEXT PRIMARY KEY`). Foreign keys are enforced
during the load via `PRAGMA foreign_keys = ON`.

**Idempotent loads.** Each run builds a fresh database in a temp file and atomically
swaps it into place (`os.replace`). Re-running the pipeline is safe, and a failed run
leaves the previous database untouched.

**Why SQLite.** At ~100k orders and ~1.55M total rows, the whole warehouse is a single
file that builds in about 15 seconds. It needs no server and is trivial for a reviewer to
reproduce. All SQL is standard (CTEs, window functions, `FILTER`), and access goes through
SQLAlchemy, so moving to Postgres or DuckDB would mostly mean changing the connection URL.

## Project Structure

```
├── .github/workflows/ci.yml     # Lint + format check + tests on every push/PR
├── data/raw/                    # 9 Olist CSVs (gitignored; download separately)
├── docs/screenshots/            # Dashboard screenshots for this README
├── sql/
│   ├── schema/create_tables.sql # Star schema DDL + indexes
│   └── queries/analytics.sql    # 10 business queries
├── src/
│   ├── config.py                # Paths, DB location (ECOMMERCE_DB_PATH)
│   ├── etl/
│   │   ├── extract.py           # CSV ingestion + profiling
│   │   ├── transform.py         # Raw → star schema transforms
│   │   ├── load.py              # PK validation + atomic SQLite rebuild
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
    ├── conftest.py              # Fixtures; builds a throwaway test warehouse
    ├── test_extract.py          # Snake case + profiling
    ├── test_transform.py        # All builder functions
    ├── test_load.py             # Idempotent reruns + PK validation
    ├── test_api.py              # All API endpoints
    ├── test_sql_queries.py      # Every query in analytics.sql runs
    └── test_dashboard.py        # Every dashboard page renders
```

## Setup

**Prerequisites:** Python 3.13+

```bash
git clone https://github.com/jpal91/ecommerce-analytics.git
cd ecommerce-analytics

# Install the exact locked dependency versions (recommended)
uv sync --frozen

# OR without uv: create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows
pip install -e .            # add `--group dev` (pip >= 25.1) for pytest/ruff
```

Download the dataset from [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
and unzip it into `data/raw/`:

```bash
curl -L -o brazilian-ecommerce.zip \
    https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce
unzip -d data/raw brazilian-ecommerce.zip
```

Build the warehouse (writes `ecommerce.db` in the project root; set `ECOMMERCE_DB_PATH`
in the environment or a `.env` file to put it elsewhere). It's safe to re-run:

```bash
uv run python -m src.etl.pipeline
```

## Usage

> **Note:** Commands are shown with `uv run` prefix. If you're using pip + venv,
> activate your venv first (`source .venv/bin/activate`) and omit the `uv run` prefix.

### REST API

```bash
uv run uvicorn src.api.main:app --reload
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

**Sample response:** `GET /analytics/categories/top?limit=3` on the full dataset:

```json
[
  { "category": "health_beauty",  "revenue": 1258681.34, "order_count": 8836, "revenue_pct": 9.38 },
  { "category": "watches_gifts",  "revenue": 1205005.68, "order_count": 5624, "revenue_pct": 8.98 },
  { "category": "bed_bath_table", "revenue": 1036988.68, "order_count": 9417, "revenue_pct": 7.73 }
]
```

### Dashboard

```bash
uv run streamlit run src/dashboard/app.py
```

6 interactive pages: **Overview** (KPIs), **Revenue & Categories**, **Customers**, **Sellers**, **Delivery**, **Reviews**.

### SQL Queries

Run any of the 10 analytical queries directly:

```bash
sqlite3 ecommerce.db < sql/queries/analytics.sql
```

**Sample output:** query 3, customer segmentation by purchase frequency (keyed on
`customer_unique_id`):

| segment | customer_count | pct_of_total | avg_orders | total_orders_from_segment |
|---|---:|---:|---:|---:|
| one-time | 93,099 | 96.9 | 1.0 | 93,099 |
| repeat (2x) | 2,745 | 2.9 | 2.0 | 5,490 |
| loyal (3-5x) | 241 | 0.3 | 3.2 | 769 |
| power (6+) | 11 | 0.0 | 7.5 | 83 |

### Tests

The tests don't need the Kaggle dataset. `tests/conftest.py` runs small fixture tables
through the real `transform` and `load` steps into a temporary SQLite database, and the
API, SQL-file and dashboard tests run against that database.

```bash
uv run pytest -v
uv run ruff check && uv run ruff format --check
```

75 tests: 15 extract, 20 transform, 7 load, 15 API, 12 SQL query, 6 dashboard.

## Key Features

- **End-to-end pipeline**: extracts 9 CSVs, transforms them with 10 table builders, and loads with enforced referential integrity
- **Star schema**: explicit fact-table grains, a calendar `dim_date`, derived delivery metrics, and 10 indexes
- **Data quality handling**: de-duplication, null handling, typo fixes, missing FK coverage, and a load that fails on bad primary keys
- **Safe reruns**: the warehouse is rebuilt in a temp file and atomically swapped in
- **API with pagination**: all list endpoints support `?page=&page_size=`, with filtering by status/category/state
- **Cached dashboard**: `@st.cache_resource` and `@st.cache_data` keep charts responsive

## License

The code in this repository is released under the [MIT License](LICENSE).

The [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
is **not** included or covered by that license. It is licensed separately under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) and must be
downloaded from Kaggle (see [Setup](#setup)). It contains approximately 100,000 orders
from 2016 to 2018 across multiple marketplaces in Brazil.
