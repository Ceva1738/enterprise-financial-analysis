"""Generate deterministic, fully synthetic financial data.

Output is two CSV extracts in data/raw/:
- monthly_ledger_actuals.csv  (general-ledger style export)
- annual_plan_budget.csv      (plan file)

A small number of data quality issues are injected on purpose so the validation
layer has real work to do. They are listed in docs/data_dictionary.md.
"""
from __future__ import annotations

import argparse
import logging
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import config

logger = logging.getLogger(__name__)

SEASONALITY = {1: 0.92, 2: 0.90, 3: 0.98, 4: 1.00, 5: 1.01, 6: 1.03,
               7: 0.97, 8: 0.99, 9: 1.02, 10: 1.05, 11: 1.12, 12: 1.18}

REGION_SHARE = {"North America": 0.42, "Europe": 0.26,
                "Asia Pacific": 0.20, "Latin America": 0.12}

# Revenue: monthly base for the three sales cost centers, split by account.
REVENUE_BASE = {"CC1001": 8_550_000, "CC1002": 11_700_000, "CC1003": 5_400_000}
REVENUE_MIX = {
    "CC1001": {"Product Sales": 0.35, "Service Revenue": 0.65},
    "CC1002": {"Product Sales": 0.80, "Service Revenue": 0.20},
    "CC1003": {"Product Sales": 0.90, "Service Revenue": 0.10},
}
# Yearly index by region (2023 = 1.00). Actual performance.
ACTUAL_REVENUE_INDEX = {
    "North America": [1.00, 1.08, 1.16],
    "Europe": [1.00, 1.04, 1.04],
    "Asia Pacific": [1.00, 1.10, 1.19],
    "Latin America": [1.00, 1.02, 0.95],
}
# Plan index. Europe and Latin America plans are more ambitious than results.
PLAN_REVENUE_INDEX = {
    "North America": [1.00, 1.06, 1.11],
    "Europe": [1.00, 1.07, 1.12],
    "Asia Pacific": [1.00, 1.06, 1.10],
    "Latin America": [1.00, 1.05, 1.10],
}

# Cost of goods sold: each operations cost center serves one sales cost center.
OPS_TO_SALES_CC = {"CC3001": "CC1002", "CC3002": "CC1001", "CC3003": "CC1003"}
COGS_MIX = {"Materials": 0.60, "Direct Labor": 0.40}
COGS_ACTUAL_RATIO = {"CC3001": 0.58, "CC3002": 0.42, "CC3003": 0.66}
COGS_PLAN_RATIO = {"CC3001": 0.56, "CC3002": 0.43, "CC3003": 0.64}

# Operating expenses.
SALES_CCS = ("CC1001", "CC1002", "CC1003")
SALARIES_BASE = {"CC1001": 650_000, "CC1002": 760_000, "CC1003": 430_000,
                 "CC2001": 340_000, "CC2002": 280_000,
                 "CC3001": 880_000, "CC3002": 640_000, "CC3003": 410_000,
                 "CC4001": 310_000, "CC5001": 500_000, "CC6001": 200_000}
MARKETING_BASE = {"CC1001": 110_000, "CC1002": 210_000, "CC1003": 80_000,
                  "CC2001": 900_000, "CC2002": 620_000}
SEASONAL_ACCOUNTS = {"Marketing Programs", "Travel and Entertainment"}
OPEX_PLAN_INDEX = [1.00, 1.05, 1.10]
OPEX_ACTUAL_INDEX = [1.00, 1.05, 1.10]


def build_opex_base() -> dict[str, dict[str, float]]:
    """Monthly operating expense base (company-wide) by cost center and account."""
    base: dict[str, dict[str, float]] = {}
    for cc, salaries in SALARIES_BASE.items():
        travel_rate = 0.04 if cc in SALES_CCS else 0.01
        accounts = {
            "Salaries and Benefits": float(salaries),
            "Software and Subscriptions": 0.06 * salaries,
            "Facilities": 0.07 * salaries,
            "Travel and Entertainment": travel_rate * salaries,
        }
        if cc in MARKETING_BASE:
            accounts["Marketing Programs"] = float(MARKETING_BASE[cc])
        base[cc] = accounts
    return base


def actual_overspend_factor(cost_center: str, account: str, year_index: int, month: int) -> float:
    """Deliberate overspends that give the reports real variances to investigate."""
    if cost_center == "CC2001" and account == "Marketing Programs" and month >= 10:
        return 1.15  # Brand Marketing overspends in Q4 campaigns
    if cost_center == "CC5001" and account == "Software and Subscriptions" and year_index >= 1:
        return 1.12  # Software costs grow faster than planned
    if cost_center == "CC1002" and account == "Travel and Entertainment" and year_index == 2:
        return 1.30  # Consumer Sales travel spike in the latest year
    return 1.0


def _actual_row(txn_date: str, cost_center: str, region: str, account: str, amount: float) -> dict:
    return {"transaction_date": txn_date, "cost_center_code": cost_center, "region": region,
            "account_name": account, "amount": round(float(amount), 2)}


def _budget_row(period: pd.Period, cost_center: str, region: str, account: str, amount: float) -> dict:
    return {"fiscal_year": period.year, "fiscal_period": period.month,
            "cost_center_code": cost_center, "region": region,
            "account_name": account, "budget_amount": round(float(amount), 2)}


