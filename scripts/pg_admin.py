"""Small PostgreSQL administration helpers shared by the deployment scripts.

Safety rules built in here:
- Only databases named in the caller's allow-list are ever created or connected to.
  The server's `postgres` maintenance database is used to create them. Other databases
  (for example an existing data_analytics) are never opened.
- Nothing is dropped.
- Passwords come from a hidden prompt or an environment variable and are never printed.
  New role passwords are hashed (SCRAM) on the client before they are sent.
"""
from __future__ import annotations

import getpass
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import encrypt_password


class DeploymentError(RuntimeError):
    """A problem the person running the script can act on."""


def read_password(env_name: str, prompt: str) -> str:
    value = os.environ.get(env_name)
    if value:
        return value
    if not sys.stdin.isatty():
        raise DeploymentError(f"Set {env_name} or run the script in an interactive terminal.")
    value = getpass.getpass(prompt + ": ")
    if not value:
        raise DeploymentError("A password is required.")
    return value


def connect(host: str, port: int, user: str, password: str, database: str):
    try:
        return psycopg2.connect(host=host, port=port, user=user, password=password,
                                dbname=database, connect_timeout=10)
    except psycopg2.OperationalError as exc:
        text = str(exc)
        if "password authentication failed" in text:
            raise DeploymentError(f"Wrong password for PostgreSQL user '{user}'.") from None
        if "does not exist" in text:
            raise DeploymentError(f"Database or role missing: '{database}' / '{user}'.") from None
        raise DeploymentError(f"Cannot reach PostgreSQL at {host}:{port}. Is the service running?") from None


def list_databases(admin) -> list[str]:
    with admin.cursor() as cur:
        cur.execute("SELECT datname FROM pg_database WHERE NOT datistemplate ORDER BY 1")
        names = [row[0] for row in cur.fetchall()]
    admin.rollback()
    return names


def role_exists(admin, role: str) -> bool:
    with admin.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
        found = cur.fetchone() is not None
    admin.rollback()
    return found


def ensure_role(admin, role: str, password: str, reset: bool = False) -> str:
    """Create a least-privilege login role. An existing password is kept unless reset is set."""
    existed = role_exists(admin, role)
    if existed and not reset:
        return "exists"
    verifier = encrypt_password(password, role, admin, "scram-sha-256")
    verb = "ALTER ROLE {} PASSWORD {}" if existed else \
        "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD {}"
    with admin.cursor() as cur:
        cur.execute(sql.SQL(verb).format(sql.Identifier(role), sql.Literal(verifier)))
    admin.commit()
    return "password reset" if existed else "created"


def ensure_database(admin, name: str, allowed: tuple[str, ...], owner: str | None = None) -> str:
    if name not in allowed:
        raise DeploymentError(f"Refusing to create unexpected database '{name}'.")
    if name in list_databases(admin):
        return "exists"
    statement = sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name))
    if owner:
        statement += sql.SQL(" OWNER {}").format(sql.Identifier(owner))
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(statement)
    finally:
        admin.autocommit = False
    return "created"


def scalar(conn, query: str):
    with conn.cursor() as cur:
        cur.execute(query)
        return cur.fetchone()[0]


class Report:
    """Collects named checks and writes them to logs/deployment_report.json."""

    def __init__(self, project: str, root: Path):
        self.path = root / "logs" / "deployment_report.json"
        self.data = {"project": project, "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "checks": [], "result": "incomplete"}

    def check(self, name: str, passed: bool, detail: str = "") -> None:
        self.data["checks"].append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))

    def finish(self, error: str = "") -> int:
        failed = [c for c in self.data["checks"] if not c["passed"]]
        self.data["result"] = "failed" if failed or error else "passed"
        if error:
            self.data["error"] = error
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        print(f"\n{self.data['result'].upper()}: {len(self.data['checks']) - len(failed)}"
              f"/{len(self.data['checks'])} checks passed. Report: {self.path}")
        return 0 if self.data["result"] == "passed" else 1
