"""Generate the Power BI project (PBIP) as code: data model, DAX and report pages."""
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "BreadGrowth"
MODEL, REPORT = HERE / f"{NAME}.SemanticModel", HERE / f"{NAME}.Report"
DATA_URL = "https://raw.githubusercontent.com/ShivamP63/bread-category-growth-intelligence/main/data/bi/"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
NAVY, ORANGE, INK, GREY = "#1F4E79", "#D9822B", "#22303C", "#6B7480"

# table -> source file and columns as (source name, display name, type)
TABLES = {
    "Sales": ("sales", [
        ("household_id", "Household ID", "string"), ("product_id", "Product ID", "string"),
        ("store_id", "Store ID", "string"), ("week", "Week", "int64"), ("sale_date", "Sale date", "dateTime"),
        ("units", "Units sold", "double"), ("sales", "Sales amount", "double"), ("list_sales", "List sales amount", "double")]),
    "Product": ("product", [
        ("product_id", "Product ID", "string"), ("manufacturer_id", "Manufacturer ID", "string"),
        ("brand_type", "Brand type", "string"), ("segment", "Segment", "string"), ("product_type", "Product type", "string")]),
    "Weeks": ("week", [("week", "Week", "int64"), ("week_start", "Week start", "dateTime"), ("period", "Quarter", "string")]),
    "Household": ("household", [
        ("household_id", "Household ID", "string"), ("age", "Age", "string"), ("income", "Income", "string"),
        ("household_size", "Household size", "string"), ("kids_count", "Kids", "string")]),
    "Promo lift": ("promo_lift", [
        ("brand_type", "Brand type", "string"), ("promo_type", "Promotion", "string"), ("lift_ratio", "Lift", "double"),
        ("products", "Products", "int64"), ("promoted_weeks", "Promoted weeks", "int64"), ("units", "Promoted units", "int64"),
        ("ci_low", "95% low", "double"), ("ci_high", "95% high", "double")]),
    "SQL metrics": ("metrics", [
        ("period", "Quarter", "string"), ("segment", "Segment", "string"), ("brand_type", "Brand type", "string"),
        ("sales", "SQL sales", "double"), ("units", "SQL units", "double"), ("list_sales", "SQL list sales", "double"),
        ("buying_households", "SQL households", "int64"), ("dollar_share", "SQL dollar share", "double"),
        ("unit_share", "SQL unit share", "double"), ("avg_price", "SQL average price", "double"),
        ("discount_rate", "SQL discount rate", "double"), ("penetration", "SQL penetration", "double")]),
    "Data quality": ("data_quality", [
        ("issue", "Issue", "string"), ("rows_affected", "Rows affected", "int64"), ("treatment", "Treatment", "string")]),
}
USD, PCT, X = "\\$#,0.00", "0.0%", "0.00\"x\""
MEASURES = {
    "Sales": [
        ("Sales", "SUM(Sales[Sales amount])", "\\$#,0", "Dollars the retailer received."),
        ("Units", "SUM(Sales[Units sold])", "#,0", "Packages sold."),
        ("Buying households", "DISTINCTCOUNT(Sales[Household ID])", "#,0", "Households that bought at least once."),
        ("Store-brand share", '''DIVIDE(CALCULATE([Sales], 'Product'[Brand type] = "Private"), CALCULATE([Sales], REMOVEFILTERS('Product'[Brand type])))''', PCT, "Store-brand dollars as a share of all bread dollars."),
        ("Dollar share", "DIVIDE([Sales], CALCULATE([Sales], REMOVEFILTERS('Product'[Brand type])))", PCT, "Share of dollars within the selected segment and period."),
        ("Average price", "DIVIDE([Sales], [Units])", USD, "Average price paid per package."),
        ("Discount rate", "DIVIDE(SUM(Sales[List sales amount]) - [Sales], SUM(Sales[List sales amount]))", PCT, "Store discount as a share of list value."),
        ("Penetration", "DIVIDE([Buying households], COUNTROWS(ALL(Household)))", PCT, "Share of panel households that bought."),
        ("Share change Q1 to Q4", '100 * (CALCULATE([Store-brand share], Weeks[Quarter] = "Q4") - CALCULATE([Store-brand share], Weeks[Quarter] = "Q1"))', '+0.0" points";-0.0" points";0.0" points"', "Change in store-brand share, in share points."),
    ],
    "Promo lift": [
        ("Unit lift", "AVERAGE('Promo lift'[Lift])", X, "Sales rate against the same product, store and quarter without promotion."),
    ],
    "SQL metrics": [
        # Recalculates each SQL row with DAX, so a changed measure or a stale load shows up here.
        (f"Largest {label} gap", "MAXX(FILTER('SQL metrics', 'SQL metrics'[Quarter] <> \"Full year\" && 'SQL metrics'[Segment] <> \"All bread\" && 'SQL metrics'[Brand type] <> \"Total\"), "
         f"VAR q = 'SQL metrics'[Quarter] VAR s = 'SQL metrics'[Segment] VAR b = 'SQL metrics'[Brand type] RETURN ABS(CALCULATE([{measure}], Weeks[Quarter] = q, 'Product'[Segment] = s, 'Product'[Brand type] = b) - 'SQL metrics'[{column}]))",
         fmt, f"Largest difference between the {measure} measure and SQL. Should be zero.")
        for label, measure, column, fmt in [
            ("sales", "Sales", "SQL sales", USD), ("household", "Buying households", "SQL households", "#,0"),
            ("share", "Dollar share", "SQL dollar share", "0.000%"), ("price", "Average price", "SQL average price", USD)]
    ],
}
M_TYPES = {"string": "type text", "int64": "Int64.Type", "double": "type number", "dateTime": "type date"}
MEASURE_HOME = {m[0]: table for table, ms in MEASURES.items() for m in ms}