def generate_base_tables(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build actual and budget rows before any quality issues are injected."""
    actual_rows: list[dict] = []
    budget_rows: list[dict] = []
    opex_base = build_opex_base()

    for period in pd.period_range(f"{config.FIRST_YEAR}-01", f"{config.LAST_YEAR}-12", freq="M"):
        year_index = period.year - config.FIRST_YEAR
        month = period.month
        season = SEASONALITY[month]
        txn_date = period.end_time.date().isoformat()
        revenue_actual: dict[tuple[str, str], float] = {}
        revenue_plan: dict[tuple[str, str], float] = {}

        # Revenue
        for cc, base in REVENUE_BASE.items():
            for region, share in REGION_SHARE.items():
                for account, mix in REVENUE_MIX[cc].items():
                    plan = base * season * PLAN_REVENUE_INDEX[region][year_index] * share * mix
                    actual = (base * season * ACTUAL_REVENUE_INDEX[region][year_index]
                              * share * mix * rng.normal(1.0, 0.035))
                    actual_rows.append(_actual_row(txn_date, cc, region, account, actual))
                    budget_rows.append(_budget_row(period, cc, region, account, plan))
                    revenue_actual[(cc, region)] = revenue_actual.get((cc, region), 0.0) + actual
                    revenue_plan[(cc, region)] = revenue_plan.get((cc, region), 0.0) + plan

        # Cost of goods sold, driven by the matching sales cost center's revenue
        for ops_cc, sales_cc in OPS_TO_SALES_CC.items():
            for region in REGION_SHARE:
                cogs_actual = (revenue_actual[(sales_cc, region)] * COGS_ACTUAL_RATIO[ops_cc]
                               * rng.normal(1.0, 0.02))
                cogs_plan = revenue_plan[(sales_cc, region)] * COGS_PLAN_RATIO[ops_cc]
                for account, mix in COGS_MIX.items():
                    actual_rows.append(_actual_row(txn_date, ops_cc, region, account, cogs_actual * mix))
                    budget_rows.append(_budget_row(period, ops_cc, region, account, cogs_plan * mix))

        # Operating expenses
        for cc, accounts in opex_base.items():
            for account, base in accounts.items():
                seasonal = season if account in SEASONAL_ACCOUNTS else 1.0
                for region, share in REGION_SHARE.items():
                    plan = base * share * OPEX_PLAN_INDEX[year_index] * seasonal
                    actual = (base * share * OPEX_ACTUAL_INDEX[year_index] * seasonal
                              * actual_overspend_factor(cc, account, year_index, month)
                              * rng.normal(1.0, 0.03))
                    actual_rows.append(_actual_row(txn_date, cc, region, account, actual))
                    budget_rows.append(_budget_row(period, cc, region, account, plan))

    return pd.DataFrame(actual_rows), pd.DataFrame(budget_rows)


def inject_quality_issues(actuals: pd.DataFrame, budget: pd.DataFrame,
                          rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Add realistic messiness so the ETL validation layer has real work to do.

    Issues injected (counts are small, roughly realistic for a manual extract):
    - ~4% of account labels with inconsistent case or stray whitespace (fixed by standardization)
    - ~3% of transaction dates written as MM/DD/YYYY instead of ISO (fixed by standardization)
    - 5 missing actual amounts (rejected)
    - 3 actual rows with an unknown cost center code (rejected)
    - 15 exact duplicate actual rows (rejected)
    - 3 missing budget amounts (rejected)
    """
    actuals = actuals.copy()
    budget = budget.copy()
    n = len(actuals)
    order = rng.permutation(n)
    cursor = 0

    touched: set[int] = set()

    def take(count: int) -> np.ndarray:
        nonlocal cursor
        picked = order[cursor:cursor + count]
        cursor += count
        touched.update(int(p) for p in picked)
        return picked

    for pos in take(int(0.04 * n)):
        value = actuals.loc[pos, "account_name"]
        style = rng.choice(["upper", "pad"])
        actuals.loc[pos, "account_name"] = value.upper() if style == "upper" else f"  {value}  "

    for pos in take(int(0.03 * n)):
        iso = actuals.loc[pos, "transaction_date"]
        actuals.loc[pos, "transaction_date"] = datetime.strptime(iso, "%Y-%m-%d").strftime("%m/%d/%Y")

    for pos in take(5):
        actuals.loc[pos, "amount"] = np.nan

    for pos in take(3):
        actuals.loc[pos, "cost_center_code"] = "CC9999"

    # Duplicate only clean rows, so every injected issue is counted exactly once.
    clean_positions = np.setdiff1d(np.arange(n), np.fromiter(touched, dtype=int))
    duplicate_positions = rng.choice(clean_positions, size=15, replace=False)
    actuals = pd.concat([actuals, actuals.loc[duplicate_positions]], ignore_index=True)

    for pos in rng.permutation(len(budget))[:3]:
        budget.loc[pos, "budget_amount"] = np.nan

    return actuals, budget


def generate_synthetic_data(seed: int = config.RANDOM_SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (actuals, budget) raw extracts, including the injected quality issues."""
    rng = np.random.default_rng(seed)
    actuals, budget = generate_base_tables(rng)
    return inject_quality_issues(actuals, budget, rng)


def write_raw_extracts(seed: int = config.RANDOM_SEED,
                       actuals_path: Path = config.ACTUALS_FILE,
                       budget_path: Path = config.BUDGET_FILE) -> tuple[int, int]:
    """Generate the extracts and write them as CSV. Returns (actual_rows, budget_rows)."""
    actuals, budget = generate_synthetic_data(seed)
    actuals_path.parent.mkdir(parents=True, exist_ok=True)
    actuals.to_csv(actuals_path, index=False)
    budget.to_csv(budget_path, index=False)
    logger.info("Wrote %s rows to %s and %s rows to %s",
                len(actuals), actuals_path, len(budget), budget_path)
    return len(actuals), len(budget)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic financial extracts.")
    parser.add_argument("--seed", type=int, default=config.RANDOM_SEED)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    write_raw_extracts(seed=args.seed)


if __name__ == "__main__":
    main()
