"""Generate the packaged Tableau workbook (.twbx) as code."""
import uuid
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parents[1]
BI = ROOT / "data" / "bi"
OUT = ROOT / "tableau" / "BreadGrowth.twbx"
NAVY, ORANGE, INK, GREY = "#1F4E79", "#D9822B", "#22303C", "#6B7480"
PANEL = 2469  # Every household in the panel, including those that never bought bread.

SALES, PROMO = "federated.breadsales", "federated.promolift"
SOURCES = {
    SALES: ("Bread sales", "bread_sales.hyper", "sales", {
        "household_id": ("Household ID", "string"), "product_id": ("Product ID", "string"),
        "store_id": ("Store ID", "string"), "week": ("Week", "integer"), "sale_date": ("Sale date", "date"),
        "units": ("Units sold", "real"), "sales": ("Sales", "real"), "list_sales": ("List sales", "real"),
        "manufacturer_id": ("Manufacturer ID", "string"), "brand_type": ("Brand", "string"),
        "segment": ("Segment", "string"), "product_type": ("Product type", "string"),
        "week_start": ("Week start", "date"), "period": ("Quarter", "string")}),
    PROMO: ("Promotion lift", "promo_lift.hyper", "promo_lift", {
        "brand_type": ("Brand", "string"), "promo_type": ("Promotion", "string"),
        "lift_ratio": ("Lift ratio", "real"), "products": ("Products", "integer"),
        "promoted_weeks": ("Promoted weeks", "integer"), "units": ("Promoted units", "integer"),
        "ci_low": ("Interval low", "real"), "ci_high": ("Interval high", "real")}),
}
PRIVATE = "SUM(IF [brand_type] = 'Private' {}THEN [sales] END) / SUM(IF {} THEN [sales] END)"
CALCS = {
    SALES: {
        "total_sales": ("Bread sales", "SUM([sales])", "real", 'c"$"#,##0;-"$"#,##0'),
        "store_brand_share": ("Store-brand share", "SUM(IF [brand_type] = 'Private' THEN [sales] END) / SUM([sales])", "real", "p0.0%"),
        "average_price": ("Average price", "SUM([sales]) / SUM([units])", "real", 'c"$"#,##0.00;-"$"#,##0.00'),
        "penetration": ("Households buying bread", f"COUNTD([household_id]) / {PANEL}", "real", "p0.0%"),
        "share_change": ("Share change, Q1 to Q4",
                         "100 * (" + PRIVATE.format("AND [period] = 'Q4' ", "[period] = 'Q4'") + " - " + PRIVATE.format("AND [period] = 'Q1' ", "[period] = 'Q1'") + ")",
                         "real", 'n+0.0" points";-0.0" points"'),
    },
    PROMO: {
        "lift": ("Unit lift", "AVG([lift_ratio])", "real", 'n0.00"x"'),
        "lift_label": ("Lift with interval", "STR(ROUND(AVG([lift_ratio]), 2)) + 'x  (' + STR(ROUND(AVG([ci_low]), 1)) + ' to ' + STR(ROUND(AVG([ci_high]), 1)) + ')'", "string", None),
    },
}
a = quoteattr
uid = lambda name: "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, "breadgrowth/" + name)).upper() + "}"


def column(source: str, name: str) -> str:
    if name in CALCS[source]:
        caption, formula, kind, fmt = CALCS[source][name]
        role, scale = "measure", "quantitative" if kind == "real" else "nominal"
        extra = f" default-format={a(fmt)}" if fmt else ""
        return (f"<column caption={a(caption)} datatype='{kind}'{extra} name='[{name}]' role='{role}' type='{scale}'>"
                f"<calculation class='tableau' formula={a(formula)} /></column>")
    caption, kind = SOURCES[source][3][name]
    if kind == "real" or name in ("products", "promoted_weeks") or (source == PROMO and name == "units"):
        role, scale = "measure", "quantitative"
    else:
        role, scale = "dimension", "nominal" if kind == "string" else "ordinal"
    return f"<column caption={a(caption)} datatype='{kind}' name='[{name}]' role='{role}' type='{scale}' />"


def instance(source: str, name: str, continuous=False) -> tuple[str, str]:
    """Return the shelf name of a field and the XML that declares it."""
    if name in CALCS[source]:
        suffix, scale = ("qk", "quantitative") if CALCS[source][name][2] == "real" else ("nk", "nominal")
        key, derivation = f"usr:{name}:{suffix}", "User"
    else:
        suffix, scale = ("qk", "quantitative") if continuous else ("nk", "nominal")
        key, derivation = f"none:{name}:{suffix}", "None"
    return (f"[{source}].[{key}]",
            f"<column-instance column='[{name}]' derivation='{derivation}' name='[{key}]' pivot='key' type='{scale}' />")


