from __future__ import annotations

from datetime import date, datetime

import pytest
from pyspark.sql import DataFrame, SparkSession

from food_inflation.transform.bronze import clean_column_names
from food_inflation.transform.gold import build_dim_date, build_fact, with_change
from food_inflation.transform.silver import build_silver_basket, build_silver_cpi

pytestmark = pytest.mark.spark


def rows_by_month(df: DataFrame) -> dict[date, dict]:
    return {r["month"]: r.asDict() for r in df.collect()}


def test_clean_column_names_keeps_code_and_label_apart() -> None:
    names = ["EXPENDITURE", "Expenditure", "TIME_PERIOD", "Time period", "OBS_VALUE"]
    assert clean_column_names(names) == [
        "expenditure",
        "expenditure_label",
        "time_period",
        "time_period_label",
        "obs_value",
    ]


def test_silver_cpi_types_maps_and_dedupes(spark: SparkSession) -> None:
    earlier, later = datetime(2026, 1, 1), datetime(2026, 1, 2)
    bronze = spark.createDataFrame(
        [
            ("_T", "2024-01", "150.0", "2015", earlier),
            ("_T", "2024-01", "151.0", "2015", later),  # re-ingested, should win
            ("CP01", "2024-01", "170.5", "2015", earlier),
            ("CP01", "2024-02", "NaN-ish", "2015", earlier),  # not a number, dropped
            ("CP02", "2024-01", "99.0", "2015", earlier),  # alcohol, not tracked
        ],
        "expenditure string, time_period string, obs_value string, base_per string, _ingested_at timestamp",
    )
    result = {
        (r["month"], r["series"]): r["index_value"] for r in build_silver_cpi(bronze).collect()
    }
    assert result == {
        (date(2024, 1, 1), "headline"): 151.0,
        (date(2024, 1, 1), "food"): 170.5,
    }


def test_silver_basket_prefers_latest_report_and_tracks_revision(spark: SparkSession) -> None:
    bronze = spark.createDataFrame(
        [
            ("2020-09-01", "2020-09-01", "3783.16", "current"),
            ("2020-10-01", "2020-09-01", "3856.34", "prior_month"),
            ("2021-09-01", "2020-09-01", "3856.34", "prior_year"),
            ("2020-10-01", "2020-10-01", "3916.72", "current"),
        ],
        "report_month string, observed_month string, basket_cost_zar string, relation string",
    )
    rows = rows_by_month(build_silver_basket(bronze))
    sept = rows[date(2020, 9, 1)]
    assert sept["basket_cost_zar"] == pytest.approx(3856.34)
    assert sept["first_published_zar"] == pytest.approx(3783.16)
    assert sept["revision_zar"] == pytest.approx(73.18)
    assert sept["report_count"] == 3
    assert sept["latest_report_month"] == date(2021, 9, 1)
    assert rows[date(2020, 10, 1)]["revision_zar"] == 0


def test_with_change_compares_calendar_months_and_leaves_gaps_null(spark: SparkSession) -> None:
    df = spark.createDataFrame(
        [(date(2024, 1, 1), 100.0), (date(2024, 2, 1), 110.0), (date(2024, 4, 1), 121.0)],
        "month date, value double",
    )
    rows = rows_by_month(with_change(df, "value", 1, "mom"))
    assert rows[date(2024, 1, 1)]["mom"] is None
    assert rows[date(2024, 2, 1)]["mom"] == pytest.approx(0.1)
    assert rows[date(2024, 4, 1)]["mom"] is None  # March is missing, so no comparison


def test_fact_combines_sources_and_anchors_benchmark(spark: SparkSession) -> None:
    months = [date(2023, m, 1) for m in range(1, 13)] + [date(2024, 1, 1), date(2024, 2, 1)]
    cpi_rows = []
    for i, m in enumerate(months):
        cpi_rows.append((m, "headline", 100.0 + i))
        cpi_rows.append((m, "food", 200.0 * (1.01**i)))
    silver_cpi = spark.createDataFrame(cpi_rows, "month date, series string, index_value double")
    silver_basket = spark.createDataFrame(
        [
            (date(2023, 1, 1), 4000.0, 0.0),
            (date(2024, 1, 1), 4500.0, 0.0),
            (date(2024, 3, 1), 4550.0, 0.0),
        ],
        "month date, basket_cost_zar double, revision_zar double",
    )

    rows = rows_by_month(build_fact(silver_cpi, silver_basket))

    jan_24 = rows[date(2024, 1, 1)]
    assert jan_24["basket_yoy"] == pytest.approx(0.125)
    assert jan_24["cpi_food_yoy"] == pytest.approx(1.01**12 - 1, abs=1e-5)
    assert jan_24["basket_vs_cpi_food_gap"] == pytest.approx(0.125 - (1.01**12 - 1), abs=1e-4)
    # Benchmark: R4000 in Jan 2023 grown with food CPI.
    assert jan_24["basket_if_cpi_food_zar"] == pytest.approx(4000 * 1.01**12, abs=0.01)
    # March 2024 has a basket value but no CPI yet: the full outer join keeps it.
    assert rows[date(2024, 3, 1)]["cpi_food_index"] is None
    assert rows[date(2024, 3, 1)]["basket_cost_zar"] == 4550.0


def test_dim_date_is_contiguous(spark: SparkSession) -> None:
    a = spark.createDataFrame([(date(2024, 11, 1),)], "month date")
    b = spark.createDataFrame([(date(2025, 2, 1),)], "month date")
    dim = build_dim_date(a, b).collect()
    assert [r["year_month"] for r in dim] == ["2024-11", "2024-12", "2025-01", "2025-02"]
    assert dim[2]["year_month_key"] == 202501
    assert dim[2]["quarter"] == 1
