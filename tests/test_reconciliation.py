"""Independent reconciliation of the financial totals.

The pipeline cleans the raw extracts and loads them into PostgreSQL. These tests
recompute the same totals directly from the raw CSV files with separate, simpler
cleaning logic, then compare the results with the reporting views. If the two
paths disagree, either the pipeline or the views have a defect.

The pure-pandas checks run anywhere. The database comparisons are skipped unless
DATABASE_URL is set, like the other integration tests.
"""
import os

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from pipeline import config, run_pipeline

DATABASE_URL = os.environ.get("DATABASE_URL")
TOLERANCE = 0.05  # dollars; the database stores NUMERIC(18, 2)

CATEGORY_BY_ACCOUNT = {name: category for name, category in config.ACCOUNTS}
CANONICAL_ACCOUNT = {name.casefold(): name for name, _ in config.ACCOUNTS}
KNOWN_COST_CENTERS = {code for code, *_ in config.COST_CENTERS}


def _month_end(parsed: pd.Series) -> pd.Series:
    return parsed + pd.offsets.MonthEnd(0)


def independent_actuals() -> pd.DataFrame:
    """Clean the raw actuals with a separate implementation and return one row per valid ledger line."""
    raw = pd.read_csv(config.ACTUALS_FILE, dtype=str)
    df = raw.apply(lambda col: col.str.strip())
    df["account_name"] = df["account_name"].str.casefold().map(CANONICAL_ACCOUNT)
    df["period_end"] = _month_end(pd.to_datetime(df["transaction_date"], format="mixed"))
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["category"] = df["account_name"].map(CATEGORY_BY_ACCOUNT)
    df = df.dropna(subset=["amount", "period_end", "category"])
    df = df[df["cost_center_code"].isin(KNOWN_COST_CENTERS)]
    df = df.drop_duplicates(subset=["transaction_date", "cost_center_code", "region", "account_name", "amount"])
    df["fiscal_year"] = df["period_end"].dt.year
    return df


def independent_budget() -> pd.DataFrame:
    """Clean the raw plan file the same way. Budget rows with a missing amount are dropped."""
    df = pd.read_csv(config.BUDGET_FILE, dtype=str)
    df["account_name"] = df["account_name"].str.strip().str.casefold().map(CANONICAL_ACCOUNT)
    df["category"] = df["account_name"].map(CATEGORY_BY_ACCOUNT)
    df["budget_amount"] = pd.to_numeric(df["budget_amount"], errors="coerce")
    df["fiscal_year"] = pd.to_numeric(df["fiscal_year"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["budget_amount", "category", "fiscal_year"])
    df = df[df["cost_center_code"].str.strip().isin(KNOWN_COST_CENTERS)]
    return df


def independent_annual_pnl() -> pd.DataFrame:
    """Revenue, COGS, operating expenses, and operating profit by fiscal year, from raw data only."""
    actuals = independent_actuals()
    by_category = actuals.pivot_table(index="fiscal_year", columns="category",
                                      values="amount", aggfunc="sum", fill_value=0.0)
    pnl = pd.DataFrame({
        "revenue": by_category[config.REVENUE],
        "cogs": by_category[config.COST_OF_GOODS_SOLD],
        "opex": by_category[config.OPERATING_EXPENSE],
    })
    pnl["operating_profit"] = pnl["revenue"] - pnl["cogs"] - pnl["opex"]
    return pnl


# ---------- Pure pandas checks: these run without a database ----------

def test_independent_cleaning_keeps_all_clean_rows():
    """Raw rows minus the injected problems should equal the cleaned row count."""
    raw_rows = len(pd.read_csv(config.ACTUALS_FILE, dtype=str))
    cleaned = independent_actuals()
    # 5 missing amounts + 3 unknown cost centers + 15 duplicates are removed.
    assert len(cleaned) == raw_rows - 5 - 3 - 15


def test_every_actual_row_maps_to_a_known_category():
    cleaned = independent_actuals()
    assert set(cleaned["category"].unique()) == {config.REVENUE, config.COST_OF_GOODS_SOLD,
                                                 config.OPERATING_EXPENSE}


def test_independent_profit_identity_holds_each_year():
    pnl = independent_annual_pnl()
    recomputed = pnl["revenue"] - pnl["cogs"] - pnl["opex"]
    assert (pnl["operating_profit"] - recomputed).abs().max() < TOLERANCE


def test_budget_covers_every_fiscal_year():
    budget = independent_budget()
    assert sorted(budget["fiscal_year"].unique().tolist()) == [2023, 2024, 2025]


# ---------- Database comparisons: require DATABASE_URL ----------

@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not set")
    run_pipeline.run_pipeline(DATABASE_URL, rejects_path=tmp_path_factory.mktemp("rec") / "rejects.csv")
    eng = create_engine(DATABASE_URL)
    yield eng
    eng.dispose()


@pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")
def test_annual_pnl_matches_raw_recomputation(engine):
    expected = independent_annual_pnl()
    with engine.connect() as conn:
        db = pd.read_sql(text("""
            SELECT fiscal_year,
                   SUM(revenue) AS revenue,
                   SUM(cost_of_goods_sold) AS cogs,
                   SUM(operating_expenses) AS opex,
                   SUM(operating_profit) AS operating_profit
            FROM vw_monthly_pnl GROUP BY fiscal_year ORDER BY fiscal_year
        """), conn).set_index("fiscal_year")
    for column in ["revenue", "cogs", "opex", "operating_profit"]:
        diff = (db[column].astype(float) - expected[column]).abs()
        assert diff.max() < TOLERANCE, f"{column} differs from raw recomputation: {diff.to_dict()}"


@pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")
def test_budget_totals_match_raw_recomputation(engine):
    budget = independent_budget()
    expected = budget.groupby(["fiscal_year", "category"])["budget_amount"].sum()
    with engine.connect() as conn:
        db = pd.read_sql(text("""
            SELECT fiscal_year, account_category AS category, SUM(budget_amount) AS budget_amount
            FROM vw_budget_vs_actual
            GROUP BY fiscal_year, account_category
        """), conn).set_index(["fiscal_year", "category"])["budget_amount"]
    aligned = pd.concat([db.astype(float), expected.astype(float)], axis=1, keys=["db", "raw"]).fillna(0)
    assert (aligned["db"] - aligned["raw"]).abs().max() < TOLERANCE


@pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")
def test_favorable_variance_matches_raw_recomputation(engine):
    actuals = independent_actuals().groupby(["fiscal_year", "category"])["amount"].sum()
    budget = independent_budget().groupby(["fiscal_year", "category"])["budget_amount"].sum()
    frame = pd.concat([actuals, budget], axis=1, keys=["actual", "budget"]).fillna(0.0)
    frame["favorable"] = [
        (a - b) if cat == config.REVENUE else (b - a)
        for (year, cat), a, b in zip(frame.index, frame["actual"], frame["budget"])
    ]
    with engine.connect() as conn:
        db = pd.read_sql(text("""
            SELECT fiscal_year, account_category AS category, SUM(favorable_variance) AS favorable
            FROM vw_budget_vs_actual GROUP BY fiscal_year, account_category
        """), conn).set_index(["fiscal_year", "category"])["favorable"]
    aligned = pd.concat([db.astype(float), frame["favorable"]], axis=1, keys=["db", "raw"]).fillna(0)
    assert (aligned["db"] - aligned["raw"]).abs().max() < TOLERANCE
