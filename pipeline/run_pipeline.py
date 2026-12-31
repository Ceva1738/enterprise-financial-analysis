"""Command-line entry point: extract, validate, transform, load.

Usage:
    export DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/finance_portfolio
    python -m pipeline.run_pipeline [--regenerate-data]
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

from pipeline import config, generate_data, load, transform, validate

logger = logging.getLogger("pipeline")


def extract(path: Path) -> pd.DataFrame:
    """Read a CSV as text. Typing happens in the standardize step, so bad values are visible and rejectable."""
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run: python -m pipeline.generate_data")
    return pd.read_csv(path, dtype=str)


def run_pipeline(database_url: str,
                 actuals_path: Path = config.ACTUALS_FILE,
                 budget_path: Path = config.BUDGET_FILE,
                 rejects_path: Path = config.REJECTS_FILE,
                 sql_dir: Path = config.SQL_DIR) -> dict:
    actuals_raw = extract(actuals_path)
    budget_raw = extract(budget_path)
    logger.info("Extracted %s actual rows and %s budget rows", len(actuals_raw), len(budget_raw))

    validate.require_columns(actuals_raw, validate.ACTUALS_REQUIRED_COLUMNS, actuals_path.name)
    validate.require_columns(budget_raw, validate.BUDGET_REQUIRED_COLUMNS, budget_path.name)

    actuals_valid, actuals_rejected = validate.validate_actuals(transform.standardize_actuals(actuals_raw))
    budget_valid, budget_rejected = validate.validate_budget(transform.standardize_budget(budget_raw))

    rejects = pd.concat([
        actuals_rejected.assign(source=actuals_path.name),
        budget_rejected.assign(source=budget_path.name),
    ], ignore_index=True)
    rejects_path.parent.mkdir(parents=True, exist_ok=True)
    rejects.to_csv(rejects_path, index=False)
    logger.info("Rejected %s rows (see %s)", len(rejects), rejects_path)

    tables = transform.build_warehouse_tables(actuals_valid, budget_valid)

    engine = create_engine(database_url)
    try:
        schema_files = [sql_dir / "01_schema.sql", sql_dir / "02_views.sql"]
        row_counts = load.load_warehouse(engine, tables, schema_files)
    finally:
        engine.dispose()

    summary = {
        "actual_rows_read": len(actuals_raw),
        "budget_rows_read": len(budget_raw),
        "actual_rows_rejected": len(actuals_rejected),
        "budget_rows_rejected": len(budget_rejected),
        "rejection_reasons": rejects["rejection_reason"].value_counts().to_dict() if len(rejects) else {},
        "loaded_row_counts": row_counts,
        "actual_total_loaded": round(float(actuals_valid["amount"].sum()), 2),
        "budget_total_loaded": round(float(budget_valid["budget_amount"].sum()), 2),
    }
    logger.info("Load complete: %s", row_counts)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the financial ETL pipeline.")
    parser.add_argument("--regenerate-data", action="store_true",
                        help="Regenerate the synthetic raw extracts before loading.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.regenerate_data:
        generate_data.write_raw_extracts()
    summary = run_pipeline(config.get_database_url())
    for key, value in summary.items():
        logger.info("%s: %s", key, value)


if __name__ == "__main__":
    main()