def datasource(source: str) -> str:
    caption, file, table, fields = SOURCES[source]
    conn = f"hyper.{table.replace('_', '')}"
    palette = "".join(f"<map to='{c}'><bucket>&quot;{b}&quot;</bucket></map>" for b, c in (("National", NAVY), ("Private", ORANGE)))
    return f"""<datasource caption={a(caption)} inline='true' name='{source}' version='18.1'>
<connection class='federated'><named-connections><named-connection caption={a(caption)} name='{conn}'>
<connection authentication='auth-none' author-locale='en_US' class='hyper' dbname='Data/bi/{file}' default-settings='yes' schema='Extract' sslmode='' tablename='{table}' username='tableau_internal_user' />
</named-connection></named-connections>
<relation connection='{conn}' name='{table}' table='[Extract].[{table}]' type='table' /></connection>
<aliases enabled='yes' />
{chr(10).join(column(source, n) for n in [*fields, *CALCS[source]])}
{instance(source, 'brand_type')[1]}
<style><style-rule element='mark'><encoding attr='color' field='[none:brand_type:nk]' type='palette'>{palette}</encoding></style-rule></style>
</datasource>"""


def worksheet(name, source, mark, rows=(), cols=(), text=None, color=None, fill=ORANGE, title=None, sort=None, big=False) -> str:
    used, declared = {}, {}
    for f in [*rows, *cols, *(x for x in (text, color) if x)]:
        shelf, xml = instance(source, f, continuous=f == "week")
        used[f], declared[f] = shelf, xml
    encodings = (f"<color column='{used[color]}' />" if color else "") + (f"<text column='{used[text]}' />" if text else "")
    marks = f"<format attr='mark-labels-show' value='{'true' if text else 'false'}' />"
    if not color:
        marks += f"<format attr='mark-color' value='{INK if big else fill}' />"
    cell = f"<style-rule element='cell'><format attr='font-size' value='22' /><format attr='font-weight' value='bold' /><format attr='text-align' value='center' /></style-rule>" if big else ""
    widths = {"segment": 225, "promo_type": 150, "brand_type": 85}
    headers = "".join(f"<format attr='width' field='{used[f]}' value='{widths[f]}' />" for f in rows if f in widths)
    if headers:
        cell += f"<style-rule element='header'>{headers}</style-rule>"
    ordering = (f"<sort class='computed' column='{used[sort[0]]}' direction='DESC' using='{used[sort[1]]}' />" if sort else "")
    shelf = lambda fields: " / ".join(used[f] for f in fields) if len(fields) < 2 else "(" + " / ".join(used[f] for f in fields) + ")"
    parts = [column(source, f) for f in used]
    # Calculations depend on raw columns, which Tableau expects to see declared too.
    raw = {c for f in used if f in CALCS[source] for c in SOURCES[source][3] if f"[{c}]" in CALCS[source][f][1]} - set(used)
    parts += [column(source, f) for f in sorted(raw)]
    return f"""<worksheet name={a(name)}>
<layout-options><title><formatted-text><run bold='true' fontcolor='{INK}' fontsize='12'>{title or name}</run></formatted-text></title></layout-options>
<table><view><datasources><datasource caption={a(SOURCES[source][0])} name='{source}' /></datasources>
<datasource-dependencies datasource='{source}'>{''.join(parts)}{''.join(declared.values())}</datasource-dependencies>
{ordering}<aggregation value='true' /></view>
<style>{cell}</style>
<panes><pane selection-relaxation-option='selection-relaxation-allow'><view><breakdown value='auto' /></view><mark class='{mark}' />
{f'<encodings>{encodings}</encodings>' if encodings else ''}<style><style-rule element='mark'>{marks}</style-rule></style></pane></panes>
<rows>{shelf(rows)}</rows><cols>{shelf(cols)}</cols></table>
<simple-id uuid='{uid(name)}' /></worksheet>"""


