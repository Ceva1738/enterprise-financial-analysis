"""Generate the Power BI Project (PBIP) source files for the financial performance report.

Why generate the files?
    A PBIP project is plain text: TMDL for the semantic model and PBIR (JSON) for the
    report. Writing it from one script keeps the DAX measures, relationships, and page
    layouts in one reviewable place under version control. Re-running the script
    overwrites the generated files, so edit this script, not the generated JSON/TMDL,
    unless you plan to keep the change.

Usage (from the repository root):
    python powerbi/build_pbip.py

Output (written next to this script):
    FinancialPerformance.pbip
    FinancialPerformance.SemanticModel/   TMDL tables, relationships, DAX measures, Power Query
    FinancialPerformance.Report/          PBIR pages, visuals, and theme

The result has been opened, refreshed and checked in Power BI Desktop. See docs/verification_report.md.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

OUT = Path(__file__).resolve().parent
PROJECT = "FinancialPerformance"
MODEL_DIR = OUT / f"{PROJECT}.SemanticModel"
REPORT_DIR = OUT / f"{PROJECT}.Report"
NAMESPACE = uuid.UUID("6f1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")

SCHEMA_BASE = "https://developer.microsoft.com/json-schemas/fabric"
THEME_FILE = "FinancialPerformanceTheme.json"

# ---------------------------------------------------------------------------
# Number formats (consistent across all measures)
# ---------------------------------------------------------------------------
# Scaling commas must sit immediately before the decimal point; after the decimals Power BI
# prints them literally and does not scale.
FMT_CURRENCY_M = '$#,0,,.0"M";($#,0,,.0"M");$0.0"M"'  # millions, negatives in parentheses
FMT_CURRENCY_K = '$#,0,.0"K";($#,0,.0"K");$0.0"K"'  # thousands, for small variances
FMT_PERCENT = "0.0%;(0.0%);0.0%"

# ---------------------------------------------------------------------------
# Business-facing names. PostgreSQL keeps snake_case (Power Query items and
# sourceColumn); only what report users see is renamed. Hidden columns keep
# their database names.
# ---------------------------------------------------------------------------
TABLE_NAMES = {
    "dim_date": "dimDate", "dim_cost_center": "dimCostCenter", "dim_account": "dimAccount",
    "dim_region": "dimRegion", "fact_actuals": "factActuals", "fact_budget": "factBudget",
}
COLUMN_NAMES = {
    ("dim_date", "full_date"): "Month Ending", ("dim_date", "fiscal_year"): "Fiscal Year",
    ("dim_date", "month_name"): "Month", ("dim_date", "fiscal_quarter"): "Fiscal Quarter",
    ("dim_cost_center", "cost_center_code"): "Cost Center Code",
    ("dim_cost_center", "cost_center_name"): "Cost Center",
    ("dim_cost_center", "department"): "Department",
    ("dim_cost_center", "business_unit"): "Business Unit",
    ("dim_account", "account_name"): "Account",
    ("dim_account", "account_category"): "Account Category",
    ("dim_region", "region_name"): "Region",
}
PAGE_SUBTITLE = "Synthetic portfolio data  |  Fictional organization  |  US dollars"
DEFAULT_YEAR = 2025  # latest complete fiscal year; YoY and YTD need a single year


def table_name(table: str) -> str:
    return TABLE_NAMES.get(table, table)


def column_name(table: str, column: str) -> str:
    return COLUMN_NAMES.get((table, column), column)


def tmdl_name(name: str) -> str:
    return name if name.replace("_", "").isalnum() else f"'{name}'"


def model_dax(expression: str) -> str:
    """Rewrite snake_case table and column references to the model's business names."""
    def replace(match: re.Match) -> str:
        table, column = match.group(1), match.group(2)
        reference = f"'{table_name(table)}'"
        return reference + (f"[{column_name(table, column)}]" if column else "")
    return re.sub(r"\b((?:dim|fact)_[a-z_]+)(?:\[(\w+)\])?", replace, expression)

