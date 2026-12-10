"""Command line entry point: ``uv run food-inflation <command>``."""

from __future__ import annotations

import argparse
import logging

import pandas as pd

from food_inflation.budget.scenarios import build_inputs
from food_inflation.budget.workbook import build_workbook
from food_inflation.charts import build_all
from food_inflation.config import DOCS_DIR, OUTPUT_DIR, WORKBOOK_NAME, Settings, load_settings
from food_inflation.findings import compute_findings, render_markdown
from food_inflation.ingest.cpi import download_cpi
from food_inflation.ingest.pmbejd import ingest_pmbejd
from food_inflation.theme import write_powerbi_theme

log = logging.getLogger("food_inflation")


def cmd_paths(settings: Settings) -> None:
    lh = settings.lakehouse
    print(f"Lakehouse root : {lh.python_root}")
    print(f"Raw files      : {lh.python_root / 'Files' / 'raw'}")
    print(f"Delta tables   : {lh.python_root / 'Tables'}")
    print(f"Start month    : {settings.start_month:%Y-%m}")


def cmd_ingest(settings: Settings) -> None:
    """Download both sources into the lakehouse Files/raw area."""
    download_cpi(settings.lakehouse, settings.start_month)
    ingest_pmbejd(settings.lakehouse, settings.start_month, settings.download_delay_seconds)


def cmd_pipeline(settings: Settings) -> None:
    """Build the bronze, silver and gold Delta tables and the forecast with local Spark."""
    from food_inflation.pipeline import run_all
    from food_inflation.spark_session import local_spark

    spark = local_spark()
    try:
        run_all(spark, settings.lakehouse)
    finally:
        spark.stop()


def cmd_workbook(settings: Settings) -> None:
    """Generate the Excel what-if workbook from the gold CSV exports."""
    exports = settings.lakehouse.export_dir()
    fact = pd.read_csv(exports / "gold_fact_food_inflation.csv")
    forecast = pd.read_csv(exports / "gold_forecast.csv")
    target = build_workbook(build_inputs(fact, forecast), OUTPUT_DIR / WORKBOOK_NAME)
    log.info("Saved %s", target)


def cmd_theme(settings: Settings) -> None:
    """Write the Power BI report theme JSON from theme/tokens.json."""
    log.info("Saved %s", write_powerbi_theme())


def cmd_report(settings: Settings) -> None:
    """Regenerate docs/findings.md and the README charts from the gold exports."""
    exports = settings.lakehouse.export_dir()
    fact = pd.read_csv(exports / "gold_fact_food_inflation.csv")
    forecast = pd.read_csv(exports / "gold_forecast.csv")
    metrics = pd.read_csv(exports / "gold_forecast_metrics.csv")
    findings_path = DOCS_DIR / "findings.md"
    findings_path.write_text(render_markdown(compute_findings(fact, metrics)), encoding="utf-8")
    log.info("Saved %s", findings_path)
    for chart in build_all(fact, forecast, DOCS_DIR / "images"):
        log.info("Saved %s", chart)


COMMANDS = {
    "paths": cmd_paths,
    "ingest": cmd_ingest,
    "pipeline": cmd_pipeline,
    "workbook": cmd_workbook,
    "theme": cmd_theme,
    "report": cmd_report,
}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="food-inflation", description=__doc__)
    parser.add_argument("command", choices=sorted(COMMANDS))
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    COMMANDS[args.command](load_settings())


if __name__ == "__main__":
    main()