def save(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def table(name: str, source: str, columns: list) -> dict:
    types = ", ".join(f'{{"{c}", {M_TYPES[t]}}}' for c, _, t in columns)
    hidden = {"Sales amount", "List sales amount", "Units sold"}
    formats = {"dateTime": "yyyy-mm-dd", "int64": "#,0"}
    if name == "Promo lift":
        formats["double"] = X
    return {
        "name": name,
        "columns": [{
            "name": label, "dataType": kind, "sourceColumn": column, "summarizeBy": "none",
            **({"formatString": formats[kind]} if kind in formats and label != "Week" else {}),
            **({"isHidden": True} if label in hidden or (name == "Sales" and label.endswith("ID")) else {}),
        } for column, label, kind in columns],
        "partitions": [{"name": name, "mode": "import", "source": {"type": "m", "expression": [
            "let",
            f'    Source = Csv.Document(Web.Contents(DataUrl, [RelativePath = "{source}.csv"]), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
            "    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            f'    Typed = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")',
            "in", "    Typed"]}}],
        **({"measures": [{"name": n, "expression": e, "formatString": f, "description": d}
                         for n, e, f, d in MEASURES[name]]} if name in MEASURES else {}),
    }


def build_model() -> None:
    link = lambda name, column, to: {"name": name, "fromTable": "Sales", "fromColumn": column, "toTable": to, "toColumn": column}
    save(MODEL / "model.bim", {
        "compatibilityLevel": 1600,
        "model": {
            "culture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3", "sourceQueryCulture": "en-US",
            "tables": [table(n, s, c) for n, (s, c) in TABLES.items()],
            "relationships": [link("SalesToProduct", "Product ID", "Product"), link("SalesToWeeks", "Week", "Weeks"),
                              link("SalesToHousehold", "Household ID", "Household")],
            "expressions": [{"name": "DataUrl", "kind": "m",
                             "expression": f'"{DATA_URL}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'}],
            "annotations": [{"name": "__PBI_TimeIntelligenceEnabled", "value": "0"}],
        },
    })
    save(MODEL / "definition.pbism", {"$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}})


def lit(value) -> dict:
    text = f"'{value}'" if isinstance(value, str) else str(value).lower() if isinstance(value, bool) else f"{value}D"
    return {"expr": {"Literal": {"Value": text}}}


def color(value: str) -> dict:
    return {"solid": {"color": lit(value)}}


def field(ref: str) -> dict:
    """'Sales' means a measure; 'Product.Segment' means a column."""
    if ref in MEASURE_HOME:
        home = MEASURE_HOME[ref]
        return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": home}}, "Property": ref}},
                "queryRef": f"{home}.{ref}", "nativeQueryRef": ref}
    entity, column = ref.split(".", 1)
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": column}},
            "queryRef": ref, "nativeQueryRef": column, "active": True}