# ---------------------------------------------------------------------------
# Semantic model: tables and the Power Query source for each (PostgreSQL views/tables)
# Each column is (name, dataType, formatString or None, hidden, sortByColumn or None)
# ---------------------------------------------------------------------------
TABLES: dict[str, dict] = {
    "dim_date": {
        "data_category": "Time",
        "columns": [
            ("date_key", "int64", None, True, None),
            ("full_date", "dateTime", "MMM yyyy", False, None),
            ("fiscal_year", "int64", "0", False, None),
            ("fiscal_period", "int64", "0", True, None),
            ("month_name", "string", None, False, "fiscal_period"),
            ("fiscal_quarter", "int64", "0", False, None),
        ],
    },
    "dim_cost_center": {
        "columns": [
            ("cost_center_key", "int64", None, True, None),
            ("cost_center_code", "string", None, False, None),
            ("cost_center_name", "string", None, False, None),
            ("department", "string", None, False, None),
            ("business_unit", "string", None, False, None),
        ],
    },
    "dim_account": {
        "columns": [
            ("account_key", "int64", None, True, None),
            ("account_name", "string", None, False, None),
            ("account_category", "string", None, False, None),
        ],
    },
    "dim_region": {
        "columns": [
            ("region_key", "int64", None, True, None),
            ("region_name", "string", None, False, None),
        ],
    },
    "fact_actuals": {
        "columns": [
            ("date_key", "int64", None, True, None),
            ("cost_center_key", "int64", None, True, None),
            ("region_key", "int64", None, True, None),
            ("account_key", "int64", None, True, None),
            ("amount", "decimal", FMT_CURRENCY_M, True, None),
        ],
    },
    "fact_budget": {
        "columns": [
            ("date_key", "int64", None, True, None),
            ("cost_center_key", "int64", None, True, None),
            ("region_key", "int64", None, True, None),
            ("account_key", "int64", None, True, None),
            ("budget_amount", "decimal", FMT_CURRENCY_M, True, None),
        ],
    },
}

# Source name in the database for each Power Query table (schema public).
SOURCE_ITEM = {name: name for name in TABLES}

RELATIONSHIPS = [
    ("fact_actuals", "date_key", "dim_date", "date_key"),
    ("fact_actuals", "cost_center_key", "dim_cost_center", "cost_center_key"),
    ("fact_actuals", "region_key", "dim_region", "region_key"),
    ("fact_actuals", "account_key", "dim_account", "account_key"),
    ("fact_budget", "date_key", "dim_date", "date_key"),
    ("fact_budget", "cost_center_key", "dim_cost_center", "cost_center_key"),
    ("fact_budget", "region_key", "dim_region", "region_key"),
    ("fact_budget", "account_key", "dim_account", "account_key"),
]

# ---------------------------------------------------------------------------
# DAX measures. Sign convention: favorable variance is positive.
# (name, expression, format, display folder, description)
# ---------------------------------------------------------------------------
REVENUE_FILTER = 'dim_account[account_category] = "Revenue"'
COGS_FILTER = 'dim_account[account_category] = "Cost of Goods Sold"'
OPEX_FILTER = 'dim_account[account_category] = "Operating Expense"'

