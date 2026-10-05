"""Smoke tests: every dashboard page renders against the test warehouse."""

import pytest
from streamlit.testing.v1 import AppTest

from src.config import ROOT
from src.dashboard import db

PAGES = ["Overview", "Revenue & Categories", "Customers", "Sellers", "Delivery", "Reviews"]


@pytest.fixture
def dashboard(test_db_path, monkeypatch) -> AppTest:
    monkeypatch.setattr(db, "DATABASE_URL", f"sqlite:///{test_db_path}")
    db.get_engine.clear()
    db.query.clear()
    yield AppTest.from_file(str(ROOT / "src" / "dashboard" / "app.py"), default_timeout=30)
    db.get_engine().dispose()
    db.get_engine.clear()
    db.query.clear()


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(dashboard, page):
    dashboard.run()
    dashboard.radio[0].set_value(page).run()
    assert not dashboard.exception, [e.message for e in dashboard.exception]
    assert dashboard.title[0].value
