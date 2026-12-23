# Bread Category Growth Intelligence

[![Refresh and check](https://github.com/ShivamP63/bread-category-growth-intelligence/actions/workflows/refresh.yml/badge.svg)](https://github.com/ShivamP63/bread-category-growth-intelligence/actions/workflows/refresh.yml)

Store brands ended 2017 with more of the bread aisle than they started with. This project measures where, tests which promotions help, and delivers the same tested numbers to Power BI, Tableau and Excel.

**[Live Tableau dashboard](https://public.tableau.com/app/profile/shivam.pande7472/viz/BreadGrowth/Breadcategorygrowth)** · [One-page memo](reports/memo.md)

It uses real purchases: 1.47 million transactions from 2,469 US grocery households, and 20.9 million promotion records.

![Store-brand share by week](reports/share_trend.png)

## What it found

| Question | Answer |
|---|---|
| Did store brands gain? | Yes: 33.9% to 37.6% of bread dollars from Q1 to Q4 (+3.7 points, 95% interval +1.7 to +5.8), with a mid-year peak of 39.6% |
| Is it just a change in mix? | No: 3.2 of the 3.7 points came from gains inside segments |
| Which promotion went with the biggest lift? | Flyer plus display: 2.4x normal unit sales for national brands, 1.5x for store brands |
| Do shoppers switch? | Slowly: 72% of mostly-national households stayed that way, and 4% moved fully to store brands |

The [one-page memo](reports/memo.md) covers recommendations and limits.

## Dashboards

**Tableau:** one page for sales and marketing. [Open the live dashboard](https://public.tableau.com/app/profile/shivam.pande7472/viz/BreadGrowth/Breadcategorygrowth).

[![Tableau dashboard](screenshots/tableau-dashboard.jpg)](https://public.tableau.com/app/profile/shivam.pande7472/viz/BreadGrowth/Breadcategorygrowth)

**Power BI:** category overview with a segment filter.

![Power BI category overview](screenshots/power-bi-overview.jpg)

**Power BI:** promotion results with their uncertainty.

![Power BI promotions page](screenshots/power-bi-promotions.jpg)

## Proof that the numbers agree

This Power BI page recalculates every quarter, segment and brand row in DAX and compares it with the tested SQL. All four gaps are zero.

![Power BI data checks page](screenshots/power-bi-data-checks.jpg)

| Evidence | What it shows |
|---|---|
| [Test results](docs/test-results.txt) | 23 SQL data tests and 5 reconciliation tests passing |
| [Power BI star schema](screenshots/power-bi-model.jpg) | One sales table joined to product, week and household |
| [Statistical results](reports/results.json) | Every estimate with its 95% interval |
| [GitHub Actions](../../actions) | A full rebuild from the source files on every change |

## How it works

```mermaid
flowchart LR
    A[Public source files] --> B[Python extract<br/>pinned version, row checks]
    B --> C[dbt on DuckDB<br/>star schema, 23 data tests]
    C --> D[mart_metrics<br/>one definition per metric]
    C --> E[Python statistics<br/>95% intervals]
    D --> F[Shared BI files]
    E --> F
    F --> G[Power BI]
    F --> H[Tableau]
    F --> I[Excel]
    G & H & I --> J[Reconciliation tests]
```

| Part | Where |
|---|---|
| SQL models and tests | [`dbt/`](dbt) |
| Statistics | [`analysis/analyze.py`](analysis/analyze.py) |
| Power BI project, generated as code | [`powerbi/`](powerbi) |
| Tableau workbook, generated as code | [`tableau/`](tableau) |
| Excel summary | [`reports/bread_category_summary.xlsx`](reports/bread_category_summary.xlsx) |
| Metric definitions | [`docs/metrics.md`](docs/metrics.md) |
| How AI-written code was checked | [`docs/checking-ai-output.md`](docs/checking-ai-output.md) |

## Run it

Needs Python 3.13. The first run downloads about 40 MB.

```bash
pip install -r requirements.txt
python run_all.py
```

- **Power BI:** open [`powerbi/BreadGrowth.pbix`](powerbi/BreadGrowth.pbix), which includes the data. `BreadGrowth.pbip` is the same report as code; select **Refresh** after opening it and choose anonymous access.
- **Tableau:** open [`tableau/BreadGrowth.twbx`](tableau/BreadGrowth.twbx) in the free Tableau Public app. Tested in version 2026.3.
- **Excel:** `python reports/build_excel.py` rebuilds the summary. Open and save it once so the formulas calculate.

## Data problems handled

| Issue | Rows | Treatment |
|---|---:|---|
| Sales with no matching product | 4,836 | Left out: brand and category are unknown |
| Bread rows with zero units or zero sales | 81 | Left out of sales and price metrics |
| Bread promotion keys listed more than once | 176 | Merged, so joins cannot multiply sales |
| Bread sales in partial weeks 1 and 53 | 855 | Left out of trends and headline metrics |
| Stores with no promotion tracking | 345 | Left out of promotion analysis |

## Limits

This is one US retailer in 2017. Promotions were not randomly assigned, so lift is an association that includes the price cut. One year of data cannot separate a trend from a season.

## Data source

[Complete Journey](https://github.com/bradleyboehmke/completejourney), published by 84.51° and packaged by Brad Boehmke and Steven Mortimer under CC0.