CARD_LABELS = {"Revenue YoY Growth %": "Revenue YoY Card", "Expense YoY Growth %": "Expense YoY Card"}
MEASURES = [
    ("Total Revenue", f"CALCULATE(SUM(fact_actuals[amount]), KEEPFILTERS({REVENUE_FILTER}))",
     FMT_CURRENCY_M, "Profitability", "Actual revenue for the current filter context."),
    ("Cost of Goods Sold", f"CALCULATE(SUM(fact_actuals[amount]), KEEPFILTERS({COGS_FILTER}))",
     FMT_CURRENCY_M, "Profitability", "Actual cost of goods sold (materials and direct labor)."),
    ("Operating Expenses", f"CALCULATE(SUM(fact_actuals[amount]), KEEPFILTERS({OPEX_FILTER}))",
     FMT_CURRENCY_M, "Profitability", "Actual operating expenses (salaries, marketing, software, facilities, travel)."),
    ("Total Expenses", "[Cost of Goods Sold] + [Operating Expenses]",
     FMT_CURRENCY_M, "Profitability", "Actual expenditure: cost of goods sold plus operating expenses. Used as the actual side of budget comparisons."),
    ("Gross Profit", "[Total Revenue] - [Cost of Goods Sold]",
     FMT_CURRENCY_M, "Profitability", "Revenue minus cost of goods sold."),
    ("Operating Profit", "[Gross Profit] - [Operating Expenses]",
     FMT_CURRENCY_M, "Profitability", "Gross profit minus operating expenses. Corporate cost centers carry no revenue, so they reduce company-wide operating profit."),
    ("Gross Margin %", "DIVIDE([Gross Profit], [Total Revenue])",
     FMT_PERCENT, "Profitability", "Gross profit as a share of revenue. Blank when there is no revenue."),
    ("Operating Margin %", "DIVIDE([Operating Profit], [Total Revenue])",
     FMT_PERCENT, "Profitability", "Operating profit as a share of revenue. Blank when there is no revenue."),
    ("Revenue Budget", 'CALCULATE(SUM(fact_budget[budget_amount]), KEEPFILTERS(dim_account[account_category] = "Revenue"))',
     FMT_CURRENCY_M, "Budget", "Budgeted revenue for the current filter context."),
    ("Expense Budget", 'CALCULATE(SUM(fact_budget[budget_amount]), KEEPFILTERS(dim_account[account_category] <> "Revenue"))',
     FMT_CURRENCY_M, "Budget", "Budgeted cost of goods sold plus operating expenses."),
    ("Expense Budget Variance", "[Expense Budget] - [Total Expenses]",
     FMT_CURRENCY_K, "Budget", "Budget minus actual expenditure. Positive is favorable (spent less than planned)."),
    ("Expense Budget Variance %", "DIVIDE([Expense Budget Variance], [Expense Budget])",
     FMT_PERCENT, "Budget", "Expense budget variance as a share of the expense budget. Positive is favorable."),
    ("Budget Utilization %", "DIVIDE([Total Expenses], [Expense Budget])",
     FMT_PERCENT, "Budget", "Actual expenditure as a share of the expense budget. Above 100% means over budget."),
    ("Revenue Attainment %", "DIVIDE([Total Revenue], [Revenue Budget])",
     FMT_PERCENT, "Budget", "Actual revenue as a share of the revenue budget. Above 100% means the target was met."),
    ("Revenue YTD", (
        "VAR CurrentYear = SELECTEDVALUE(dim_date[fiscal_year]) VAR LatestPeriod = MAX(dim_date[fiscal_period]) "
        "RETURN IF(HASONEVALUE(dim_date[fiscal_year]), "
        "CALCULATE([Total Revenue], REMOVEFILTERS(dim_date), dim_date[fiscal_year] = CurrentYear, "
        "dim_date[fiscal_period] <= LatestPeriod))"),
     FMT_CURRENCY_M, "Time Intelligence", "Revenue from the start of the fiscal year to the latest selected month. Requires a single fiscal year in context."),
    ("Prior Year Revenue", (
        "VAR PriorYear = MAX(dim_date[fiscal_year]) - 1 VAR SelectedPeriods = VALUES(dim_date[fiscal_period]) "
        "RETURN IF(HASONEVALUE(dim_date[fiscal_year]), "
        "CALCULATE([Total Revenue], REMOVEFILTERS(dim_date), dim_date[fiscal_year] = PriorYear, SelectedPeriods))"),
     FMT_CURRENCY_M, "Time Intelligence", "Revenue for the same period in the previous fiscal year. Blank unless a single fiscal year is in context."),
    ("Revenue YoY Growth %", "DIVIDE([Total Revenue] - [Prior Year Revenue], [Prior Year Revenue])",
     FMT_PERCENT, "Time Intelligence", "Year-over-year revenue growth against the prior fiscal year."),
    ("Prior Year Expenses", (
        "VAR PriorYear = MAX(dim_date[fiscal_year]) - 1 VAR SelectedPeriods = VALUES(dim_date[fiscal_period]) "
        "RETURN IF(HASONEVALUE(dim_date[fiscal_year]), "
        "CALCULATE([Total Expenses], REMOVEFILTERS(dim_date), dim_date[fiscal_year] = PriorYear, SelectedPeriods))"),
     FMT_CURRENCY_M, "Time Intelligence", "Total expenses for the same period in the previous fiscal year."),
    ("Expense YoY Growth %", "DIVIDE([Total Expenses] - [Prior Year Expenses], [Prior Year Expenses])",
     FMT_PERCENT, "Time Intelligence", "Year-over-year expense growth against the prior fiscal year. Positive means spending rose."),
    ("Revenue Contribution %", "DIVIDE([Total Revenue], CALCULATE([Total Revenue], REMOVEFILTERS(dim_cost_center)))",
     FMT_PERCENT, "Contribution", "Share of company revenue for the current business unit or department."),
]

# ---------------------------------------------------------------------------
# Report pages. Canvas is 1280 x 720. Visual field references use
# (table, column) for columns or "measure:<name>" for measures.
# ---------------------------------------------------------------------------
M = "measure:"

SLICER_YEAR = ("dim_date", "fiscal_year")
SLICER_REGION = ("dim_region", "region_name")
SLICER_DEPARTMENT = ("dim_cost_center", "department")
SLICER_BU = ("dim_cost_center", "business_unit")

