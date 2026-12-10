# Food Inflation Tracker (Microsoft Fabric)

> Status: pipeline, forecast, Fabric notebooks, DAX model and Excel what-if workbook are done.
> Findings and charts come in the final milestone.

I am building a small food inflation tracker for South Africa that puts two views of food
prices side by side:

- **Stats SA Consumer Price Index (CPI)**: the official headline index and the "food and
  non-alcoholic beverages" index.
- **PMBEJD Household Affordability Index**: the monthly cost of a 44-item food basket bought by
  women living on low incomes, tracked by the Pietermaritzburg Economic Justice & Dignity group.

The plan is a Fabric lakehouse (PySpark notebooks writing Delta tables), a Power BI report on
top, a simple forecast, and an Excel workbook where a household can test "what if food prices
rise by X%" against their own budget.

## Data sources

| Source | What I use | How it is fetched |
| --- | --- | --- |
| Stats SA CPI (P0141) | Headline CPI and food and non-alcoholic beverages CPI, monthly, index 2015 = 100 | OECD SDMX API (`DF_PRICES_C2018_ALL`), which republishes the Stats SA series. Stats SA's own site sits behind bot protection that blocks scripted downloads. |
| PMBEJD Household Affordability Index | Average cost of the household food basket (all areas), monthly, rand | The index page lists one PDF per month. I download them and parse the basket cost with pypdf. |

Two things I learned while building the ingestion:

- **PMBEJD changed its basket in September 2020.** Before that the index priced a 38-item basket
  in Pietermaritzburg only (about R3 200). From September 2020 it is a 44-item basket averaged
  across Johannesburg, Durban, Cape Town, Pietermaritzburg, Springbok and later Mtubatuba and
  Mthatha. I only track the national basket, so the series starts in September 2020.
- **Each report contains three data points, not one.** The month-on-month and year-on-year
  sentences give the current month, the previous month and the same month last year. That lets
  me cross-check reports against each other, and it showed that PMBEJD revised September 2020
  from R3 783,16 to R3 856,34 in later reports.

## Lakehouse tables

| Layer | Table | Grain | Notes |
| --- | --- | --- | --- |
| Bronze | `bronze_cpi_raw` | one row per SDMX observation | all strings, plus `_source` and `_ingested_at` |
| Bronze | `bronze_pmbejd_basket_points` | one row per (report, month mentioned) | all strings |
| Silver | `silver_cpi_monthly` | month x series (`headline`, `food`) | typed with `try_cast`, de-duplicated |
| Silver | `silver_food_basket_monthly` | month | latest report wins; keeps first published value and revision |
| Gold | `gold_fact_food_inflation` | month | both CPI indices, basket cost, MoM and YoY, gap, CPI-food benchmark |
| Gold | `gold_forecast` | series x future month | Holt forecast, 80% band, implied YoY |
| Gold | `gold_forecast_metrics` | series | 12-month holdout MAPE for Holt and a drift baseline |
| Gold | `gold_dim_date` | month | contiguous calendar over actuals and forecast |

Growth rates are stored as fractions (0.045 = 4.5%). YoY and MoM use a self-join on calendar
month rather than `lag()`, so a missing month gives a null instead of a wrong comparison.

The forecast is Holt's linear trend method on the log of each series, with the two smoothing
weights picked by grid search. It is small and explainable on purpose. A 12-month holdout
backtest compares it with a naive "carry on at the average step" baseline.

## Fabric and Power BI

The Fabric side lives in [`fabric/`](fabric/README.md): five notebooks in Fabric's Git source
format that call the same package functions, the DAX measures, and a Power BI theme generated
from the palette tokens. [`docs/semantic_model.md`](docs/semantic_model.md) describes the Direct
Lake model and [`docs/report_build_guide.md`](docs/report_build_guide.md) builds the report page
by page.

## Excel what-if workbook

`outputs/household_food_budget_what_if.xlsx` is generated from the gold tables. Change the
orange cells on Inputs (household size, income, other costs, a Low/Base/High/Custom food
inflation scenario) and the Projection, results cards and Sensitivity grid recalculate with
live Excel formulas over named cells. The scenarios come from the data: the lowest basket YoY in
the last two years, the forecast, and the 2022 peak.

## Tech stack

| Layer | Tool |
| --- | --- |
| Ingestion | Python, httpx, pypdf |
| Lakehouse and pipeline | Microsoft Fabric: PySpark notebooks, Delta tables (run locally with PySpark 4.2 and delta-spark) |
| Semantic model and report | DAX measures, Power BI report in Fabric |
| What-if analysis | Excel workbook generated with Python (openpyxl) |
| Tooling | Python 3.12, uv, pytest, ruff, Make |

## Run it locally

Prerequisites: [uv](https://docs.astral.sh/uv/) and Java 17 or newer (for local Spark).

```bash
make setup    # create .venv with pinned dependencies
make test     # offline tests (HTTP is mocked)
make ingest   # download CPI and about 75 PMBEJD PDFs into lakehouse/Files/raw
make pipeline # bronze -> silver -> gold Delta tables and forecast, with local Spark
make workbook # regenerate the Excel what-if workbook from the gold exports
make wheel    # build the package wheel for a Fabric Environment
make test-live  # optional: check both live sources still return what the parser expects
```

`lakehouse/` is git-ignored. It mirrors a Fabric lakehouse with `Files/` (raw downloads and
CSV exports) and `Tables/` (Delta tables). The first `make pipeline` downloads the Delta jars
into `.ivy2/` inside the project.

## Roadmap

- [x] Skeleton, tooling, palette tokens
- [x] Download Stats SA CPI and PMBEJD PDFs, parse the basket cost
- [x] Bronze, silver and gold Delta tables with PySpark, plus a forecast
- [x] Fabric notebooks, DAX measures, report build guide, Excel what-if workbook
- [ ] Findings, charts and final write-up
