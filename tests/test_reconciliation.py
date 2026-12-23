"""The dashboards must agree with SQL, and must not point at fields that do not exist."""
import json
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook
from tableauhyperapi import Connection, HyperProcess, Telemetry

ROOT = Path(__file__).resolve().parents[1]
BI = ROOT / "data" / "bi"
sys.path[:0] = [str(ROOT / "tableau"), str(ROOT / "powerbi")]
import build_report  # noqa: E402
import build_workbook  # noqa: E402

METRICS = pd.read_csv(BI / "metrics.csv")
TOTAL = METRICS.query("period == 'Full year' and segment == 'All bread'").set_index("brand_type")


def test_power_bi_files_rebuild_every_sql_metric():
    """Join the exported star schema the way Power BI does and recompute each row."""
    sales = (pd.read_csv(BI / "sales.csv")
             .merge(pd.read_csv(BI / "product.csv"), on="product_id", validate="m:1")
             .merge(pd.read_csv(BI / "week.csv"), on="week", validate="m:1"))
    panel = len(pd.read_csv(BI / "household.csv"))
    for row in METRICS.itertuples():
        in_scope = sales
        if row.period != "Full year":
            in_scope = in_scope[in_scope.period == row.period]
        if row.segment != "All bread":
            in_scope = in_scope[in_scope.segment == row.segment]
        brand = in_scope if row.brand_type == "Total" else in_scope[in_scope.brand_type == row.brand_type]
        assert brand.sales.sum() == pytest.approx(row.sales, abs=0.01)
        assert brand.units.sum() == row.units
        assert brand.household_id.nunique() == row.buying_households
        assert brand.sales.sum() / in_scope.sales.sum() == pytest.approx(row.dollar_share, abs=1e-5)
        assert brand.household_id.nunique() / panel == pytest.approx(row.penetration, abs=1e-5)


def to_sql(formula: str) -> str:
    """Translate the few Tableau functions used in the workbook into Hyper SQL."""
    formula = re.sub(r"\bIF\b", "CASE WHEN", formula)
    formula = formula.replace("COUNTD(", "COUNT(DISTINCT ").replace(") /", ")::double precision /")
    return re.sub(r"\[(\w+)\]", r'"\1"', formula)


def test_tableau_formulas_match_sql():
    """Run the workbook's own formulas on the data file packaged inside it."""
    q1, q4 = (METRICS.query(f"period == '{q}' and segment == 'All bread' and brand_type == 'Private'").dollar_share.item() for q in ("Q1", "Q4"))
    expected = {"total_sales": TOTAL.sales["Total"], "store_brand_share": TOTAL.dollar_share["Private"],
                "average_price": TOTAL.avg_price["Total"], "penetration": TOTAL.penetration["Total"], "share_change": 100 * (q4 - q1)}
    calcs = build_workbook.CALCS[build_workbook.SALES]
    assert set(expected) == set(calcs)
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}) as hyper, \
            Connection(hyper.endpoint, str(BI / "bread_sales.hyper")) as con:
        for name, value in expected.items():
            result = con.execute_scalar_query(f'SELECT {to_sql(calcs[name][1])} FROM "Extract"."sales"')
            assert float(result) == pytest.approx(value, rel=1e-4), name


def test_tableau_package_holds_the_current_data():
    with zipfile.ZipFile(build_workbook.OUT) as z:
        for file in ("bread_sales.hyper", "promo_lift.hyper"):
            assert z.read(f"Data/bi/{file}") == (BI / file).read_bytes()


def test_power_bi_visuals_only_use_fields_in_the_model():
    model = json.loads((build_report.MODEL / "model.bim").read_text())["model"]
    fields = {(t["name"], f["name"]) for t in model["tables"] for f in [*t["columns"], *t.get("measures", [])]}
    visuals = list(build_report.REPORT.rglob("visual.json"))
    assert len(visuals) > 10
    for path in visuals:
        for ref in re.findall(r'"queryRef": "([^"]+)"', path.read_text()):
            assert tuple(ref.split(".", 1)) in fields, f"{path.parent.name}: {ref}"
    for t in model["tables"]:
        for measure in t.get("measures", []):
            for table, column in re.findall(r"(?:'([^']+)'|\b\w+\b)\[([^\]]+)\]", measure["expression"]):
                assert any(column == f for _, f in fields), f"{measure['name']}: {column}"


def test_excel_summary_matches_sql():
    sheet = load_workbook(ROOT / "reports" / "bread_category_summary.xlsx", data_only=True)["Share by quarter"]
    rows = {r[0]: r[1:6] for r in sheet.iter_rows(min_row=5, max_row=10, max_col=6, values_only=True)}
    for segment, values in rows.items():
        for period, value in zip(("Q1", "Q2", "Q3", "Q4", "Full year"), values):
            sql = METRICS.query("segment == @segment and period == @period and brand_type == 'Private'").dollar_share.item()
            assert value == pytest.approx(sql, abs=1e-5)