PAGES = [
    {
        "name": "ExecutiveOverview",
        "display": "Executive Overview",
        "visuals": [
            {"type": "textbox", "title": "Executive Financial Overview", "pos": (24, 8, 796, 68),
             "text": True},
            {"type": "slicer", "pos": (828, 8, 208, 68), "fields": [SLICER_YEAR]},
            {"type": "slicer", "pos": (1048, 8, 208, 68), "fields": [SLICER_REGION]},
            {"type": "card", "title": "Total Revenue", "pos": (24, 88, 200, 96), "fields": [M + "Total Revenue"]},
            {"type": "card", "title": "Revenue YoY Growth %", "pos": (236, 88, 200, 96), "fields": [M + "Revenue YoY Growth %"]},
            {"type": "card", "title": "Total Expenses", "pos": (448, 88, 200, 96), "fields": [M + "Total Expenses"]},
            {"type": "card", "title": "Operating Profit", "pos": (660, 88, 200, 96), "fields": [M + "Operating Profit"]},
            {"type": "card", "title": "Gross Margin %", "pos": (872, 88, 184, 96), "fields": [M + "Gross Margin %"]},
            {"type": "card", "title": "Operating Margin %", "pos": (1068, 88, 188, 96), "fields": [M + "Operating Margin %"]},
            {"type": "lineChart", "title": "Monthly revenue and total expenses", "pos": (24, 196, 760, 500),
             "roles": {"Category": [("dim_date", "full_date")],
                       "Y": [M + "Total Revenue", M + "Total Expenses"]}},
            {"type": "clusteredColumnChart", "title": "Revenue and operating profit by business unit",
             "pos": (796, 196, 460, 500),
             "roles": {"Category": [("dim_cost_center", "business_unit")],
                       "Y": [M + "Total Revenue", M + "Operating Profit"]}},
        ],
    },
    {
        "name": "BudgetVariance",
        "display": "Budget & Variance",
        "visuals": [
            {"type": "textbox", "title": "Budget & Variance Analysis", "pos": (24, 8, 796, 68), "text": True},
            {"type": "slicer", "pos": (828, 8, 208, 68), "fields": [SLICER_YEAR]},
            {"type": "slicer", "pos": (1048, 8, 208, 68), "fields": [SLICER_DEPARTMENT]},
            {"type": "card", "title": "Expense Budget", "pos": (24, 88, 232, 96), "fields": [M + "Expense Budget"]},
            {"type": "card", "title": "Actual Expenditure", "pos": (268, 88, 232, 96), "fields": [M + "Total Expenses"]},
            {"type": "card", "title": "Budget Variance (favorable +)", "pos": (512, 88, 232, 96), "fields": [M + "Expense Budget Variance"]},
            {"type": "card", "title": "Budget Variance %", "pos": (756, 88, 232, 96), "fields": [M + "Expense Budget Variance %"]},
            {"type": "card", "title": "Budget Utilization %", "pos": (1000, 88, 256, 96), "fields": [M + "Budget Utilization %"]},
            {"type": "clusteredBarChart", "title": "Expense budget vs actual by department", "pos": (24, 196, 610, 226),
             "roles": {"Category": [("dim_cost_center", "department")],
                       "Y": [M + "Expense Budget", M + "Total Expenses"]}},
            {"type": "waterfallChart", "title": "Expense variance walk by department (favorable +)", "pos": (646, 196, 610, 226),
             "roles": {"Category": [("dim_cost_center", "department")],
                       "Y": [M + "Expense Budget Variance"]}},
            {"type": "lineChart", "title": "Monthly expense budget vs actual", "pos": (24, 434, 528, 262),
             "roles": {"Category": [("dim_date", "full_date")],
                       "Y": [M + "Expense Budget", M + "Total Expenses"]}},
            {"type": "tableEx", "title": "Cost center budget performance", "pos": (564, 434, 692, 262),
             "roles": {"Values": [("dim_cost_center", "cost_center_name"), M + "Expense Budget",
                                  M + "Total Expenses", M + "Expense Budget Variance",
                                  M + "Budget Utilization %"]}},
        ],
    },
    {
        "name": "RevenueProfitability",
        "display": "Revenue & Profitability",
        "visuals": [
            {"type": "textbox", "title": "Revenue & Profitability Analysis", "pos": (24, 8, 796, 68), "text": True},
            {"type": "slicer", "pos": (828, 8, 208, 68), "fields": [SLICER_YEAR]},
            {"type": "slicer", "pos": (1048, 8, 208, 68), "fields": [SLICER_BU]},
            {"type": "card", "title": "Total Revenue", "pos": (24, 88, 300, 96), "fields": [M + "Total Revenue"]},
            {"type": "card", "title": "Gross Profit", "pos": (336, 88, 300, 96), "fields": [M + "Gross Profit"]},
            {"type": "card", "title": "Operating Profit", "pos": (648, 88, 300, 96), "fields": [M + "Operating Profit"]},
            {"type": "card", "title": "Revenue Attainment %", "pos": (960, 88, 296, 96), "fields": [M + "Revenue Attainment %"]},
            {"type": "clusteredBarChart", "title": "Revenue by business unit", "pos": (24, 196, 440, 302),
             "roles": {"Category": [("dim_cost_center", "business_unit")], "Y": [M + "Total Revenue"]}},
            {"type": "donutChart", "title": "Revenue share by region", "pos": (476, 196, 364, 302),
             "roles": {"Category": [("dim_region", "region_name")], "Y": [M + "Total Revenue"]}},
            {"type": "lineChart", "title": "Monthly gross and operating profit", "pos": (852, 196, 404, 302),
             "roles": {"Category": [("dim_date", "full_date")],
                       "Y": [M + "Gross Profit", M + "Operating Profit"]}},
            {"type": "tableEx", "title": "Business unit profitability", "pos": (24, 510, 1232, 186),
             "roles": {"Values": [("dim_cost_center", "business_unit"), M + "Total Revenue",
                                  M + "Gross Margin %", M + "Operating Profit",
                                  M + "Operating Margin %", M + "Revenue Contribution %",
                                  M + "Revenue YoY Growth %"]}},
        ],
    },
    {
        "name": "ExpenseCostCenter",
        "display": "Expense & Cost Center",
        "visuals": [
            {"type": "textbox", "title": "Expense & Cost Center Analysis", "pos": (24, 8, 796, 68), "text": True},
            {"type": "slicer", "pos": (828, 8, 208, 68), "fields": [SLICER_YEAR]},
            {"type": "slicer", "pos": (1048, 8, 208, 68), "fields": [SLICER_BU]},
            {"type": "card", "title": "Total Expenses", "pos": (24, 88, 300, 96), "fields": [M + "Total Expenses"]},
            {"type": "card", "title": "Expense YoY Growth %", "pos": (336, 88, 300, 96), "fields": [M + "Expense YoY Growth %"]},
            {"type": "card", "title": "Operating Expenses", "pos": (648, 88, 300, 96), "fields": [M + "Operating Expenses"]},
            {"type": "card", "title": "Budget Utilization %", "pos": (960, 88, 296, 96), "fields": [M + "Budget Utilization %"]},
            {"type": "clusteredBarChart", "title": "Operating expenses by account", "pos": (24, 196, 480, 214),
             "roles": {"Category": [("dim_account", "account_name")], "Y": [M + "Operating Expenses"]}},
            {"type": "clusteredBarChart", "title": "Total expenses by department", "pos": (516, 196, 440, 214),
             "roles": {"Category": [("dim_cost_center", "department")], "Y": [M + "Total Expenses"]}},
            {"type": "lineChart", "title": "Monthly total expenses", "pos": (968, 196, 288, 214),
             "roles": {"Category": [("dim_date", "full_date")], "Y": [M + "Total Expenses"]}},
            {"type": "tableEx", "title": "Cost center spending against budget", "pos": (24, 422, 1232, 274),
             "roles": {"Values": [("dim_cost_center", "cost_center_name"), M + "Total Expenses",
                                  M + "Expense Budget", M + "Expense Budget Variance",
                                  M + "Expense Budget Variance %", M + "Budget Utilization %"]}},
        ],
    },
]

