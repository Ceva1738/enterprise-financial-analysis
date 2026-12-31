"""Standardize raw extracts and build the star-schema tables.

Grain of the fact tables: one row per fiscal month, cost center, region, and account.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from pipeline import config

ACCOUNT_LOOKUP = {name.lower(): name for name, _category in config.ACCOUNTS}
REGION_LOOKUP = {region.lower(): region for region in config.REGIONS}


def _canonical_text(series: pd.Series, lookup: dict[str, str]) -> pd.Series:
    """Trim whitespace and map case variants to the canonical label. Unknown labels are kept as trimmed text."""
    cleaned = series.str.strip()
    return cleaned.str.lower().map(lookup).fillna(cleaned)


def parse_dates(series: pd.Series) -> pd.Series:
    """Accept ISO (YYYY-MM-DD) and US (MM/DD/YYYY) dates. Unparseable values become NaT."""
    iso = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    us = pd.to_datetime(series, format="%m/%d/%Y", errors="coerce")
    return iso.fillna(us)


def to_fiscal_month_end(dates: pd.Series) -> pd.Series:
    """Roll any date to the last day of its month. Fiscal year equals calendar year in this project."""
    return (dates + pd.offsets.MonthEnd(0)).dt.normalize()


def standardize_actuals(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["transaction_date"] = to_fiscal_month_end(parse_dates(df["transaction_date"]))
    df["cost_center_code"] = df["cost_center_code"].str.strip().str.upper()
    df["region"] = _canonical_text(df["region"], REGION_LOOKUP)
    df["account_name"] = _canonical_text(df["account_name"], ACCOUNT_LOOKUP)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    return df


def _month_start(year: float, month: float) -> pd.Timestamp:
    try:
        if not (np.isfinite(year) and np.isfinite(month)):
            return pd.NaT
        if year != int(year) or month != int(month):
            return pd.NaT
        if not (config.FIRST_YEAR <= year <= config.LAST_YEAR and 1 <= month <= 12):
            return pd.NaT
        return pd.Timestamp(year=int(year), month=int(month), day=1)
    except (TypeError, ValueError, OverflowError):
        return pd.NaT


def standardize_budget(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    fiscal_year = pd.to_numeric(df["fiscal_year"], errors="coerce")
    fiscal_period = pd.to_numeric(df["fiscal_period"], errors="coerce")
    starts = [_month_start(y, m) for y, m in zip(fiscal_year, fiscal_period)]
    df["transaction_date"] = to_fiscal_month_end(pd.to_datetime(pd.Series(starts, index=df.index)))
    df["cost_center_code"] = df["cost_center_code"].str.strip().str.upper()
    df["region"] = _canonical_text(df["region"], REGION_LOOKUP)
    df["account_name"] = _canonical_text(df["account_name"], ACCOUNT_LOOKUP)
    df["budget_amount"] = pd.to_numeric(df["budget_amount"], errors="coerce")
    return df


def build_dimensions() -> dict[str, pd.DataFrame]:
    """Dimension tables with integer surrogate keys assigned in reference-data order."""
    cost_center = pd.DataFrame(
        config.COST_CENTERS,
        columns=["cost_center_code", "cost_center_name", "department", "business_unit"],
    )
    cost_center.insert(0, "cost_center_key", np.arange(1, len(cost_center) + 1))

    account = pd.DataFrame(config.ACCOUNTS, columns=["account_name", "account_category"])
    account.insert(0, "account_key", np.arange(1, len(account) + 1))

    region = pd.DataFrame({"region_name": config.REGIONS})
    region.insert(0, "region_key", np.arange(1, len(region) + 1))

    return {"cost_center": cost_center, "account": account, "region": region}


def build_dim_date(dates: pd.Series) -> pd.DataFrame:
    unique_dates = pd.DatetimeIndex(sorted(dates.dropna().unique()))
    return pd.DataFrame({
        "date_key": unique_dates.strftime("%Y%m%d").astype(int),
        "full_date": unique_dates.date,
        "fiscal_year": unique_dates.year,
        "fiscal_period": unique_dates.month,
        "month_name": unique_dates.strftime("%B"),
        "fiscal_quarter": unique_dates.quarter,
    })


def build_fact(clean: pd.DataFrame, value_column: str, dims: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Attach surrogate keys and aggregate to the fiscal-month grain."""
    keyed = clean.merge(dims["cost_center"][["cost_center_code", "cost_center_key"]], on="cost_center_code")
    keyed = keyed.merge(dims["account"][["account_name", "account_key"]], on="account_name")
    keyed = keyed.merge(dims["region"][["region_name", "region_key"]], left_on="region", right_on="region_name")
    keyed["date_key"] = keyed["transaction_date"].dt.strftime("%Y%m%d").astype(int)
    return keyed.groupby(
        ["date_key", "cost_center_key", "region_key", "account_key"], as_index=False
    )[value_column].sum()


def build_warehouse_tables(actuals_valid: pd.DataFrame, budget_valid: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return every table keyed by its database table name."""
    dims = build_dimensions()
    dim_date = build_dim_date(
        pd.concat([actuals_valid["transaction_date"], budget_valid["transaction_date"]], ignore_index=True)
    )
    return {
        "dim_date": dim_date,
        "dim_cost_center": dims["cost_center"],
        "dim_account": dims["account"],
        "dim_region": dims["region"],
        "fact_actuals": build_fact(actuals_valid, "amount", dims),
        "fact_budget": build_fact(budget_valid, "budget_amount", dims),
    }
