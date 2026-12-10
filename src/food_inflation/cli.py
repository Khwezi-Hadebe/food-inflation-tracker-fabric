"""Command line entry point: ``uv run food-inflation <command>``."""

from __future__ import annotations

import argparse
import logging

from food_inflation.config import Settings, load_settings
from food_inflation.ingest.cpi import download_cpi
from food_inflation.ingest.pmbejd import ingest_pmbejd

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


COMMANDS = {
    "paths": cmd_paths,
    "ingest": cmd_ingest,
    "pipeline": cmd_pipeline,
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