# ---------------------------------------------------------------------------
# Theme: brand palette with semantic colors for favorable and unfavorable results.
# Text colors use Deep Teal and a darker slate (#4B5A6A) to meet WCAG AA on ivory.
# ---------------------------------------------------------------------------
THEME = {
    "name": "Financial Performance Theme",
    "dataColors": ["#14282D", "#E9B994", "#9BC7AD", "#64748B", "#2F4F57", "#C98F5E", "#5E8F78", "#A7B4C2"],
    "background": "#F8F7F2",
    "foreground": "#14282D",
    "tableAccent": "#14282D",
    "good": "#2E6B4F",
    "bad": "#9E3D2F",
    "neutral": "#4B5A6A",
    "maximum": "#14282D",
    "center": "#9BC7AD",
    "minimum": "#E9B994",
    "null": "#64748B",
    "textClasses": {
        "callout": {"fontSize": 28, "fontFace": "Segoe UI Semibold", "color": "#14282D"},
        "title": {"fontSize": 14, "fontFace": "Segoe UI Semibold", "color": "#14282D"},
        "header": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": "#14282D"},
        "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": "#4B5A6A"},
    },
    "visualStyles": {
        "*": {"*": {"background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                    "border": [{"show": True, "color": {"solid": {"color": "#E4DFD3"}}}]}}
    },
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def stable_id(label: str) -> str:
    """Deterministic GUID so re-running the script does not change the project identifiers."""
    return str(uuid.uuid5(NAMESPACE, label))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, data: dict) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def platform_file(kind: str, label: str) -> dict:
    return {
        "$schema": f"{SCHEMA_BASE}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": kind, "displayName": label},
        "config": {"version": "2.0", "logicalId": stable_id(f"{kind}:{label}")},
    }


def dax_quote_name(name: str) -> str:
    return f"'{name}'" if not name.replace("_", "").isalnum() else name


