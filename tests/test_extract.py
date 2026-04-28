"""Unit tests for the extract module."""

import pandas as pd

from src.etl.extract import _to_snake_case, profile_dataframe


class TestToSnakeCase:
    def test_camel_case(self):
        assert _to_snake_case("orderId") == "order_id"
        assert _to_snake_case("customerUniqueId") == "customer_unique_id"

    def test_pascal_case(self):
        assert _to_snake_case("OrderId") == "order_id"
        assert _to_snake_case("CustomerUniqueId") == "customer_unique_id"

    def test_spaces(self):
        assert _to_snake_case("Customer Name") == "customer_name"
        assert _to_snake_case("Order  Status") == "order_status"

    def test_hyphens(self):
        assert _to_snake_case("zip-code") == "zip_code"

    def test_already_snake_case(self):
        assert _to_snake_case("order_id") == "order_id"
        assert _to_snake_case("customer_unique_id") == "customer_unique_id"

    def test_mixed_delimiters(self):
        assert _to_snake_case("orderDelivery-date") == "order_delivery_date"

    def test_collapses_multiple_underscores(self):
        assert _to_snake_case("order__status") == "order_status"

    def test_lowercases(self):
        assert _to_snake_case("ORDER_ID") == "order_id"

    def test_single_word(self):
        assert _to_snake_case("price") == "price"

    def test_preserves_numbers(self):
        assert _to_snake_case("zipCode2") == "zip_code2"


class TestProfileDataframe:
    def test_row_count(self):
        df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
        result = profile_dataframe(df, "test")
        assert (result["row_count"] == 3).all()

    def test_null_count(self):
        df = pd.DataFrame({"a": [1, None, 3], "b": ["x", "y", None]})
        result = profile_dataframe(df, "test")
        nulls = result.set_index("column")["null_count"]
        assert nulls["a"] == 1
        assert nulls["b"] == 1

    def test_null_pct(self):
        df = pd.DataFrame({"a": [1, None, None, 4]})
        result = profile_dataframe(df, "test")
        assert result.loc[0, "null_pct"] == 50.0

    def test_unique_count(self):
        df = pd.DataFrame({"a": [1, 2, 2, 3]})
        result = profile_dataframe(df, "test")
        assert result.loc[0, "unique_count"] == 3

    def test_dtype_recorded(self):
        df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"], "c": [1.5, 2.5]})
        result = profile_dataframe(df, "test")
        types = result.set_index("column")["dtype"]
        assert "int" in types["a"]
        assert "object" in types["b"] or "str" in types["b"]
        assert "float" in types["c"]
