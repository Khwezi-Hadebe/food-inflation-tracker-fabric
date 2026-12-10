# Food Inflation Tracker (Microsoft Fabric)

> Status: project skeleton. Ingestion, the lakehouse pipeline, the forecast and the Excel
> what-if workbook are added in the next milestones.

I am building a small food inflation tracker for South Africa that puts two views of food
prices side by side:

- **Stats SA Consumer Price Index (CPI)**: the official headline index and the "food and
  non-alcoholic beverages" index.
- **PMBEJD Household Affordability Index**: the monthly cost of a 44-item food basket bought by
  women living on low incomes, tracked by the Pietermaritzburg Economic Justice & Dignity group.

The plan is a Fabric lakehouse (PySpark notebooks writing Delta tables), a Power BI report on
top, a simple forecast, and an Excel workbook where a household can test "what if food prices
rise by X%" against their own budget.

## Tech stack

| Layer | Tool |
| --- | --- |
| Lakehouse and pipeline | Microsoft Fabric: PySpark notebooks, Delta tables (run locally with PySpark 4.2 and delta-spark) |
| Semantic model and report | DAX measures, Power BI report in Fabric |
| What-if analysis | Excel workbook generated with Python (openpyxl) |
| Tooling | Python 3.12, uv, pytest, ruff, Make |

## Run it locally

Prerequisites: [uv](https://docs.astral.sh/uv/) and Java 17 or newer (for local Spark).

```bash
make setup   # create .venv with pinned dependencies
make test    # run the tests
make paths   # show where the local lakehouse folder will be
```

## Roadmap

- [x] Skeleton, tooling, palette tokens
- [ ] Download Stats SA CPI and PMBEJD PDFs, parse the basket cost
- [ ] Bronze, silver and gold Delta tables with PySpark, plus a forecast
- [ ] Fabric notebooks, DAX measures, report build guide, Excel what-if workbook
- [ ] Findings, charts and final write-up