# ---------------------------------------------------------------------------
# Semantic model (TMDL)
# ---------------------------------------------------------------------------
def write_semantic_model() -> None:
    write_json(MODEL_DIR / ".platform", platform_file("SemanticModel", PROJECT))
    write_json(MODEL_DIR / "definition.pbism", {
        "$schema": f"{SCHEMA_BASE}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2",
        "settings": {},
    })
    definition = MODEL_DIR / "definition"

    write_text(definition / "database.tmdl",
               "database\n\tcompatibilityLevel: 1567\n")

    write_text(definition / "expressions.tmdl", "\n".join([
        'expression ServerName = "localhost" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        "\tlineageTag: " + stable_id("param:ServerName"),
        "",
        'expression DatabaseName = "finance_portfolio" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        "\tlineageTag: " + stable_id("param:DatabaseName"),
        "",
    ]))

    model_lines = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdiscourageImplicitMeasures",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        "\tannotation __PBI_TimeIntelligenceEnabled = 0",
        "",
    ]
    model_lines += [f"ref table {tmdl_name(table_name(name))}" for name in list(TABLES) + ["_Measures"]]
    model_lines += ["", "ref expression ServerName", "ref expression DatabaseName", ""]
    write_text(definition / "model.tmdl", "\n".join(model_lines))

    rel_lines: list[str] = []
    for from_table, from_col, to_table, to_col in RELATIONSHIPS:
        rel_lines += [
            f"relationship {from_table}_{to_table}_{from_col}",
            f"\tfromColumn: {tmdl_name(table_name(from_table))}.{tmdl_name(column_name(from_table, from_col))}",
            f"\ttoColumn: {tmdl_name(table_name(to_table))}.{tmdl_name(column_name(to_table, to_col))}",
            "",
        ]
    write_text(definition / "relationships.tmdl", "\n".join(rel_lines))

    tables_dir = definition / "tables"
    for name, spec in TABLES.items():
        write_text(tables_dir / f"{table_name(name)}.tmdl", table_tmdl(name, spec))
    write_text(tables_dir / "_Measures.tmdl", measures_tmdl())


def table_tmdl(name: str, spec: dict) -> str:
    lines = [f"table {tmdl_name(table_name(name))}"]
    if spec.get("data_category"):
        lines.append(f"\tdataCategory: {spec['data_category']}")
    lines.append(f"\tlineageTag: {stable_id('table:' + name)}")
    lines.append("")
    for column, data_type, fmt, hidden, sort_by in spec["columns"]:
        lines.append(f"\tcolumn {tmdl_name(column_name(name, column))}")
        lines.append(f"\t\tdataType: {data_type}")
        if fmt:
            lines.append(f'\t\tformatString: {fmt}')
        if hidden:
            lines.append("\t\tisHidden")
        if sort_by:
            lines.append(f"\t\tsortByColumn: {tmdl_name(column_name(name, sort_by))}")
        lines.append("\t\tsummarizeBy: none")
        lines.append(f"\t\tsourceColumn: {column}")
        lines.append(f"\t\tlineageTag: {stable_id(f'column:{name}.{column}')}")
        lines.append("")
    lines += partition_tmdl(name)
    return "\n".join(lines) + "\n"


def partition_tmdl(table: str) -> list[str]:
    """Power Query (M) partition that imports one PostgreSQL table or view."""
    item = SOURCE_ITEM[table]
    return [
        f"\tpartition {tmdl_name(table_name(table))} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\tlet",
        "\t\t\t\tSource = PostgreSQL.Database(ServerName, DatabaseName),",
        f'\t\t\t\tData = Source{{[Schema = "public", Item = "{item}"]}}[Data]',
        "\t\t\tin",
        "\t\t\t\tData",
        "",
    ]


def measures_tmdl() -> str:
    lines = [
        "table _Measures",
        f"\tlineageTag: {stable_id('table:_Measures')}",
        "",
        "\tcolumn Placeholder",
        "\t\tdataType: string",
        "\t\tisHidden",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: Placeholder",
        f"\t\tlineageTag: {stable_id('column:_Measures.Placeholder')}",
        "",
    ]
    for name, expression, fmt, folder, description in MEASURES:
        lines.append(f"\t/// {description}")
        lines.append(f"\tmeasure {dax_quote_name(name)} = {model_dax(expression)}")
        lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {stable_id('measure:' + name)}")
        lines.append("")
    # Card labels are text. Keep analytical measures numeric in tables and charts.
    for metric, label in CARD_LABELS.items():
        lines.extend([
            f'\tmeasure {dax_quote_name(label)} = IF(ISBLANK([{metric}]), "N/A", FORMAT([{metric}], "0.0%;(0.0%);0.0%"))',
            "\t\tisHidden",
            f"\t\tlineageTag: {stable_id('measure:' + label)}",
            "",
        ])
    lines += [
        "\tpartition _Measures = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\tlet",
        '\t\t\t\tSource = #table(type table [Placeholder = text], {})',
        "\t\t\tin",
        "\t\t\t\tSource",
        "",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Report (PBIR)
# ---------------------------------------------------------------------------
def field_projection(ref) -> dict:
    if isinstance(ref, str) and ref.startswith(M):
        name = ref[len(M):]
        return {
            "field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}},
            "queryRef": f"_Measures.{name}",
            "nativeQueryRef": name,
        }
    table, column = table_name(ref[0]), column_name(*ref)
    return {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}},
        "queryRef": f"{table}.{column}",
        "nativeQueryRef": column,
    }


def literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def title_object(text: str) -> dict:
    return {"title": [{"properties": {
        "show": {"expr": {"Literal": {"Value": "true"}}},
        "text": {"expr": {"Literal": {"Value": f"'{text}'"}}},
        "fontColor": {"solid": {"color": "#14282D"}},
        "fontSize": {"expr": {"Literal": {"Value": "12D"}}},
    }}]}


def visual_json(index: int, spec: dict) -> dict:
    x, y, w, h = spec["pos"]
    visual: dict = {"visualType": spec["type"], "drillFilterOtherVisuals": True}

    if spec["type"] == "textbox":
        visual["objects"] = {"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": value, "textStyle": {"fontFamily": font, "fontSize": size, "color": shade}}]}
            for value, font, size, shade in [
                (spec["title"], "Segoe UI Semibold", "18pt", "#F8F7F2"),
                (PAGE_SUBTITLE, "Segoe UI", "10pt", "#E9B994"),
            ]
        ]}}]}
        visual["visualContainerObjects"] = {
            "background": [{"properties": {"show": literal("true"), "transparency": literal("0D"),
                                           "color": {"solid": {"color": literal("'#14282D'")}}}}],
            "border": [{"properties": {"show": literal("false")}}],
        }
    elif spec["type"] == "slicer":
        table, column = spec["fields"][0]
        visual["query"] = {"queryState": {"Values": {"projections": [field_projection((table, column))]}}}
        visual["objects"] = {"data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}]}
        visual["syncGroup"] = {"groupName": f"finance-{column}", "fieldChanges": True, "filterChanges": True}
        if (table, column) == SLICER_YEAR:
            visual["objects"]["general"] = [{"properties": {"filter": {"filter": {
                "Version": 2,
                "From": [{"Name": "d", "Entity": table_name(table), "Type": 0}],
                "Where": [{"Condition": {"In": {
                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}},
                                                "Property": column_name(table, column)}}],
                    "Values": [[{"Literal": {"Value": f"{DEFAULT_YEAR}L"}}]],
                }}}],
            }}}}]
    else:
        roles = spec.get("roles") or {"Values": spec["fields"]}
        if spec["type"] == "card" and spec["title"] in CARD_LABELS:
            roles = {"Values": [M + CARD_LABELS[spec["title"]]]}
        visual["query"] = {"queryState": {
            role: {"projections": [field_projection(ref) for ref in refs]} for role, refs in roles.items()
        }}
        visual["visualContainerObjects"] = title_object(spec["title"])
        if spec["type"] == "card":
            # The title already names the KPI; a second category label crowds the card.
            visual["objects"] = {
                "categoryLabels": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "labels": [{"properties": {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}}}}],
            }
        elif spec["type"] != "tableEx":
            # Format strings already scale to millions; stop Desktop scaling axes a second time.
            none = [{"properties": {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}}}}]
            visual["objects"] = {"valueAxis": none, "labels": none}
            if spec["type"] == "lineChart":
                # One decimal: whole millions repeat on the axis ($2M, $2M) once slicers narrow the range.
                visual["objects"]["valueAxis"] = [{"properties": {
                    "labelDisplayUnits": literal("1D"), "labelPrecision": literal("1L")}}]
            if spec["type"] == "donutChart":
                visual["objects"]["labels"] = [{"properties": {
                    "show": literal("true"), "labelStyle": literal("'Category, percent of total'"),
                    "percentageLabelPrecision": literal("1L")}}]
            if spec["type"] == "clusteredBarChart":
                # Give long category names room, rank the bars, and print each value.
                visual["objects"]["categoryAxis"] = [{"properties": {"maxMarginFactor": literal("45L")}}]
                # Two series leave no room for both labels; showing only one would mislead.
                visual["objects"]["labels"] = [{"properties": {"show": literal(str(len(roles["Y"]) == 1).lower()),
                                                               "labelDisplayUnits": literal("1D")}}]
                visual["query"]["sortDefinition"] = {
                    "sort": [{"field": field_projection(roles["Y"][-1])["field"], "direction": "Descending"}],
                    "isDefaultSort": False,
                }
        if spec["type"] == "tableEx":
            visual["objects"] = {"columnHeaders": [{"properties": {
                "autoSizeColumnWidth": literal("true"), "columnAdjustment": literal("'growToFit'"),
                "fontSize": literal("9D")}}],
                "values": [{"properties": {"fontSize": literal("9D")}}],
                "total": [{"properties": {"fontSize": literal("9D")}}],
                "grid": [{"properties": {"rowPadding": literal("0D")}}]}
            rules = []
            for field in roles.get("Values", []):
                if field not in (M + "Expense Budget Variance", M + "Expense Budget Variance %"):
                    continue
                projection = field_projection(field)
                cases = [
                    {"Condition": {"Comparison": {
                        "ComparisonKind": op, "Left": projection["field"],
                        "Right": {"Literal": {"Value": "0D"}}
                    }}, "Value": {"Literal": {"Value": f"'{shade}'"}}}
                    for op, shade in [(1, THEME["good"]), (3, THEME["bad"])]
                ]
                rules.append({
                    "properties": {"fontColor": {"solid": {"color": {"expr": {
                        "Conditional": {"Cases": cases, "DefaultValue": {"Literal": {"Value": "'#14282D'"}}}
                    }}}}},
                    "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                 "metadata": projection["queryRef"]},
                })
            if rules:
                visual["objects"]["values"] += rules

    return {
        "$schema": f"{SCHEMA_BASE}/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": f"visual{index:02d}",
        "position": {"x": x, "y": y, "z": index, "height": h, "width": w, "tabOrder": index},
        "visual": visual,
    }


