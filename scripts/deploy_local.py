"""Deploy and verify the finance warehouse on a local PostgreSQL server.

    python scripts/deploy_local.py                 # deploy, load, grant, verify, test
    python scripts/deploy_local.py --verify-only   # re-check an existing deployment

You are prompted for the PostgreSQL administrator password, a password for the ETL user
(finance_user, as in .env.example) and one for the read-only Power BI user. None is stored
or printed. Safe to run again: the pipeline replaces its own tables in one transaction.
"""
from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pg_admin  # noqa: E402

DATABASE = "finance_portfolio"
TEST_DATABASE = "finance_portfolio_test"
ALLOWED = (DATABASE, TEST_DATABASE)
OWNER = "finance_user"
READER = "finance_powerbi_reader"
FACT_KEYS = "date_key, cost_center_key, region_key, account_key"
DIMENSIONS = (("dim_date", "date_key"), ("dim_cost_center", "cost_center_key"),
              ("dim_region", "region_key"), ("dim_account", "account_key"))
MODEL_TABLES = tuple(name for name, _ in DIMENSIONS) + ("fact_actuals", "fact_budget")


def database_url(args, password: str, database: str) -> str:
    from sqlalchemy import URL
    url = URL.create("postgresql+psycopg2", username=OWNER, password=password,
                     host=args.host, port=args.port, database=database)
    return url.render_as_string(hide_password=False)


def load(args, password: str, database: str) -> dict:
    from pipeline import run_pipeline
    with tempfile.TemporaryDirectory() as scratch:  # leave the committed rejects file alone
        summary = run_pipeline.run_pipeline(database_url(args, password, database),
                                            rejects_path=Path(scratch) / "rejected.csv")
    owner = pg_admin.connect(args.host, args.port, OWNER, password, database)
    try:
        with owner, owner.cursor() as cur:
            cur.execute((ROOT / "sql" / "04_grant_powerbi_reader.sql").read_text(encoding="utf-8"))
    finally:
        owner.close()
    return summary


def source_totals() -> dict:
    import pandas as pd
    from pipeline import config, transform, validate
    actuals, _ = validate.validate_actuals(transform.standardize_actuals(pd.read_csv(config.ACTUALS_FILE, dtype=str)))
    budget, _ = validate.validate_budget(transform.standardize_budget(pd.read_csv(config.BUDGET_FILE, dtype=str)))
    cents = lambda s: sum((Decimal(f"{v:.2f}") for v in s), Decimal("0"))
    return {"fact_actuals": (len(actuals), "amount", cents(actuals["amount"])),
            "fact_budget": (len(budget), "budget_amount", cents(budget["budget_amount"]))}


def verify(args, password: str, report: pg_admin.Report, reader_password: str | None) -> None:
    expected = source_totals()
    conn = pg_admin.connect(args.host, args.port, OWNER, password, DATABASE)
    try:
        value = lambda q: pg_admin.scalar(conn, q)
        for fact, (rows, column, total) in expected.items():
            loaded_rows = value(f"SELECT COUNT(*) FROM {fact}")
            report.check(f"{fact} row count matches source", loaded_rows == rows, f"{loaded_rows:,} rows")
            loaded = value(f"SELECT SUM({column}) FROM {fact}")
            report.check(f"{fact} total reconciles to source CSV", loaded == total, f"{loaded:,}")
            dup = value(f"SELECT COUNT(*) - COUNT(DISTINCT ({FACT_KEYS})) FROM {fact}")
            report.check(f"{fact} grain is unique", dup == 0, f"{dup} duplicates")
            for dim, key in DIMENSIONS:
                orphans = value(f"SELECT COUNT(*) FROM {fact} f LEFT JOIN {dim} d USING ({key}) WHERE d.{key} IS NULL")
                report.check(f"{fact} has no orphan keys to {dim}", orphans == 0, f"{orphans} orphans")
        view = value("SELECT SUM(actual_amount) FROM vw_budget_vs_actual")
        report.check("Budget-vs-actual view keeps all actuals", view == expected["fact_actuals"][2], f"{view:,}")
        for table in MODEL_TABLES:
            ok = value(f"SELECT has_table_privilege('{READER}', '{table}', 'SELECT') "
                       f"AND NOT has_table_privilege('{READER}', '{table}', 'INSERT,UPDATE,DELETE')")
            report.check(f"{READER} is read-only on {table}", ok)
    finally:
        conn.close()
    if reader_password:
        reader = pg_admin.connect(args.host, args.port, READER, reader_password, DATABASE)
        try:
            count = pg_admin.scalar(reader, "SELECT COUNT(*) FROM fact_actuals")
            report.check("Power BI user can sign in and read", count == expected["fact_actuals"][0], f"{count:,} rows")
        finally:
            reader.close()


def run_tests(args, password: str, report: pg_admin.Report) -> None:
    env = dict(os.environ, DATABASE_URL=database_url(args, password, TEST_DATABASE))
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                          cwd=ROOT, env=env, capture_output=True, text=True)
    lines = done.stdout.strip().splitlines()
    summary = lines[-1] if lines else "no output"
    if done.returncode:
        print(done.stdout[-3000:])
    report.check("Unit and integration tests", done.returncode == 0 and "skipped" not in summary, summary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--admin-user", default="postgres")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--reset-passwords", action="store_true",
                        help="Set new passwords for the ETL and Power BI users.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)

    report = pg_admin.Report("enterprise-financial-analysis", ROOT)
    try:
        password = pg_admin.read_password("PGADMINPASSWORD", f"Password for PostgreSQL user '{args.admin_user}'")
        admin = pg_admin.connect(args.host, args.port, args.admin_user, password, "postgres")
        try:
            before = pg_admin.list_databases(admin)
            new = args.reset_passwords or not pg_admin.role_exists(admin, OWNER)
            owner_password = pg_admin.read_password(
                "FINANCE_DB_PASSWORD", f"{'Choose a' if new else 'Enter the'} password for the ETL user '{OWNER}'")
            reader_password = os.environ.get("POWERBI_READER_PASSWORD")
            if not args.verify_only:
                print(f"{OWNER}: {pg_admin.ensure_role(admin, OWNER, owner_password, args.reset_passwords)}")
                if args.reset_passwords or not pg_admin.role_exists(admin, READER):
                    reader_password = pg_admin.read_password(
                        "POWERBI_READER_PASSWORD", f"Choose a password for the Power BI user '{READER}'")
                    print(f"{READER}: {pg_admin.ensure_role(admin, READER, reader_password, args.reset_passwords)}")
                for name in ALLOWED:
                    print(f"{name}: {pg_admin.ensure_database(admin, name, ALLOWED, owner=OWNER)}")
            after = pg_admin.list_databases(admin)
        finally:
            admin.close()
        report.check("Existing databases preserved", set(before) <= set(after), ", ".join(after))

        if not args.verify_only:
            load(args, owner_password, DATABASE)
        verify(args, owner_password, report, reader_password)
        if not (args.verify_only or args.skip_tests):
            run_tests(args, owner_password, report)
    except pg_admin.DeploymentError as exc:
        print(f"ERROR: {exc}")
        return report.finish(str(exc))
    except Exception as exc:  # keep secrets and SQL parameters out of the output
        print(f"ERROR: unexpected {type(exc).__name__}")
        return report.finish(type(exc).__name__)
    return report.finish()


if __name__ == "__main__":
    raise SystemExit(main())
