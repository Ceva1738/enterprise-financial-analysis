"""Central configuration: file paths, reference data, and constants.

All data in this project is synthetic. Cost centers, business units, and amounts
are fictional and do not describe any real organization.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"

ACTUALS_FILE = DATA_RAW_DIR / "monthly_ledger_actuals.csv"
BUDGET_FILE = DATA_RAW_DIR / "annual_plan_budget.csv"
REJECTS_FILE = DATA_PROCESSED_DIR / "rejected_records.csv"

RANDOM_SEED = 20240101
FIRST_YEAR = 2023
LAST_YEAR = 2025

# (cost_center_code, cost_center_name, department, business_unit)
COST_CENTERS = [
    ("CC1001", "Enterprise Sales", "Sales", "Enterprise Services"),
    ("CC1002", "Consumer Sales", "Sales", "Consumer Products"),
    ("CC1003", "Retail Account Management", "Sales", "Retail Partnerships"),
    ("CC2001", "Brand Marketing", "Marketing", "Consumer Products"),
    ("CC2002", "Retail Marketing", "Marketing", "Retail Partnerships"),
    ("CC3001", "Consumer Supply Chain", "Operations", "Consumer Products"),
    ("CC3002", "Enterprise Service Delivery", "Operations", "Enterprise Services"),
    ("CC3003", "Retail Fulfillment", "Operations", "Retail Partnerships"),
    ("CC4001", "Finance and Accounting", "Finance", "Corporate Shared"),
    ("CC5001", "Information Technology", "IT", "Corporate Shared"),
    ("CC6001", "Human Resources", "HR", "Corporate Shared"),
]

# (account_name, account_category)
REVENUE = "Revenue"
COST_OF_GOODS_SOLD = "Cost of Goods Sold"
OPERATING_EXPENSE = "Operating Expense"

ACCOUNTS = [
    ("Product Sales", REVENUE),
    ("Service Revenue", REVENUE),
    ("Materials", COST_OF_GOODS_SOLD),
    ("Direct Labor", COST_OF_GOODS_SOLD),
    ("Salaries and Benefits", OPERATING_EXPENSE),
    ("Marketing Programs", OPERATING_EXPENSE),
    ("Software and Subscriptions", OPERATING_EXPENSE),
    ("Facilities", OPERATING_EXPENSE),
    ("Travel and Entertainment", OPERATING_EXPENSE),
]

REGIONS = ["North America", "Europe", "Asia Pacific", "Latin America"]


def get_database_url() -> str:
    """Return the PostgreSQL connection string from the DATABASE_URL environment variable."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. Copy .env.example and export the variable first."
        )
    return url