def visual(name, kind, box, title=None, roles=None, objects=None, sort=None) -> dict:
    x, y, w, h = box
    body = {"visualType": kind, "drillFilterOtherVisuals": True}
    if roles:
        body["query"] = {"queryState": {role: {"projections": [field(f) for f in refs]} for role, refs in roles.items()}}
        if sort:
            body["query"]["sortDefinition"] = {"sort": [{"field": field(sort[0])["field"], "direction": sort[1]}], "isDefaultSort": False}
    if objects:
        body["objects"] = objects
    if title:
        body["visualContainerObjects"] = {"title": [{"properties": {
            "show": lit(True), "text": lit(title), "fontSize": lit(12), "bold": lit(True), "fontColor": color(INK)}}]}
    return {"$schema": SCHEMA + "item/report/definition/visualContainer/2.4.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": y * 10 + x}, "visual": body}


def heading(name, text, note) -> dict:
    v = visual(name, "textbox", (32, 16, 1216, 76))
    v["visual"]["objects"] = {"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": text, "textStyle": {"fontSize": "20pt", "fontWeight": "bold", "color": INK}}]},
        {"textRuns": [{"value": note, "textStyle": {"fontSize": "11pt", "color": GREY}}]}]}}]}
    return v


def note(name, box, title, lines) -> dict:
    v = visual(name, "textbox", box)
    run = lambda text, **style: {"textRuns": [{"value": text, "textStyle": {"fontSize": "11pt", "color": INK, **style}}]}
    v["visual"]["objects"] = {"general": [{"properties": {"paragraphs": [run(title, fontWeight="bold"), *(run(line) for line in lines)]}}]}
    return v


def brand_colors(entity="Product") -> dict:
    source = {"SourceRef": {"Entity": entity}}
    return {"dataPoint": [{"properties": {"fill": color(c)}, "selector": {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0, "Left": {"Column": {"Expression": source, "Property": "Brand type"}},
        "Right": {"Literal": {"Value": f"'{b}'"}}}}}]}} for b, c in (("National", NAVY), ("Private", ORANGE))]}


def cards(items, y=104) -> list:
    width = (1216 - 16 * (len(items) - 1)) // len(items)
    return [visual(f"card{i}", "card", (32 + i * (width + 16), y, width, 104), title, {"Values": [measure]},
                   {"categoryLabels": [{"properties": {"show": lit(False)}}], "labels": [{"properties": {"fontSize": lit(26), "labelDisplayUnits": lit(1)}}]})
            for i, (title, measure) in enumerate(items)]


