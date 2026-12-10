"""Bronze: raw files loaded as-is (all strings) with lineage columns added."""

from __future__ import annotations

import csv

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

BRONZE_CPI = "bronze_cpi_raw"
BRONZE_BASKET = "bronze_pmbejd_basket_points"


def read_raw_csv(spark: SparkSession, path: str) -> DataFrame:
    """Read a CSV without type inference, so bronze keeps exactly what the source sent."""
    return (
        spark.read.option("header", "true")
        .option("inferSchema", "false")
        .option("multiLine", "true")
        .option("escape", '"')
        .csv(path)
    )


def clean_column_names(names: list[str]) -> list[str]:
    """Make column names Delta friendly (lower snake case, no spaces).

    The SDMX "with labels" CSV pairs each code column with a label column, e.g.
    ``EXPENDITURE`` and ``Expenditure``. Both would become ``expenditure``, so the second one
    gets a ``_label`` suffix.
    """
    seen: set[str] = set()
    cleaned = []
    for original in names:
        name = original.strip().lower().replace(" ", "_").replace("-", "_")
        if name in seen:
            name = f"{name}_label"
        seen.add(name)
        cleaned.append(name)
    return cleaned


def read_header(spark: SparkSession, path: str) -> list[str]:
    """Read the CSV header as written. Spark's own CSV reader renames case-insensitive
    duplicates (``expenditure14``), which would lose the code/label distinction."""
    first_line = spark.read.text(path).first()
    if first_line is None:
        raise ValueError(f"{path} is empty")
    return next(csv.reader([first_line.value]))


def add_lineage(df: DataFrame, source_name: str) -> DataFrame:
    return df.withColumn("_source", F.lit(source_name)).withColumn(
        "_ingested_at", F.current_timestamp()
    )


def build_bronze_cpi(spark: SparkSession, raw_path: str) -> DataFrame:
    raw = read_raw_csv(spark, raw_path)
    renamed = raw.toDF(*clean_column_names(read_header(spark, raw_path)))
    return add_lineage(renamed, "oecd_sdmx_stats_sa_cpi")


def build_bronze_basket(spark: SparkSession, raw_path: str) -> DataFrame:
    return add_lineage(read_raw_csv(spark, raw_path), "pmbejd_household_affordability_index")
