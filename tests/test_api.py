"""Integration tests for the REST API."""


class TestHealth:
    def test_health_returns_ok(self, api_client):
        response = api_client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


class TestOrders:
    def test_list_orders_returns_paginated(self, api_client):
        response = api_client.get("/orders?page_size=5")
        assert response.status_code == 200
        body = response.json()
        assert "items" in body
        assert "total" in body
        assert "page" in body
        assert body["page"] == 1
        assert body["page_size"] == 5
        assert body["total"] > 0

    def test_list_orders_filter_by_status(self, api_client):
        response = api_client.get("/orders?status=delivered&page_size=10")
        assert response.status_code == 200
        items = response.json()["items"]
        for item in items:
            assert item["order_status"] == "delivered"

    def test_get_order_by_id(self, api_client):
        # First, grab a real order_id from the list
        list_resp = api_client.get("/orders?page_size=1")
        order_id = list_resp.json()["items"][0]["order_id"]

        response = api_client.get(f"/orders/{order_id}")
        assert response.status_code == 200
        body = response.json()
        assert body["order_id"] == order_id
        assert "items" in body  # line items

    def test_get_order_not_found(self, api_client):
        response = api_client.get("/orders/nonexistent")
        assert response.status_code == 404


class TestAnalytics:
    def test_monthly_revenue(self, api_client):
        response = api_client.get("/analytics/revenue/monthly")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        first = data[0]
        assert "year" in first
        assert "month" in first
        assert "gross_revenue" in first

    def test_monthly_avg_order_value_is_per_order(self, api_client):
        # Oct 2017 sample orders (items + freight): ord1 = 170 + 55, ord2 = 225,
        # ord3 = 165 → per-order mean 205.0 (the old per-line-item mean was 153.75).
        data = api_client.get("/analytics/revenue/monthly").json()
        oct_2017 = next(m for m in data if (m["year"], m["month"]) == (2017, 10))
        assert oct_2017["total_orders"] == 3
        assert oct_2017["gross_revenue"] == 545.0
        assert oct_2017["avg_order_value"] == 205.0

    def test_top_categories(self, api_client):
        response = api_client.get("/analytics/categories/top?limit=5")
        assert response.status_code == 200
        data = response.json()
        assert len(data) <= 5
        assert "category" in data[0]

    def test_customer_segments(self, api_client):
        response = api_client.get("/analytics/customers/segments")
        assert response.status_code == 200
        data = response.json()
        segments = {s["segment"] for s in data}
        assert "one-time" in segments

    def test_delivery_by_state(self, api_client):
        response = api_client.get("/analytics/delivery/by-state")
        assert response.status_code == 200
        data = response.json()
        assert len(data) > 0
        assert "customer_state" in data[0]
        assert "on_time_pct" in data[0]

    def test_review_distribution(self, api_client):
        response = api_client.get("/analytics/reviews/distribution")
        assert response.status_code == 200
        data = response.json()
        scores = {s["review_score"] for s in data}
        assert 5 in scores  # there should be 5-star reviews


class TestProducts:
    def test_list_products(self, api_client):
        response = api_client.get("/products?page_size=5")
        assert response.status_code == 200
        items = response.json()["items"]
        assert len(items) <= 5

    def test_filter_by_category(self, api_client):
        response = api_client.get("/products?category=health_beauty&page_size=5")
        assert response.status_code == 200


class TestSellers:
    def test_list_sellers(self, api_client):
        response = api_client.get("/sellers?page_size=5")
        assert response.status_code == 200
        items = response.json()["items"]
        assert len(items) <= 5
        if items:
            assert "seller_id" in items[0]


class TestCustomers:
    def test_get_customer_not_found(self, api_client):
        response = api_client.get("/customers/nonexistent")
        assert response.status_code == 404
