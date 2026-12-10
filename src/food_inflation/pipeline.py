"""Runs bronze -> silver -> gold -> forecast. Fabric notebooks call the same step functions."""

from __future__ import annotations

import logging
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession

from food_inflation.config import LakehousePaths
from food_inflation.forecast import build_forecasts
from food_inflation.ingest.cpi import CPI_FILENAME, CPI_SOURCE
from food_inflation.ingest.pmbejd import PMBEJD_SOURCE, POINTS_FILENAME
from food_inflation.transform.bronze import (
    BRONZE_BASKET,
    BRONZE_CPI,
    build_bronze_basket,
    build_bronze_cpi,
)
from food_inflation.transform.delta_io import read_delta, write_delta
from food_inflation.transform.gold import GOLD_DIM_DATE, GOLD_FACT, build_dim_date, build_fact
from food_inflation.transform.silver import (
    SILVER_BASKET,
    SILVER_CPI,
    build_silver_basket,
    build_silver_cpi,
)

log = logging.getLogger(__name__)

GOLD_FORECAST = "gold_forecast"
GOLD_FORECAST_METRICS = "gold_forecast_metrics"
EXPORT_TABLES = (GOLD_FACT, GOLD_FORECAST, GOLD_FORECAST_METRICS)


def _save(df: DataFrame, paths: LakehousePaths, name: str) -> DataFrame:
    write_delta(df, paths.table(name))
    log.info("Wrote %s (%d rows)", name, df.count())
    return df


def run_bronze(spark: SparkSession, paths: LakehousePaths) -> None:
    cpi = build_bronze_cpi(spark, paths.spark_raw_path(CPI_SOURCE, CPI_FILENAME))
    basket = build_bronze_basket(spark, paths.spark_raw_path(PMBEJD_SOURCE, POINTS_FILENAME))
    _save(cpi, paths, BRONZE_CPI)
    _save(basket, paths, BRONZE_BASKET)


def run_silver(spark: SparkSession, paths: LakehousePaths) -> None:
    _save(build_silver_cpi(read_delta(spark, paths.table(BRONZE_CPI))), paths, SILVER_CPI)
    _save(build_silver_basket(read_delta(spark, paths.table(BRONZE_BASKET))), paths, SILVER_BASKET)


def run_gold(spark: SparkSession, paths: LakehousePaths, horizon: int = 12) -> None:
    fact = build_fact(
        read_delta(spark, paths.table(SILVER_CPI)), read_delta(spark, paths.table(SILVER_BASKET))
    )
    _save(fact, paths, GOLD_FACT)

    # The fact table is about a hundred rows, so the forecast runs in pandas on the driver.
    forecasts, metrics = build_forecasts(
        read_delta(spark, paths.table(GOLD_FACT)).toPandas(), horizon
    )
    forecast_df = _save(spark.createDataFrame(forecasts), paths, GOLD_FORECAST)
    _save(spark.createDataFrame(metrics), paths, GOLD_FORECAST_METRICS)

    _save(
        build_dim_date(read_delta(spark, paths.table(GOLD_FACT)), forecast_df), paths, GOLD_DIM_DATE
    )


def export_gold_csvs(spark: SparkSession, paths: LakehousePaths) -> list[Path]:
    """Write small CSV copies of the gold tables for the Excel workbook and README charts."""
    out_dir = paths.export_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name in EXPORT_TABLES:
        target = out_dir / f"{name}.csv"
        read_delta(spark, paths.table(name)).toPandas().to_csv(target, index=False)
        written.append(target)
    log.info("Exported %d gold tables to %s", len(written), out_dir)
    return written


def run_all(spark: SparkSession, paths: LakehousePaths, horizon: int = 12) -> None:
    run_bronze(spark, paths)
    run_silver(spark, paths)
    run_gold(spark, paths, horizon)
    export_gold_csvs(spark, paths)
