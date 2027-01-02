"""Build a temporary copy of the Power BI project that reads CSV exports of the warehouse.

    python scripts/offline_preview.py C:/temp/preview [--port 5432] [--user postgres]

Use it to check the model, DAX measures and visuals without typing database credentials into
Power BI. The committed project is not changed. Open the copied .pbip and select Refresh.
It does not test the Power BI to PostgreSQL connection itself.
"""
from __future__ import annotations

import argparse
import csv
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pg_admin  # noqa: E402
from deploy_local import DATABASE  # noqa: E402

M_TYPES = {"int64": "Int64.Type", "dateTime": "type date", "decimal": "Currency.Type",
           "double": "type number", "string": "type text"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("outdir", type=Path)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--user", default="postgres")
    args = parser.parse_args()
    out = args.outdir.resolve()
    if out.exists() or ROOT in out.parents:
        raise SystemExit("Choose a new folder outside the repository.")

    password = pg_admin.read_password("PGADMINPASSWORD", f"Password for PostgreSQL user '{args.user}'")
    conn = pg_admin.connect(args.host, args.port, args.user, password, DATABASE)
    shutil.copytree(ROOT / "powerbi", out, ignore=shutil.ignore_patterns("*.py", "__pycache__", ".pbi"))
    (out / "data").mkdir()
    for table in sorted(out.glob("*.SemanticModel/definition/tables/*.tmdl")):
        text = table.read_text(encoding="utf-8")
        source = re.search(r'Schema ?= ?"(\w+)", ?Item ?= ?"(\w+)"', text)
        if not source:
            continue  # the measures table has no database source
        schema, item = source.groups()
        target = out / "data" / f"{item}.csv"
        with conn.cursor() as cur, target.open("w", encoding="utf-8", newline="") as handle:
            cur.copy_expert(f'COPY (SELECT * FROM "{schema}"."{item}") TO STDOUT WITH (FORMAT csv, HEADER)', handle)
        columns = re.findall(r"dataType: (\w+)(?:(?!\n\tcolumn ).)*?sourceColumn: (\w+)", text, re.S)
        types = ", ".join('{"' + name + '", ' + M_TYPES[kind] + "}" for kind, name in columns)
        block = "\n".join([
            "\t\tsource =",
            "\t\t\tlet",
            f'\t\t\t\tSource = Csv.Document(File.Contents("{target}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            "\t\t\t\tHeaders = Table.PromoteHeaders(Source),",
            f'\t\t\t\tData = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")',
            "\t\t\tin",
            "\t\t\t\tData",
        ]) + "\n"
        table.write_text(text[:text.index("\t\tsource =")] + block, encoding="utf-8", newline="\n")
        print(f"{item}: exported")
    conn.close()
    print(f"Open {next(out.glob('*.pbip'))} in Power BI Desktop, then Refresh.")


if __name__ == "__main__":
    main()