def pages() -> dict:
    labels = {"labels": [{"properties": {"show": lit(True), "fontSize": lit(10), "color": color(INK)}}],
              "categoryAxis": [{"properties": {"fontSize": lit(10), "labelColor": color(INK), "showAxisTitle": lit(False), "maxMarginFactor": {"expr": {"Literal": {"Value": "40L"}}}}}],
              "valueAxis": [{"properties": {"show": lit(False)}}]}
    trend_axes = {"categoryAxis": [{"properties": {"fontSize": lit(10), "labelColor": color(INK), "titleText": lit("Week of 2017")}}],
                  "valueAxis": [{"properties": {"fontSize": lit(10), "labelColor": color(INK), "start": lit(0), "showAxisTitle": lit(False)}}]}
    grid = {"values": [{"properties": {"fontSize": lit(11)}}], "columnHeaders": [{"properties": {"fontSize": lit(11), "bold": lit(True)}}]}
    return {
        "overview": ("Category overview", [
            heading("heading", "Store brands ended the year with more of the bread aisle", "2,469 US households, full weeks of 2017. Private = store brand, National = all other brands."),
            *cards([("Bread sales", "Sales"), ("Store-brand share", "Store-brand share"), ("Share change, Q1 to Q4", "Share change Q1 to Q4"), ("Households buying bread", "Penetration")]),
            visual("segmentSlicer", "slicer", (32, 224, 1216, 64), "Segment", {"Values": ["Product.Segment"]},
                   {"data": [{"properties": {"mode": lit("Basic")}}], "general": [{"properties": {"orientation": lit(1)}}], "header": [{"properties": {"show": lit(False)}}]}),
            visual("shareTrend", "lineChart", (32, 296, 600, 412), "Store-brand dollar share by week", {"Category": ["Weeks.Week"], "Y": ["Store-brand share"]},
                   {"dataPoint": [{"properties": {"fill": color(ORANGE)}, "selector": {"metadata": "Sales.Store-brand share"}}], **trend_axes}, ("Weeks.Week", "Ascending")),
            visual("segmentShare", "barChart", (648, 296, 600, 172), "Store-brand share by segment", {"Category": ["Product.Segment"], "Y": ["Store-brand share"]},
                   {"dataPoint": [{"properties": {"fill": color(ORANGE)}}], **labels}, ("Store-brand share", "Descending")),
            visual("priceBySegment", "clusteredBarChart", (648, 472, 600, 236), "Average price paid", {"Category": ["Product.Segment"], "Series": ["Product.Brand type"], "Y": ["Average price"]},
                   {**brand_colors(), **labels}),
        ]),
        "promotions": ("Promotions", [
            heading("heading", "Promoted weeks went with bigger gains for national brands", "Each product is compared with itself in the same store and quarter. Observational data: lift includes the price cut that came with the promotion."),
            visual("liftChart", "clusteredBarChart", (32, 104, 640, 584), "Unit sales against no promotion (1.00x = no change)",
                   {"Category": ["Promo lift.Promotion"], "Series": ["Promo lift.Brand type"], "Y": ["Unit lift"]}, {**brand_colors("Promo lift"), **labels}, ("Unit lift", "Descending")),
            visual("liftTable", "tableEx", (688, 104, 560, 260), "Lift with 95% interval",
                   {"Values": ["Promo lift.Promotion", "Promo lift.Brand type", "Promo lift.Lift", "Promo lift.95% low", "Promo lift.95% high", "Promo lift.Promoted units"]}, grid),
            note("reading", (688, 380, 560, 200), "How to read this", [
                "All six intervals stay above 1.00x, so every promotion type went with higher unit sales.",
                "The national flyer-and-display result rests on only 285 units, so its size is uncertain: 1.7x to 4.6x.",
                "Those weeks also had deeper price cuts: about 44% off list, against 20% without promotion."]),
        ]),
        "checks": ("Data checks", [
            heading("heading", "Do these numbers match SQL?", "Every quarter, segment and brand row is recalculated in DAX and compared with the tested SQL metrics. All four gaps should be zero."),
            *cards([("Largest sales gap", "Largest sales gap"), ("Largest household gap", "Largest household gap"), ("Largest share gap", "Largest share gap"), ("Largest price gap", "Largest price gap")]),
            visual("qualityTable", "tableEx", (32, 224, 1216, 464), "Known source data issues", {"Values": ["Data quality.Issue", "Data quality.Rows affected", "Data quality.Treatment"]}, grid),
        ]),
    }


def build_report() -> None:
    theme = f"{NAME}Theme.json"
    save(REPORT / "StaticResources" / "RegisteredResources" / theme, {
        "name": theme, "dataColors": [NAVY, ORANGE, "#5B8DB8", "#8A8F98", "#A8562A", "#3E7D6B"],
        "background": "#FFFFFF", "foreground": INK, "tableAccent": NAVY,
        "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK}, "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": INK}}})
    save(REPORT / "definition.pbir", {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                      "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    root = REPORT / "definition"
    base = SCHEMA + "item/report/definition/"
    save(root / "version.json", {"$schema": base + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    save(root / "report.json", {
        "$schema": base + "report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": theme, "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"}, "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": theme, "path": theme, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True}})
    content = pages()
    save(root / "pages" / "pages.json", {"$schema": base + "pagesMetadata/1.0.0/schema.json", "pageOrder": list(content), "activePageName": next(iter(content))})
    for name, (title, visuals) in content.items():
        save(root / "pages" / name / "page.json", {"$schema": base + "page/2.0.0/schema.json", "name": name, "displayName": title,
                                                    "displayOption": "FitToPage", "height": 720, "width": 1280})
        for v in visuals:
            v["name"] = f"{name}_{v['name']}"
            save(root / "pages" / name / "visuals" / v["name"] / "visual.json", v)


def main() -> None:
    for folder in (MODEL, REPORT):
        shutil.rmtree(folder, ignore_errors=True)
    build_model()
    build_report()
    for folder, kind, uid in ((MODEL, "SemanticModel", "6b1f7c1e-52b1-4f0e-9a55-0d5c3f7b2a01"), (REPORT, "Report", "6b1f7c1e-52b1-4f0e-9a55-0d5c3f7b2a02")):
        save(folder / ".platform", {"$schema": SCHEMA + "gitIntegration/platformProperties/2.0.0/schema.json",
                                    "metadata": {"type": kind, "displayName": NAME}, "config": {"version": "2.0", "logicalId": uid}})
    save(HERE / f"{NAME}.pbip", {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                 "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})


if __name__ == "__main__":
    main()
