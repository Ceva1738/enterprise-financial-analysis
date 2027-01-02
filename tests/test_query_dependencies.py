"""Enforce the small, independent Power Query import graph used by this project."""
import re
from pathlib import Path

DEFINITION = Path(__file__).resolve().parents[1] / "powerbi" / "FinancialPerformance.SemanticModel" / "definition"
SOURCES = {
    "dimDate": "dim_date",
    "dimAccount": "dim_account",
    "dimCostCenter": "dim_cost_center",
    "dimRegion": "dim_region",
    "factActuals": "fact_actuals",
    "factBudget": "fact_budget",
}


def test_parameters_have_no_query_dependencies():
    text = (DEFINITION / "expressions.tmdl").read_text(encoding="utf-8")
    # The parameter values must be literals, never a reference back to a partition.
    definitions = re.findall(r"^expression (.+?)(?=^expression |\Z)", text, re.M | re.S)
    assert len(definitions) == 2
    for param in ("ServerName", "DatabaseName"):
        expr = next(d for d in definitions if d.startswith(param + " "))
        assert re.fullmatch(
            rf'{param}\s*=\s*"[^"]+"\s+meta\s*\[IsParameterQuery=true, Type="Text", '
            r'IsParameterQueryRequired=true\]\s*(?:lineageTag: [0-9a-f-]+)?\s*', expr
        ), param


def test_imports_have_no_query_dependencies():
    # Match the complete step sequence. Extra steps or changed inputs can introduce
    # direct, indirect or local cycles even when a valid navigation step is present.
    paths = {p.stem: p for p in (DEFINITION / "tables").glob("*.tmdl")}
    assert set(paths) == set(SOURCES) | {"_Measures"}
    for table, path in paths.items():
        text = path.read_text(encoding="utf-8")
        assert f"table {table}\n" in text
        assert text.count("\tpartition ") == 1
        partition = text.split("\tpartition ")[1]
        header, source = partition.split("source =", 1)
        assert header.split() == [table, "=", "m", "mode:", "import"]
        steps = " ".join(source.split())
        if table == "_Measures":
            assert steps == "let Source = #table(type table [Placeholder = text], {}) in Source"
            continue
        assert steps == (
            "let Source = PostgreSQL.Database(ServerName, DatabaseName), "
            f'Data = Source{{[Schema = "public", Item = "{SOURCES[table]}"]}}[Data] in Data'
        ), table