SHEETS = [
    ("Sales total", dict(source=SALES, mark="Text", text="total_sales", title="Bread sales", big=True)),
    ("Share total", dict(source=SALES, mark="Text", text="store_brand_share", title="Store-brand share", big=True)),
    ("Share change", dict(source=SALES, mark="Text", text="share_change", title="Share change, Q1 to Q4", big=True)),
    ("Penetration", dict(source=SALES, mark="Text", text="penetration", title="Homes buying bread", big=True)),
    ("Share trend", dict(source=SALES, mark="Line", rows=["store_brand_share"], cols=["week"], title="Store-brand dollar share by week of 2017")),
    ("Share by segment", dict(source=SALES, mark="Bar", rows=["segment"], cols=["store_brand_share"], text="store_brand_share", sort=("segment", "store_brand_share"), title="Store-brand share by segment")),
    ("Price by segment", dict(source=SALES, mark="Bar", rows=["segment", "brand_type"], cols=["average_price"], text="average_price", color="brand_type", title="Average price paid per package")),
    ("Promotion lift", dict(source=PROMO, mark="Bar", rows=["promo_type", "brand_type"], cols=["lift"], text="lift_label", color="brand_type", title="Unit sales against no promotion, with 95% interval")),
]
# Position on a 100,000-unit grid: x, y, width, height.
LAYOUT = {"Sales total": (0, 8000, 25000, 14000), "Share total": (25000, 8000, 25000, 14000),
          "Share change": (50000, 8000, 25000, 14000), "Penetration": (75000, 8000, 25000, 14000),
          "Share trend": (0, 22000, 50000, 36000), "Share by segment": (50000, 22000, 50000, 36000),
          "Price by segment": (0, 58000, 50000, 36000), "Promotion lift": (50000, 58000, 50000, 36000)}
NOTE = ("Private = store brand; National = all other brands. Lift includes the price cuts that came with promotions. "
        "Source: Complete Journey (CC0), 2,469 US households, 2017.")


def dashboard() -> str:
    style = "<zone-style><format attr='border-style' value='none' /><format attr='margin' value='6' /></zone-style>"
    text = lambda i, box, body, attrs: (f"<zone h='{box[3]}' id='{i}' type-v2='text' w='{box[2]}' x='{box[0]}' y='{box[1]}'>"
                                        f"<formatted-text><run {attrs}>{body}</run></formatted-text>{style}</zone>")
    zones = "".join(f"<zone h='{h}' id='{i}' name={a(n)} w='{w}' x='{x}' y='{y}'>{style}</zone>"
                    for i, (n, (x, y, w, h)) in enumerate(LAYOUT.items(), 10))
    return f"""<dashboard name='Bread category growth'><style /><size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200' />
<zones><zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
{text(2, (0, 0, 100000, 8000), 'Store brands ended the year with more of the bread aisle', f"bold='true' fontcolor='{INK}' fontsize='20'")}
{zones}
{text(3, (0, 94000, 100000, 6000), NOTE, f"fontcolor='{GREY}' fontsize='8'")}
{style}</zone></zones><simple-id uuid='{uid('dashboard')}' /></dashboard>"""


def window(name: str) -> str:
    return f"""<window class='worksheet' name={a(name)}><cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' /><card type='marks' /></strip></edge>
<edge name='top'><strip size='2147483647'><card type='columns' /></strip><strip size='2147483647'><card type='rows' /></strip><strip size='30'><card type='title' /></strip></edge></cards>
<simple-id uuid='{uid('window ' + name)}' /></window>"""


def main() -> None:
    names = [n for n, _ in SHEETS]
    xml = f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2024.3.0 (20243.24.1010.1014)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
<document-format-change-manifest><SetMembershipControl /><SheetIdentifierTracking /><WindowsPersistSimpleIdentifiers /></document-format-change-manifest>
<preferences><preference name='ui.encoding.shelf.height' value='24' /><preference name='ui.shelf.height' value='26' /></preferences>
<datasources>{''.join(datasource(s) for s in SOURCES)}</datasources>
<worksheets>{''.join(worksheet(n, **spec) for n, spec in SHEETS)}</worksheets>
<dashboards>{dashboard()}</dashboards>
<windows source-height='30'><window class='dashboard' maximized='true' name='Bread category growth'><viewpoints>{''.join(f"<viewpoint name={a(n)}><zoom type='entire-view' /></viewpoint>" for n in names)}</viewpoints><active id='-1' /><simple-id uuid='{uid('window dashboard')}' /></window>{''.join(window(n) for n in names)}</windows>
</workbook>
"""
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("BreadGrowth.twb", xml)
        for _, file, *_ in SOURCES.values():
            z.write(BI / file, f"Data/bi/{file}")
    print(f"{OUT.name}: {len(names)} sheets, 1 dashboard")


if __name__ == "__main__":
    main()
