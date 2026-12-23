"""Export one set of files that both Power BI and Tableau read.

Only full weeks are exported, so dashboard totals match the headline metrics.
"""
import json
from pathlib import Path

import duckdb
import pandas as pd
from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, SqlType,
                             TableDefinition, TableName, Telemetry)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "bi"
QUERIES = {
    "sales": """
        select household_id, product_id, store_id, week, sale_date,
               units, round(sales, 2) as sales, round(list_sales, 2) as list_sales
        from fct_bread_sales join dim_week using (week)
        where is_full_week order by week, basket_id, product_id""",
    "product": "select product_id, manufacturer_id, brand_type, segment, product_type from dim_product order by 1",
    "week": "select week, week_start, period from dim_week where is_full_week order by 1",
    "household": "select * from dim_household order by 1",
    "metrics": """
        select period, segment, brand_type, sales, units, list_sales, buying_households,
               dollar_share, unit_share, avg_price, discount_rate, penetration
        from mart_metrics order by 1, 2, 3""",
    "data_quality": "select * from data_quality_log order by 1",
}
TYPES = {"int": SqlType.big_int(), "float": SqlType.double(), "date": SqlType.date(), "str": SqlType.text()}


def kind(series: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date"
    if pd.api.types.is_integer_dtype(series):
        return "int"
    return "float" if pd.api.types.is_float_dtype(series) else "str"


def write_hyper(frames: dict[str, pd.DataFrame], path: Path) -> None:
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,
                      parameters={"log_config": ""}) as hyper, \
            Connection(hyper.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as con:
        con.catalog.create_schema("Extract")
        for name, frame in frames.items():
            kinds = {c: kind(frame[c]) for c in frame}
            table = TableDefinition(TableName("Extract", name),
                                    [TableDefinition.Column(c, TYPES[k]) for c, k in kinds.items()])
            con.catalog.create_table(table)
            data = frame.copy()
            for column, k in kinds.items():
                if k == "date":
                    data[column] = data[column].dt.date
            with Inserter(con, table) as inserter:
                inserter.add_rows(data.astype(object).itertuples(index=False, name=None))
                inserter.execute()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)
    # Six decimals keeps repeated runs identical, so Git only shows real changes.
    frames = {name: con.sql(sql).df() for name, sql in QUERIES.items()}
    for frame in frames.values():
        numeric = frame.select_dtypes("float").columns
        frame[numeric] = frame[numeric].round(6)
    results = json.loads((ROOT / "reports" / "results.json").read_text())
    lift = pd.DataFrame(results["promo_lift"])
    lift[["ci_low", "ci_high"]] = lift.pop("ci95").to_list()
    frames["promo_lift"] = lift
    for name, frame in frames.items():
        frame.to_csv(OUT / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(f"{name}: {len(frame):,} rows")
    # Tableau gets one flat sales table: the same rows with the lookups joined on.
    flat = frames["sales"].merge(frames["product"], on="product_id", validate="m:1") \
                          .merge(frames["week"], on="week", validate="m:1")
    write_hyper({"sales": flat}, OUT / "bread_sales.hyper")
    write_hyper({"promo_lift": lift}, OUT / "promo_lift.hyper")


if __name__ == "__main__":
    main()
