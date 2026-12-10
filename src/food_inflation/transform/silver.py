"""Silver: typed, de-duplicated, one row per month per series.

Casts use the SQL ``try_cast`` so bad values become null instead of failing the job. It works
on Spark 3.5 (Fabric Runtime 1.3) as well as Spark 4.
"""

from __future__ import annotations

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

SILVER_CPI = "silver_cpi_monthly"
SILVER_BASKET = "silver_food_basket_monthly"

# SDMX expenditure codes mapped to the names used downstream.
CPI_SERIES = {"_T": "headline", "CP01": "food"}


def build_silver_cpi(bronze_cpi: DataFrame) -> DataFrame:
    """One row per (month, series) with the index value as a double.

    Rows with a missing or non-numeric value are dropped. If the API ever returns the same
    month twice, the row ingested last wins.
    """
    mapping = F.create_map(*[F.lit(x) for pair in CPI_SERIES.items() for x in pair])
    typed = (
        bronze_cpi.filter(F.col("expenditure").isin(list(CPI_SERIES)))
        .select(
            F.to_date(F.concat(F.col("time_period"), F.lit("-01"))).alias("month"),
            mapping[F.col("expenditure")].alias("series"),
            F.expr("try_cast(obs_value AS DOUBLE)").alias("index_value"),
            F.col("base_per").alias("base_period"),
            F.col("_ingested_at"),
        )
        .filter(F.col("month").isNotNull() & F.col("index_value").isNotNull())
    )
    latest_first = Window.partitionBy("month", "series").orderBy(F.col("_ingested_at").desc())
    return (
        typed.withColumn("_rank", F.row_number().over(latest_first))
        .filter(F.col("_rank") == 1)
        .drop("_rank", "_ingested_at")
    )


def build_silver_basket(bronze_basket: DataFrame) -> DataFrame:
    """One row per month with the basket cost from the latest report that mentions it.

    A month can appear in up to three reports (its own, the next month's and the one a year
    later). PMBEJD occasionally revises figures, so the latest report is treated as the best
    estimate, the way statistical agencies handle vintages. The first published value and the
    size of any revision are kept for transparency.
    """
    typed = bronze_basket.select(
        F.to_date("report_month").alias("report_month"),
        F.to_date("observed_month").alias("month"),
        F.expr("try_cast(basket_cost_zar AS DOUBLE)").alias("basket_cost_zar"),
    ).filter(F.col("month").isNotNull() & F.col("basket_cost_zar").isNotNull())

    by_month = Window.partitionBy("month")
    newest_first = by_month.orderBy(F.col("report_month").desc())
    oldest_first = by_month.orderBy(F.col("report_month").asc())

    return (
        typed.withColumn("first_published_zar", F.first("basket_cost_zar").over(oldest_first))
        .withColumn("report_count", F.count("*").over(by_month))
        .withColumn("_rank", F.row_number().over(newest_first))
        .filter(F.col("_rank") == 1)
        .select(
            "month",
            F.round("basket_cost_zar", 2).alias("basket_cost_zar"),
            F.round("first_published_zar", 2).alias("first_published_zar"),
            F.round(F.col("basket_cost_zar") - F.col("first_published_zar"), 2).alias(
                "revision_zar"
            ),
            F.col("report_month").alias("latest_report_month"),
            "report_count",
        )
    )