def write_report() -> None:
    write_json(REPORT_DIR / ".platform", platform_file("Report", PROJECT))
    write_json(REPORT_DIR / "definition.pbir", {
        # Version 4.0 or later tells Desktop to read the definition/ folder (PBIR). With 1.0 it
        # looks for a legacy report.json beside this file and opens one blank page.
        "$schema": f"{SCHEMA_BASE}/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{PROJECT}.SemanticModel"}},
    })
    definition = REPORT_DIR / "definition"
    write_json(definition / "version.json", {
        "$schema": f"{SCHEMA_BASE}/item/report/definition/versionMetadata/1.0.0/schema.json",
        "version": "2.0.0",
    })
    write_json(definition / "report.json", {
        "$schema": f"{SCHEMA_BASE}/item/report/definition/report/1.0.0/schema.json",
        "themeCollection": {"customTheme": {
            "name": THEME_FILE,
            "reportVersionAtImport": "5.55",
            "type": "RegisteredResources",
        }},
        "layoutOptimization": "None",
        "resourcePackages": [{
            "name": "RegisteredResources",
            "type": "RegisteredResources",
            "items": [{"name": THEME_FILE, "path": THEME_FILE, "type": "CustomTheme"}],
        }],
        "settings": {"useStylableVisualContainerHeader": True, "defaultFilterActionIsDataFilter": True},
    })
    write_json(REPORT_DIR / "StaticResources" / "RegisteredResources" / THEME_FILE, THEME)

    page_names = [page["name"] for page in PAGES]
    write_json(definition / "pages" / "pages.json", {
        "$schema": f"{SCHEMA_BASE}/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": page_names,
        "activePageName": page_names[0],
    })
    for page in PAGES:
        page_dir = definition / "pages" / page["name"]
        write_json(page_dir / "page.json", {
            "$schema": f"{SCHEMA_BASE}/item/report/definition/page/2.0.0/schema.json",
            "name": page["name"],
            "displayName": page["display"],
            "displayOption": "FitToPage",
            "width": 1280,
            "height": 720,
            "objects": {"background": [{"properties": {
                "color": {"solid": {"color": literal("'#F8F7F2'")}}, "transparency": literal("0D")}}]},
        })
        for index, spec in enumerate(page["visuals"], start=1):
            visual_dir = page_dir / "visuals" / f"visual{index:02d}"
            write_json(visual_dir / "visual.json", visual_json(index, spec))


def write_project_file() -> None:
    write_json(OUT / f"{PROJECT}.pbip", {
        "$schema": f"{SCHEMA_BASE}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{PROJECT}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })


def main() -> None:
    write_project_file()
    write_semantic_model()
    write_report()
    print(f"Wrote {PROJECT}.pbip, the semantic model ({len(TABLES) + 1} tables, "
          f"{len(MEASURES)} measures, {len(RELATIONSHIPS)} relationships), and "
          f"{len(PAGES)} report pages.")


if __name__ == "__main__":
    main()
