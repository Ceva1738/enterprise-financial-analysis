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
    with engine.begin() as conn:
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
