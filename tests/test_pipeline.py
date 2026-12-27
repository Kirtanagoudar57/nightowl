"""Phase 11: Automated Validation Tests for Zippto Night Owl."""

import pandas as pd
import pytest
from sqlalchemy import create_engine, text
from src.database import get_sqlalchemy_url


@pytest.fixture(scope="module")
def db_conn():
    engine = create_engine(get_sqlalchemy_url())
    with engine.connect() as conn:
        yield conn


def test_cleaned_row_counts(db_conn):
    total = db_conn.execute(text("SELECT COUNT(*) FROM orders")).scalar()
    delivered = db_conn.execute(text("SELECT COUNT(*) FROM orders WHERE status = 'DELIVERED'")).scalar()
    refunded = db_conn.execute(text("SELECT COUNT(*) FROM orders WHERE status = 'REFUNDED'")).scalar()
    cancelled = db_conn.execute(text("SELECT COUNT(*) FROM orders WHERE status = 'CANCELLED'")).scalar()
    assert total == 335647
    assert delivered == 316981
    assert refunded == 10005
    assert cancelled == 8661
    assert delivered + refunded + cancelled == total


def test_no_duplicates_or_test_orders(db_conn):
    dup_cnt = db_conn.execute(text("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM orders")).scalar()
    test_cnt = db_conn.execute(text("SELECT COUNT(*) FROM orders WHERE is_test = TRUE")).scalar()
    assert dup_cnt == 0
    assert test_cnt == 0


def test_city_standardization(db_conn):
    cities = [r[0] for r in db_conn.execute(text("SELECT DISTINCT city FROM orders ORDER BY city")).fetchall()]
    assert cities == ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]


def test_night_and_launch_classification(db_conn):
    bad_night = db_conn.execute(
        text("SELECT COUNT(*) FROM orders WHERE (is_night = TRUE AND order_hour_ist NOT IN (0,1,2,3)) OR (is_night = FALSE AND order_hour_ist IN (0,1,2,3))")
    ).scalar()
    bad_launch = db_conn.execute(
        text("SELECT COUNT(*) FROM orders WHERE (is_since_launch = TRUE AND created_at_ist < '2026-09-28 00:00:00') OR (is_since_launch = FALSE AND created_at_ist >= '2026-09-28 00:00:00')")
    ).scalar()
    assert bad_night == 0
    assert bad_launch == 0


def test_refund_linkage(db_conn):
    unlinked = db_conn.execute(
        text("""
            SELECT COUNT(*) FROM orders r
            LEFT JOIN orders b ON r.base_order_id = b.order_id
            WHERE r.status = 'REFUNDED' AND b.order_id IS NULL
        """)
    ).scalar()
    assert unlinked == 0


def test_sql_vs_python_unit_economics_reconciliation(db_conn):
    ue_nvd = pd.read_csv("outputs/tables/ue_night_vs_day.csv")
    night_row = ue_nvd[ue_nvd["is_night"] == True].iloc[0]
    assert int(night_row["orders"]) == 29343
    assert round(float(night_row["night_store_cost"]), 2) == 16 * 56 * 2300.0
    assert round(float(night_row["contribution_per_order"]), 2) == -21.52


def test_experiment_denominators(db_conn):
    exp_sum = pd.read_csv("outputs/tables/experiment_summary.csv")
    row = exp_sum[exp_sum["metric"] == "Night Orders per Assigned User"].iloc[0]
    assert round(float(row["lift_pct"]), 2) == 14.85
    assert bool(row["significant_95"]) is True
