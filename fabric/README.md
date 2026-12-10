# Running this in Microsoft Fabric

Everything in this folder is meant to be loaded into a Fabric workspace. I could not create
the workspace from this repo (it needs a Fabric capacity or trial and a work account), so this
is the step-by-step setup. The same Python package runs locally, which is how the logic is
tested.

## What is here

| Path | What it is |
| --- | --- |
| `notebooks/nb_00_run_all.Notebook` | Runs the four notebooks below as one DAG with `notebookutils.notebook.runMultiple` |
| `notebooks/nb_01_ingest_raw.Notebook` | Downloads CPI and the PMBEJD PDFs into `Files/raw` |
| `notebooks/nb_02_bronze.Notebook` | Raw CSVs to `bronze_*` Delta tables |
| `notebooks/nb_03_silver.Notebook` | Typed, de-duplicated `silver_*` tables plus a revision check in Spark SQL |
| `notebooks/nb_04_gold_forecast.Notebook` | `gold_*` tables and the forecast (parameter cell `HORIZON_MONTHS`) |
| `semantic_model/measures.dax` | Every DAX measure and what-if parameter for the report |
| `report/theme.json` | Power BI report theme, generated from `theme/tokens.json` by `make theme` |

The notebooks are in Fabric's Git source format (`notebook-content.py` plus `.platform`), so
they can come in through Git integration or be imported one by one.

## Setup, step by step

1. **Workspace.** Create a workspace on a Fabric capacity or a Fabric trial, for example
   `ws-food-inflation`.
2. **Lakehouse.** New item > Lakehouse, name it `lh_food_inflation`. Leave schemas off (the code
   writes to `Tables/<name>`).
3. **Build the package wheel locally.**
   ```bash
   make wheel      # writes dist/food_inflation-1.0.0-py3-none-any.whl
   ```
4. **Environment.** New item > Environment, name it `env_food_inflation`.
   - Public libraries: add `pypdf` and `httpx` (the only runtime packages Fabric does not ship).
   - Custom libraries: upload the wheel from `dist/`.
   - Publish the environment, then set it as the workspace default (Workspace settings > Data
     Engineering > Environment) or select it in each notebook.

   Fabric already provides PySpark, Delta, pandas, matplotlib and openpyxl. If the wheel's pinned
   versions clash with the runtime, install the wheel without dependencies
   (`%pip install --no-deps`) and rely on the runtime versions.
5. **Notebooks.** Either connect the workspace to this GitHub repo (Workspace settings > Git
   integration, folder `fabric/notebooks`), or use Import > Notebook > From this computer and pick
   each `notebook-content.py`. In every notebook, attach `lh_food_inflation` as the default
   lakehouse.
6. **Run.** Open `nb_00_run_all` and run it. The first run downloads about 75 PDFs and takes a few
   minutes. Check `Tables/` in the lakehouse for the eight tables.
7. **Schedule.** On `nb_00_run_all`, Schedule > monthly, for example on the 28th. PMBEJD publishes
   in the last week of the month; Stats SA CPI comes out around the third Wednesday.
8. **Semantic model.** From the lakehouse, New semantic model, pick the four gold tables, and
   follow `docs/semantic_model.md` for names, relationships and measures.
9. **Report.** Follow `docs/report_build_guide.md` page by page. Import the theme first:
   View > Themes > Browse for themes > `fabric/report/theme.json`.

## Notes and limits

- Internet access from notebooks is on by default in Fabric. If your tenant blocks outbound
  calls, run `make ingest` locally and upload `lakehouse/Files/raw` to the lakehouse `Files/`
  area, then start from `nb_02_bronze`.
- The silver notebook's Spark SQL cell relies on Fabric registering Delta tables written under
  `Tables/`, which it does for lakehouses without schemas.
- No credentials are needed: both sources are public. `.env.example` lists optional Fabric IDs
  only for anyone who later scripts deployments with the Fabric REST API.
