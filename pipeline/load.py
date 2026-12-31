"""Load validated tables into PostgreSQL.

The whole load runs in one transaction. The schema is rebuilt from SQL, then the tables
are reloaded, so re-running the pipeline replaces the data instead of appending duplicates.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

TABLE_LOAD_ORDER = (
    "dim_date",
    "dim_cost_center",
    "dim_account",
    "dim_region",
    "fact_actuals",
    "fact_budget",
)


def load_warehouse(engine: Engine, tables: dict[str, pd.DataFrame],
                   sql_files: list[Path]) -> dict[str, int]:
    """Run the SQL scripts, load every table, and return row counts from the database."""
    # This is a destructive full-refresh of the project's own tables, never a
    # generic migration tool. Refuse unexpected database names before connecting.
    if engine.url.get_backend_name() != "postgresql" or engine.url.database not in {
        "finance_portfolio", "finance_portfolio_test"
    }:
        raise ValueError("Use a dedicated PostgreSQL finance_portfolio or finance_portfolio_test database.")
    with engine.begin() as conn:
        # Scope the unqualified SQL explicitly to the intended schema and serialize
        # concurrent refreshes. Unexpected dependent objects cause rollback, not cascade.
        conn.exec_driver_sql("SET LOCAL search_path TO public, pg_catalog")
        conn.exec_driver_sql("SELECT pg_advisory_xact_lock(20240101)")
        for path in sql_files:
            conn.exec_driver_sql(path.read_text(encoding="utf-8"))
        for table_name in TABLE_LOAD_ORDER:
            logger.info("Loading %s (%s rows)", table_name, len(tables[table_name]))
            tables[table_name].to_sql(table_name, conn, if_exists="append", index=False,
                                      method="multi", chunksize=1000)
        counts = {
            name: conn.exec_driver_sql(f"SELECT COUNT(*) FROM {name}").scalar()
            for name in TABLE_LOAD_ORDER
        }
    return counts
