"""Validation for the source extracts.

Two levels of checks:
1. Structural: required columns must exist, otherwise the run stops.
2. Row-level rules: failing rows go to a rejects file with a reason, instead of
   being silently dropped.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from pipeline import config

ACTUALS_REQUIRED_COLUMNS = ["transaction_date", "cost_center_code", "region", "account_name", "amount"]
BUDGET_REQUIRED_COLUMNS = ["fiscal_year", "fiscal_period", "cost_center_code", "region",
                           "account_name", "budget_amount"]
ACTUALS_KEY = ["transaction_date", "cost_center_code", "region", "account_name"]
BUDGET_KEY = ["transaction_date", "cost_center_code", "region", "account_name"]


class MissingColumnsError(ValueError):
    """Raised when a source file lacks required columns."""


def require_columns(df: pd.DataFrame, required: list[str], source_name: str) -> None:
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise MissingColumnsError(f"{source_name} is missing required columns: {', '.join(missing)}")


def find_rejections(df: pd.DataFrame, rules: list[tuple[str, pd.Series]]) -> pd.Series:
    """Return a reason string per row. An empty string means the row passed every rule."""
    reasons: list[list[str]] = [[] for _ in range(len(df))]
    for message, failed in rules:
        failed_array = np.asarray(failed, dtype=bool)
        for position in np.flatnonzero(failed_array):
            reasons[position].append(message)
    return pd.Series(["; ".join(row) for row in reasons], index=df.index)


def _split(df: pd.DataFrame, rules: list[tuple[str, pd.Series]],
           key_columns: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply the rules, then flag duplicate keys among rows that passed them."""
    reasons = find_rejections(df, rules)
    still_valid = reasons == ""
    duplicated = pd.Series(False, index=df.index)
    duplicated.loc[still_valid] = df.loc[still_valid].duplicated(subset=key_columns, keep="first")
    reasons = find_rejections(df, rules + [("duplicate record", duplicated)])

    rejected_mask = reasons != ""
    valid = df.loc[~rejected_mask].copy()
    rejected = df.loc[rejected_mask].copy()
    rejected["rejection_reason"] = reasons[rejected_mask]
    return valid, rejected


def validate_actuals(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split standardized actuals into (valid, rejected)."""
    rules = [
        ("invalid or missing transaction date", df["transaction_date"].isna()),
        ("transaction date outside the reporting years", df["transaction_date"].notna() &
         ~df["transaction_date"].dt.year.between(config.FIRST_YEAR, config.LAST_YEAR)),
        ("missing or non-numeric amount", df["amount"].isna()),
        ("non-finite amount", df["amount"].notna() & ~np.isfinite(pd.to_numeric(df["amount"], errors="coerce"))),
        ("negative amount", df["amount"] < 0),
        ("unknown cost center", ~df["cost_center_code"].isin([c[0] for c in config.COST_CENTERS])),
        ("unknown account", ~df["account_name"].isin([a[0] for a in config.ACCOUNTS])),
        ("unknown region", ~df["region"].isin(config.REGIONS)),
    ]
    return _split(df, rules, ACTUALS_KEY)


def validate_budget(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split standardized budget rows into (valid, rejected)."""
    rules = [
        ("invalid fiscal year or period", df["transaction_date"].isna()),
        ("missing or non-numeric budget amount", df["budget_amount"].isna()),
        ("non-finite budget amount", df["budget_amount"].notna() & ~np.isfinite(pd.to_numeric(df["budget_amount"], errors="coerce"))),
        ("negative budget amount", df["budget_amount"] < 0),
        ("unknown cost center", ~df["cost_center_code"].isin([c[0] for c in config.COST_CENTERS])),
        ("unknown account", ~df["account_name"].isin([a[0] for a in config.ACCOUNTS])),
        ("unknown region", ~df["region"].isin(config.REGIONS)),
    ]
    return _split(df, rules, BUDGET_KEY)
