# Next steps (manual)

What I still have to do by hand, and what could not be verified from this machine.

## 1. Accounts and access

- [ ] Get access to Microsoft Fabric: a Fabric trial (needs a work or school Microsoft account,
      not a personal one) or a workspace on an existing capacity. No credit card should be needed
      for the trial; do not buy a capacity for this project.
- [ ] No API keys are needed. Both data sources (OECD SDMX and pmbejd.org.za) are public.
      `.env.example` lists optional Fabric workspace and lakehouse IDs only for later REST API
      automation; never commit a real `.env`.

## 2. Run locally once before pushing (optional but quick)

```bash
make setup
make all     # downloads data, builds Delta tables, workbook, findings and charts
make test
```

If the numbers in `docs/findings.md` change (new PMBEJD or CPI month), update the Findings
section of the README to match.

## 3. Set up Fabric (follow `fabric/README.md`)

- [ ] Create workspace `ws-food-inflation` and lakehouse `lh_food_inflation` (schemas off).
- [ ] `make wheel`, then create Environment `env_food_inflation`: public libraries `pypdf` and
      `httpx`, custom library `dist/food_inflation-1.0.0-py3-none-any.whl`. Publish it.
- [ ] Import or Git-sync the five notebooks in `fabric/notebooks/`; attach the lakehouse and
      environment to each.
- [ ] Run `nb_00_run_all`. Confirm eight tables appear under `Tables/`.
- [ ] Schedule `nb_00_run_all` monthly (around the 28th).

## 4. Build the semantic model and report

- [ ] Create the Direct Lake semantic model from the four gold tables, rename tables, add the
      two relationships and paste the measures from `fabric/semantic_model/measures.dax`
      (see `docs/semantic_model.md`).
- [ ] Create the three what-if parameters (Modeling > New parameter > Numeric range) with the
      ranges in the DAX file.
- [ ] Import `fabric/report/theme.json`, then build the four pages in
      `docs/report_build_guide.md`.

## 5. Screenshots

- [ ] Capture the 11 screenshots listed in `docs/screenshots/README.md`, save them in
      `docs/screenshots/`, and add the best three (lakehouse tables, report overview, what-if
      page) to the README.

## 6. Things I could not verify here

- **The Fabric notebooks have not run in Fabric.** They are valid Python, their imports are
  checked by `tests/test_fabric_artifacts.py`, and every function they call runs locally on
  PySpark 4.2 with Delta. Fabric-specific parts that are untested: the `/lakehouse/default`
  mount, relative `Files/` and `Tables/` paths, table registration for the Spark SQL cell, and
  `notebookutils.notebook.runMultiple`.
- **Fabric runtime versions.** Fabric Runtime 1.3 uses Spark 3.5. The code avoids Spark 4-only
  APIs (it uses SQL `try_cast`), but run it once to be sure. If the wheel's pinned pandas or
  pyarrow clash with the runtime, install the wheel with `--no-deps`.
- **DAX measures** are checked only statically (every referenced measure exists). They have not
  been evaluated in Power BI. Watch `Forecast Basket YoY In 12 Months %` and the `EDATE`-based
  YoY measures at year level.
- **The Excel workbook** was checked with the `formulas` Python evaluator, not opened in Excel.
  Open it once in Excel to confirm the dropdown, conditional formatting and charts render as
  intended, and that the Sora/Segoe UI font fallback looks fine on your machine.
- **Network-dependent tests** (`make test-live`) passed on 10 December 2026. The PMBEJD site or
  the OECD dataflow can change.

## 7. Push

Five milestone commits are ready on `main`. Push them one at a time:

```bash
git log --oneline --reverse                 # five commits, oldest first
git push origin <sha>:refs/heads/main       # repeat for each commit, oldest first
```
