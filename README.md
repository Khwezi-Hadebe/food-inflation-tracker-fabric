# Food Inflation Tracker (Microsoft Fabric)

> Status: ingestion done. The lakehouse pipeline, the forecast and the Excel what-if workbook
> are added in the next milestones.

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
make test-live  # optional: check both live sources still return what the parser expects
```

`lakehouse/` is git-ignored. It mirrors a Fabric lakehouse with `Files/` (raw downloads) and
`Tables/` (Delta tables, from the next milestone).

## Roadmap

- [x] Skeleton, tooling, palette tokens
- [x] Download Stats SA CPI and PMBEJD PDFs, parse the basket cost
- [ ] Bronze, silver and gold Delta tables with PySpark, plus a forecast
- [ ] Fabric notebooks, DAX measures, report build guide, Excel what-if workbook
- [ ] Findings, charts and final write-up
