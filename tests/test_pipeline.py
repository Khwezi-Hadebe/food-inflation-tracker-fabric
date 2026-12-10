"""End to end: tiny raw files in a temporary lakehouse -> Delta tables -> CSV exports."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from pyspark.sql import SparkSession

from food_inflation.config import LakehousePaths
from food_inflation.pipeline import run_all
from food_inflation.transform.delta_io import read_delta

pytestmark = pytest.mark.spark

SDMX_HEADER = "STRUCTURE,EXPENDITURE,Expenditure,TIME_PERIOD,Time period,OBS_VALUE,BASE_PER\n"


def write_raw_files(paths: LakehousePaths, months: int = 30) -> None:
    periods = pd.period_range("2022-01", periods=months, freq="M")
    cpi_lines = [SDMX_HEADER]
    for i, p in enumerate(periods):
        cpi_lines.append(f"DATAFLOW,_T,Total,{p},,{150 * 1.004**i:.4f},2015\n")
        cpi_lines.append(
            f'DATAFLOW,CP01,"Food and non-alcoholic beverages",{p},,{170 * 1.006**i:.4f},2015\n'
        )
    cpi_dir = paths.raw_dir("cpi")
    cpi_dir.mkdir(parents=True)
    (cpi_dir / "oecd_cpi_zaf.csv").write_text("".join(cpi_lines))

    basket_lines = ["report_month,observed_month,basket_cost_zar,relation\n"]
    for i, p in enumerate(periods[6:]):
        month = p.to_timestamp().date()
        basket_lines.append(f"{month},{month},{4500 * 1.007**i:.2f},current\n")
    pmbejd_dir = paths.raw_dir("pmbejd")
    pmbejd_dir.mkdir(parents=True)
    (pmbejd_dir / "basket_points.csv").write_text("".join(basket_lines))


def test_run_all_builds_every_table(spark: SparkSession, tmp_path: Path) -> None:
    paths = LakehousePaths.local(tmp_path)
    write_raw_files(paths)

    run_all(spark, paths, horizon=6)

    assert read_delta(spark, paths.table("silver_cpi_monthly")).count() == 60
    assert read_delta(spark, paths.table("silver_food_basket_monthly")).count() == 24
    fact = pd.read_csv(paths.export_dir() / "gold_fact_food_inflation.csv")
    assert len(fact) == 30
    assert fact["cpi_food_yoy"].dropna().round(4).eq(round(1.006**12 - 1, 4)).all()
    forecast = pd.read_csv(paths.export_dir() / "gold_forecast.csv")
    assert len(forecast) == 12  # 6 months x 2 series
    dim = read_delta(spark, paths.table("gold_dim_date"))
    assert dim.count() == 36  # 30 actual months + 6 forecast months
