"""Integration tests. They run the full pipeline against PostgreSQL.

Skipped automatically when DATABASE_URL is not set, so unit tests still run anywhere.
"""
import os
import re

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from pipeline import config, generate_data, run_pipeline

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture(scope="module")
def raw_files(tmp_path_factory):
    folder = tmp_path_factory.mktemp("raw")
    actuals_path = folder / "monthly_ledger_actuals.csv"
    budget_path = folder / "annual_plan_budget.csv"
    generate_data.write_raw_extracts(seed=config.RANDOM_SEED,
                                     actuals_path=actuals_path, budget_path=budget_path)
    return actuals_path, budget_path, folder / "rejected_records.csv"


def _run(raw_files):
    actuals_path, budget_path, rejects_path = raw_files
    return run_pipeline.run_pipeline(DATABASE_URL, actuals_path=actuals_path,
                                     budget_path=budget_path, rejects_path=rejects_path)


@pytest.fixture(scope="module")
def summary(raw_files):
    return _run(raw_files)


@pytest.fixture(scope="module")
def engine():
    eng = create_engine(DATABASE_URL)
    yield eng
    eng.dispose()


def test_dimension_row_counts(summary):
    counts = summary["loaded_row_counts"]
    assert counts["dim_date"] == 36
    assert counts["dim_cost_center"] == len(config.COST_CENTERS)
    assert counts["dim_account"] == len(config.ACCOUNTS)
    assert counts["dim_region"] == len(config.REGIONS)


def test_rejections_match_injected_issues(summary):
    reasons = summary["rejection_reasons"]
    assert reasons["duplicate record"] == 15
    assert reasons["unknown cost center"] == 3
    assert reasons["missing or non-numeric amount"] == 5
    assert reasons["missing or non-numeric budget amount"] == 3


def test_database_totals_reconcile_with_pipeline(summary, engine):
    with engine.connect() as conn:
        db_actual = conn.execute(text("SELECT SUM(amount) FROM fact_actuals")).scalar()
        db_budget = conn.execute(text("SELECT SUM(budget_amount) FROM fact_budget")).scalar()
    assert float(db_actual) == pytest.approx(summary["actual_total_loaded"], abs=0.01)
    assert float(db_budget) == pytest.approx(summary["budget_total_loaded"], abs=0.01)


def test_pipeline_is_repeatable(raw_files, summary, engine):
    second = _run(raw_files)
    assert second["loaded_row_counts"] == summary["loaded_row_counts"]
    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM fact_actuals")).scalar()
    assert count == summary["loaded_row_counts"]["fact_actuals"]


def test_variance_sign_convention_in_view(summary, engine):
    with engine.connect() as conn:
        revenue_errors = conn.execute(text("""
            SELECT COUNT(*) FROM vw_budget_vs_actual
            WHERE account_category = 'Revenue'
              AND favorable_variance <> actual_amount - budget_amount
        """)).scalar()
        cost_errors = conn.execute(text("""
            SELECT COUNT(*) FROM vw_budget_vs_actual
            WHERE account_category <> 'Revenue'
              AND favorable_variance <> budget_amount - actual_amount
        """)).scalar()
    assert revenue_errors == 0
    assert cost_errors == 0


def test_monthly_pnl_identity_holds(summary, engine):
    with engine.connect() as conn:
        mismatches = conn.execute(text("""
            SELECT COUNT(*) FROM vw_monthly_pnl
            WHERE operating_profit <> revenue - cost_of_goods_sold - operating_expenses
        """)).scalar()
    assert mismatches == 0


def test_analysis_queries_all_execute(summary, engine):
    sql = open(config.SQL_DIR / "03_analysis_queries.sql", encoding="utf-8").read()
    statements = [s.strip() for s in re.sub(r"--[^\n]*", "", sql).split(";") if s.strip()]
    assert len(statements) == 6
    with engine.connect() as conn:
        for number, statement in enumerate(statements, start=1):
            rows = pd.read_sql(text(statement), conn)
            assert len(rows) > 0, f"analysis query Q{number} returned no rows"
