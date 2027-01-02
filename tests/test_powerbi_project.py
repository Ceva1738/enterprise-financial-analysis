"""Static validation of the generated Power BI project (PBIP).

Power BI Desktop is not available in the build environment, so these tests check what
can be checked without it:
- every JSON file parses
- every visual field points at a column or measure that exists in the semantic model
- every DAX reference resolves
- the theme's text colors meet WCAG AA contrast on the background
- the generator reproduces the committed files exactly

They do not replace opening the project in Power BI Desktop.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
POWERBI_DIR = ROOT / "powerbi"

_spec = importlib.util.spec_from_file_location("build_pbip", POWERBI_DIR / "build_pbip.py")
build_pbip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_pbip)

MEASURE_NAMES = {name for name, *_ in build_pbip.MEASURES} | set(build_pbip.CARD_LABELS.values())
COLUMNS = {
    table: {column for column, *_ in spec["columns"]}
    for table, spec in build_pbip.TABLES.items()
}
MODEL_COLUMNS = {
    build_pbip.table_name(table): {build_pbip.column_name(table, column) for column in columns}
    for table, columns in COLUMNS.items()
}


def _json_files():
    return sorted(POWERBI_DIR.rglob("*.json")) + sorted(POWERBI_DIR.rglob("*.pbip")) \
        + sorted(POWERBI_DIR.rglob("*.pbir")) + sorted(POWERBI_DIR.rglob("*.pbism")) \
        + sorted(POWERBI_DIR.rglob(".platform"))


@pytest.mark.parametrize("path", _json_files(), ids=lambda p: str(p.relative_to(POWERBI_DIR)))
def test_json_file_parses(path):
    json.loads(path.read_text(encoding="utf-8"))


def _visual_fields():
    for visual_file in POWERBI_DIR.rglob("visual.json"):
        visual = json.loads(visual_file.read_text(encoding="utf-8"))["visual"]
        for role_state in visual.get("query", {}).get("queryState", {}).values():
            for projection in role_state["projections"]:
                yield visual_file, projection["field"]


def test_every_visual_field_exists_in_the_model():
    checked = 0
    for visual_file, field in _visual_fields():
        checked += 1
        if "Measure" in field:
            name = field["Measure"]["Property"]
            assert name in MEASURE_NAMES, f"{visual_file}: unknown measure {name}"
        else:
            entity = field["Column"]["Expression"]["SourceRef"]["Entity"]
            prop = field["Column"]["Property"]
            assert entity in MODEL_COLUMNS, f"{visual_file}: unknown table {entity}"
            assert prop in MODEL_COLUMNS[entity], f"{visual_file}: unknown column {entity}[{prop}]"
    assert checked > 0


def test_dax_references_resolve():
    for name, expression, *_ in build_pbip.MEASURES:
        for table, column in re.findall(r"(\w+)\[(\w+)\]", expression):
            assert table in COLUMNS and column in COLUMNS[table], f"{name}: bad reference {table}[{column}]"
        # Unqualified [Measure] references must name another measure.
        for ref in re.findall(r"(?<![\w'])\[([^\]]+)\]", expression):
            if "[" in ref:
                continue
            assert ref in MEASURE_NAMES, f"{name}: unknown measure reference [{ref}]"


def test_relationships_point_at_real_columns():
    for from_table, from_col, to_table, to_col in build_pbip.RELATIONSHIPS:
        assert from_col in COLUMNS[from_table]
        assert to_col in COLUMNS[to_table]


def test_measure_count_within_portfolio_target():
    assert 15 <= len(build_pbip.MEASURES) <= 20


def test_report_has_three_to_four_pages():
    assert 3 <= len(build_pbip.PAGES) <= 4


def test_theme_text_colors_meet_wcag_aa_on_background():
    def luminance(hex_color):
        values = [int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        linear = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    def contrast(a, b):
        light, dark = sorted([luminance(a), luminance(b)], reverse=True)
        return (light + 0.05) / (dark + 0.05)

    theme = build_pbip.THEME
    background = theme["background"]
    text_colors = [theme["foreground"], theme["neutral"]] + [
        style["color"] for style in theme["textClasses"].values()
    ]
    for color in text_colors:
        assert contrast(color, background) >= 4.5, f"{color} fails WCAG AA on {background}"
    # Semantic colors are used for text on the ivory background too, so they must pass as well.
    assert contrast(theme["good"], background) >= 4.5
    assert contrast(theme["bad"], background) >= 4.5


def test_theme_reference_matches_schema_and_file():
    """Guards a defect found by schema validation: the theme must be a registered custom theme."""
    report_dir = POWERBI_DIR / f"{build_pbip.PROJECT}.Report"
    report = json.loads((report_dir / "definition" / "report.json").read_text(encoding="utf-8"))
    theme = report["themeCollection"]["customTheme"]
    assert isinstance(theme["reportVersionAtImport"], str)
    package = next(p for p in report["resourcePackages"] if p["name"] == theme["type"])
    item = next(i for i in package["items"] if i["name"] == theme["name"])
    assert (report_dir / "StaticResources" / package["name"] / item["path"]).is_file()


def test_generator_reproduces_committed_project(tmp_path, monkeypatch):
    """Regenerating the project into a temporary folder must give byte-identical output."""
    monkeypatch.setattr(build_pbip, "OUT", tmp_path)
    monkeypatch.setattr(build_pbip, "MODEL_DIR", tmp_path / f"{build_pbip.PROJECT}.SemanticModel")
    monkeypatch.setattr(build_pbip, "REPORT_DIR", tmp_path / f"{build_pbip.PROJECT}.Report")
    build_pbip.main()

    committed = sorted(p.relative_to(POWERBI_DIR) for p in POWERBI_DIR.rglob("*") if p.is_file()
                       and p.name != "build_pbip.py" and "__pycache__" not in p.parts)
    regenerated = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file())
    assert committed == regenerated
    for relative in committed:
        assert (POWERBI_DIR / relative).read_bytes() == (tmp_path / relative).read_bytes(), relative

def test_variance_tables_have_targeted_conditional_font_colors():
    seen = set()
    for path in POWERBI_DIR.rglob("visual.json"):
        visual = json.loads(path.read_text())["visual"]
        for rule in visual.get("objects", {}).get("values", []):
            if "fontColor" not in rule["properties"]:
                continue
            expression = rule["properties"]["fontColor"]["solid"]["color"]["expr"]["Conditional"]
            assert {c["Condition"]["Comparison"]["ComparisonKind"] for c in expression["Cases"]} == {1, 3}
            seen.add(rule["selector"]["metadata"])
    assert seen == {"_Measures.Expense Budget Variance", "_Measures.Expense Budget Variance %"}


def test_monthly_time_intelligence_preserves_selected_periods():
    measures = dict((name, expression) for name, expression, *_ in build_pbip.MEASURES)
    for name in ("Prior Year Revenue", "Prior Year Expenses"):
        assert "VALUES(dim_date[fiscal_period])" in measures[name]
        assert "REMOVEFILTERS(dim_date)" in measures[name]
        assert "SelectedPeriods" in measures[name]
    assert "REMOVEFILTERS(dim_date)" in measures["Revenue YTD"]
    assert "CurrentYear" in measures["Revenue YTD"]


def test_visible_columns_have_business_names():
    for table, spec in build_pbip.TABLES.items():
        assert "_" not in build_pbip.table_name(table)
        for column, _type, _fmt, hidden, _sort in spec["columns"]:
            if not hidden:
                assert "_" not in build_pbip.column_name(table, column), (table, column)


def test_generated_dax_uses_only_declared_model_names():
    tables = POWERBI_DIR / f"{build_pbip.PROJECT}.SemanticModel" / "definition" / "tables"
    text = (tables / "_Measures.tmdl").read_text(encoding="utf-8")
    references = re.findall(r"'([^']+)'(?:\[([^\]]+)\])?", "\n".join(
        line for line in text.splitlines() if line.startswith("\tmeasure ") and " = " in line
    ).replace("\tmeasure ", ""))
    checked = 0
    for table, column in references:
        if table in MEASURE_NAMES:
            continue
        assert table in MODEL_COLUMNS, table
        if column:
            assert column in MODEL_COLUMNS[table], (table, column)
        checked += 1
    assert checked > 0
    assert not re.search(r"\b(?:dim|fact)_[a-z_]+\[", text)


def test_layout_has_no_overlaps_and_slicers_are_uniform():
    for page in build_pbip.PAGES:
        boxes = [visual["pos"] for visual in page["visuals"]]
        for i, (x, y, w, h) in enumerate(boxes):
            assert x >= 0 and y >= 0 and x + w <= 1280 and y + h <= 720, (page["name"], boxes[i])
            for ox, oy, ow, oh in boxes[i + 1:]:
                assert not (x < ox + ow and ox < x + w and y < oy + oh and oy < y + h), (page["name"], boxes[i])
        sizes = {visual["pos"][2:] for visual in page["visuals"] if visual["type"] == "slicer"}
        assert sizes == {(208, 68)}, page["name"]


def test_definition_pbir_selects_the_enhanced_report_format():
    """Regression: version 1.0 made Desktop ignore every authored page."""
    report_dir = POWERBI_DIR / f"{build_pbip.PROJECT}.Report"
    pbir = json.loads((report_dir / "definition.pbir").read_text(encoding="utf-8"))
    assert float(pbir["version"]) >= 4.0
    assert (report_dir / "definition" / "pages" / "pages.json").is_file()


def test_scaling_commas_sit_before_the_decimal_point():
    """Regression: '#,0.0,,' rendered in Desktop as a literal ',,' with unscaled values."""
    for name, _expression, fmt, *_ in build_pbip.MEASURES:
        assert not re.search(r"\.0+,", fmt), (name, fmt)


def test_theme_panels_are_switched_on():
    """Without show, Desktop ignores the panel color and every visual blends into the page."""
    background = build_pbip.THEME["visualStyles"]["*"]["*"]["background"][0]
    assert background["show"] is True


def test_bar_labels_are_all_or_nothing():
    """Desktop drops overlapping labels, so a two-series chart would label only one series."""
    for page in build_pbip.PAGES:
        for index, spec in enumerate(page["visuals"], start=1):
            if spec["type"] == "clusteredBarChart":
                labels = build_pbip.visual_json(index, spec)["visual"]["objects"]["labels"][0]["properties"]
                expected = "true" if len(spec["roles"]["Y"]) == 1 else "false"
                assert labels["show"]["expr"]["Literal"]["Value"] == expected, spec["title"]


def test_cost_center_tables_have_room_for_every_row():
    """11 cost centers plus header and total must fit without scrolling."""
    for page in build_pbip.PAGES:
        for spec in page["visuals"]:
            if spec["type"] == "tableEx" and ("dim_cost_center", "cost_center_name") in spec["roles"]["Values"]:
                assert spec["pos"][3] >= 262, spec["title"]


def test_line_chart_axes_keep_a_decimal():
    """Whole millions repeated on the axis when a slicer narrowed the range."""
    for page in build_pbip.PAGES:
        for index, spec in enumerate(page["visuals"], start=1):
            if spec["type"] == "lineChart":
                axis = build_pbip.visual_json(index, spec)["visual"]["objects"]["valueAxis"][0]["properties"]
                assert axis["labelPrecision"]["expr"]["Literal"]["Value"] == "1L", spec["title"]
