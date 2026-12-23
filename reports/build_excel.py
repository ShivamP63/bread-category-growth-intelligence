"""Build the Excel summary. Shares are live formulas over the Metrics sheet."""
import json
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
BI = ROOT / "data" / "bi"
SEGMENTS = ["All bread", "White bread", "Wheat and multigrain", "Premium and specialty", "Buns and rolls", "Bagels and English muffins"]
PERIODS = ["Q1", "Q2", "Q3", "Q4", "Full year"]
FONT = "Arial"
HEAD = PatternFill("solid", fgColor="1F4E79")


def sheet(wb, title, heading, note, widths):
    ws = wb.create_sheet(title)
    ws["A1"], ws["A2"] = heading, note
    ws["A1"].font = Font(name=FONT, size=14, bold=True, color="22303C")
    ws["A2"].font = Font(name=FONT, size=10, color="6B7480")
    for i, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.sheet_view.showGridLines = False
    return ws


def table(ws, top, header, rows, formats=()):
    for j, label in enumerate(header, 1):
        cell = ws.cell(top, j, label)
        cell.font, cell.fill = Font(name=FONT, size=10, bold=True, color="FFFFFF"), HEAD
        cell.alignment = Alignment(horizontal="left" if isinstance(rows[0][j - 1], str) and not rows[0][j - 1].startswith("=") else "right", vertical="center", wrap_text=True)
    ws.row_dimensions[top].height = 32
    for i, row in enumerate(rows, top + 1):
        for j, value in enumerate(row, 1):
            cell = ws.cell(i, j, value)
            cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(wrap_text=isinstance(value, str) and not value.startswith("="), vertical="top", indent=int(j > 1 and isinstance(value, str) and not value.startswith("=")))
            if j <= len(formats) and formats[j - 1]:
                cell.number_format = formats[j - 1]


def main() -> None:
    metrics = pd.read_csv(BI / "metrics.csv")
    lift = json.loads((ROOT / "reports" / "results.json").read_text())["promo_lift"]
    wb = Workbook()
    wb.remove(wb.active)

    ws = sheet(wb, "Share by quarter", "Store-brand share of bread dollars", "Formulas read the Metrics sheet. Quarters are 13-week blocks; Q4 has 12 weeks. Source: Complete Journey, 2017.", [30, 11, 11, 11, 11, 11, 14])
    last = len(metrics) + 4
    total = "SUMIFS(Metrics!$D$5:$D${n},Metrics!$A$5:$A${n},{c}$4,Metrics!$B$5:$B${n},$A{r},Metrics!$C$5:$C${n},\"{b}\")"
    rows = [[s, *(f"={total.format(n=last, c=get_column_letter(k), r=r, b='Private')}/{total.format(n=last, c=get_column_letter(k), r=r, b='Total')}" for k in range(2, 7)), f"=E{r}-B{r}"]
            for r, s in enumerate(SEGMENTS, 5)]
    table(ws, 4, ["Segment", *PERIODS, "Change, Q1 to Q4 (points)"], rows, [None, *["0.0%"] * 5, "+0.0%;-0.0%;0.0%"])
    chart = LineChart()
    chart.title, chart.height, chart.width, chart.roundedCorners = "Store-brand share by quarter", 9, 20, False
    chart.add_data(Reference(ws, min_col=1, max_col=5, min_row=5, max_row=10), from_rows=True, titles_from_data=True)
    for line, shade in zip(chart.series, ["22303C", "1F4E79", "5B8DB8", "D9822B", "A8562A", "3E7D6B"]):
        line.smooth = False
        line.graphicalProperties.line.solidFill = shade
    chart.set_categories(Reference(ws, min_col=2, max_col=5, min_row=4))
    chart.y_axis.number_format, chart.y_axis.scaling.min = "0%", 0
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.title.overlay = chart.legend.overlay = False
    chart.legend.position = "r"
    ws.add_chart(chart, "A13")

    ws = sheet(wb, "Promotion lift", "How much do promotions lift unit sales?", "1.00 = same as unpromoted weeks for the same product, store and quarter. Lift includes the price cut that came with the promotion.", [22, 16, 11, 14, 14, 13, 13])
    table(ws, 4, ["Promotion", "Brand type", "Unit lift", "95% interval, low", "95% interval, high", "Promoted weeks", "Promoted units"],
          [[r["promo_type"], r["brand_type"], r["lift_ratio"], *r["ci95"], r["promoted_weeks"], r["units"]] for r in lift], [None, None, *['0.00"x"'] * 3, "#,##0", "#,##0"])

    ws = sheet(wb, "Data quality", "Known source issues and what was done", "Produced by the data_quality_log model.", [46, 12, 74])
    table(ws, 4, ["Issue", "Rows", "Treatment"], pd.read_csv(BI / "data_quality.csv").values.tolist(), [None, "#,##0"])

    ws = sheet(wb, "Metrics", "Tested SQL metrics", "Exported from the mart_metrics model. Do not edit: the other sheets read these values.", [12, 27, 12, *[13] * 9])
    table(ws, 4, [c.replace("_", " ").capitalize() for c in metrics], metrics.values.tolist(), [None] * 3 + ["$#,##0.00", "#,##0", "$#,##0.00", "#,##0", "0.0%", "0.0%", "$0.00", "0.0%", "0.0%"])
    ws.freeze_panes, ws.auto_filter.ref = "D5", f"A4:L{last}"
    for w in wb:
        w.page_setup.orientation, w.page_setup.fitToHeight, w.sheet_properties.pageSetUpPr.fitToPage = "landscape", 0, True
    wb.save(ROOT / "reports" / "bread_category_summary.xlsx")


if __name__ == "__main__":
    main()
