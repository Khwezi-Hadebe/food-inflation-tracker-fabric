"""Gold: the monthly fact table and the date dimension the Power BI model uses.

Growth rates are stored as decimal fractions (0.045 means 4.5%) so DAX can format them.
"""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

GOLD_FACT = "gold_fact_food_inflation"
GOLD_DIM_DATE = "gold_dim_date"


def pivot_cpi(silver_cpi: DataFrame) -> DataFrame:
    """Turn (month, series, index_value) rows into one row per month."""
    return (
        silver_cpi.groupBy("month")
        .pivot("series", ["headline", "food"])
        .agg(F.first("index_value"))
        .withColumnRenamed("headline", "cpi_headline_index")
        .withColumnRenamed("food", "cpi_food_index")
    )


def with_change(df: DataFrame, value_col: str, months_back: int, out_col: str) -> DataFrame:
    """Add ``value / value(months_back earlier) - 1``.

    A self-join on calendar month is used instead of ``lag()`` so a missing month gives a null
    rather than silently comparing against the wrong month.
    """
    prior = df.select(
        F.add_months("month", months_back).alias("month"), F.col(value_col).alias("_prior")
    )
    return (
        df.join(prior, on="month", how="left")
        .withColumn(out_col, F.round(F.col(value_col) / F.col("_prior") - 1, 5))
        .drop("_prior")
    )


def with_cpi_food_benchmark(df: DataFrame) -> DataFrame:
    """Add what the basket would cost if it had risen exactly in line with food CPI.

    Anchored on the first month that has a basket cost and a food CPI value.
    """
    anchor = (
        df.filter(F.col("basket_cost_zar").isNotNull() & F.col("cpi_food_index").isNotNull())
        .orderBy("month")
        .limit(1)
        .select(
            F.col("basket_cost_zar").alias("_anchor_basket"),
            F.col("cpi_food_index").alias("_anchor_cpi"),
        )
    )
    return (
        df.crossJoin(anchor)
        .withColumn(
            "basket_if_cpi_food_zar",
            F.round(F.col("_anchor_basket") * F.col("cpi_food_index") / F.col("_anchor_cpi"), 2),
        )
        .drop("_anchor_basket", "_anchor_cpi")
    )


def build_fact(silver_cpi: DataFrame, silver_basket: DataFrame) -> DataFrame:
    basket = silver_basket.select("month", "basket_cost_zar", "revision_zar")
    df = pivot_cpi(silver_cpi).join(basket, on="month", how="full_outer")
    df = with_change(df, "cpi_headline_index", 12, "cpi_headline_yoy")
    df = with_change(df, "cpi_food_index", 12, "cpi_food_yoy")
    df = with_change(df, "cpi_food_index", 1, "cpi_food_mom")
    df = with_change(df, "basket_cost_zar", 12, "basket_yoy")
    df = with_change(df, "basket_cost_zar", 1, "basket_mom")
    df = with_cpi_food_benchmark(df)
    df = df.withColumn(
        "basket_vs_cpi_food_gap", F.round(F.col("basket_yoy") - F.col("cpi_food_yoy"), 5)
    )
    return df.select(
        "month",
        "cpi_headline_index",
        "cpi_food_index",
        "cpi_headline_yoy",
        "cpi_food_yoy",
        "cpi_food_mom",
        "basket_cost_zar",
        "basket_mom",
        "basket_yoy",
        "basket_vs_cpi_food_gap",
        "basket_if_cpi_food_zar",
        "revision_zar",
    ).orderBy("month")


def build_dim_date(*month_frames: DataFrame) -> DataFrame:
    """A contiguous month calendar covering every month in the given frames."""
    months = month_frames[0].select("month")
    for frame in month_frames[1:]:
        months = months.unionByName(frame.select("month"))
    bounds = months.agg(F.min("month").alias("lo"), F.max("month").alias("hi"))
    calendar = bounds.select(
        F.explode(F.sequence("lo", "hi", F.expr("interval 1 month"))).alias("month")
    )
    return calendar.select(
        "month",
        F.year("month").alias("year"),
        F.quarter("month").alias("quarter"),
        F.month("month").alias("month_number"),
        F.date_format("month", "MMM").alias("month_short"),
        F.date_format("month", "yyyy-MM").alias("year_month"),
        (F.year("month") * 100 + F.month("month")).alias("year_month_key"),
    ).orderBy("month")
