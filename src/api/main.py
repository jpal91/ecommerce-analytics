"""FastAPI application for the E-Commerce Analytics Platform."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import analytics, customers, orders, products, sellers

app = FastAPI(
    title="E-Commerce Analytics API",
    description="REST API for querying the Olist Brazilian E-Commerce data warehouse.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(orders.router)
app.include_router(customers.router)
app.include_router(products.router)
app.include_router(sellers.router)
app.include_router(analytics.router)


@app.get("/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}
