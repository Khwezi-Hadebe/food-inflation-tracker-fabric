"""Spark session for local runs. In Fabric, notebooks already have a ``spark`` session."""

from __future__ import annotations

from typing import TYPE_CHECKING

from food_inflation.config import PROJECT_ROOT

if TYPE_CHECKING:
    from pyspark.sql import SparkSession


def local_spark(app_name: str = "food-inflation") -> SparkSession:
    """Start a small local Spark session with Delta Lake enabled.

    The Delta jars are resolved by Ivy into ``.ivy2/`` inside the project on first use.
    """
    from delta import configure_spark_with_delta_pip
    from pyspark.sql import SparkSession

    builder = (
        SparkSession.builder.master("local[2]")
        .appName(app_name)
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"
        )
        .config("spark.jars.ivy", str(PROJECT_ROOT / ".ivy2"))
        .config("spark.sql.shuffle.partitions", "2")
        # Tables here are tiny; Delta's default of 50 snapshot partitions only adds overhead.
        .config("spark.databricks.delta.snapshotPartitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
    )
    spark = configure_spark_with_delta_pip(builder).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark
