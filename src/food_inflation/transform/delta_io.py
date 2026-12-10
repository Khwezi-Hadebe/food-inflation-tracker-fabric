"""Thin helpers for reading and writing Delta tables by path."""

from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession


def write_delta(df: DataFrame, path: str) -> None:
    """Overwrite a Delta table, allowing the schema to change between runs.

    The tables are small and fully rebuilt each run, so overwrite is simpler and safer than
    merge here.
    """
    (df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(path))


def read_delta(spark: SparkSession, path: str) -> DataFrame:
    return spark.read.format("delta").load(path)
