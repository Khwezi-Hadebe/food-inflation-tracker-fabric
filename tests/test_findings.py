from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from food_inflation.charts import build_all
from food_inflation.findings import (
    compute_findings,
    format_rand,
    lead_correlations,
    render_markdown,
)


@pytest.fixture
def fact() -> pd.DataFrame:
    months = pd.date_range("2019-01-01", periods=60, freq="MS")
    t = np.arange(60)
    cpi_food = 100 * np.exp(0.005 * t + 0.02 * np.sin(t / 6))
    # Basket follows the same wave three months earlier, from month 20.
    basket = 4000 * np.exp(0.005 * t + 0.02 * np.sin((t + 3) / 6))
    basket[:20] = np.nan
    frame = pd.DataFrame(
        {
            "month": months,
            "cpi_food_index": cpi_food,
            "cpi_headline_index": 100 * 1.004**t,
            "basket_cost_zar": basket,
        }
    )
    for col, out in [
        ("cpi_food_index", "cpi_food_yoy"),
        ("cpi_headline_index", "cpi_headline_yoy"),
        ("basket_cost_zar", "basket_yoy"),
    ]:
        frame[out] = frame[col] / frame[col].shift(12) - 1
    anchor = frame.loc[20]
    frame["basket_if_cpi_food_zar"] = (
        anchor["basket_cost_zar"] * frame["cpi_food_index"] / anchor["cpi_food_index"]
    )
    return frame


@pytest.fixture
def metrics() -> pd.DataFrame:
    return pd.DataFrame({"series": ["basket_cost_zar"], "holt_mape": [0.01], "drift_mape": [0.03]})


def test_lead_correlation_finds_the_shift(fact: pd.DataFrame) -> None:
    leads = lead_correlations(fact)
    assert leads.idxmax() == 3


def test_compute_findings(fact: pd.DataFrame, metrics: pd.DataFrame) -> None:
    f = compute_findings(fact, metrics)
    assert f.basket_start_month.isoformat() == "2020-09-01"
    assert f.basket_change == pytest.approx(
        fact["basket_cost_zar"].iloc[-1] / fact["basket_cost_zar"].iloc[20] - 1
    )
    assert f.best_lead_months == 3
    assert f.best_lead_correlation >= f.yoy_correlation
    assert list(f.yearly["year"]) == [2021, 2022, 2023]


def test_render_markdown_uses_rand_format(fact: pd.DataFrame, metrics: pd.DataFrame) -> None:
    text = render_markdown(compute_findings(fact, metrics))
    assert text.startswith("# Findings")
    assert "| basket_cost_zar | 1.00% | 3.00% |" in text
    assert "| PMBEJD basket, Sep 2020 | R" in text


def test_rand_uses_south_african_format() -> None:
    assert format_rand(5530.83) == "R5 530,83"
    assert format_rand(0.48) == "R0,48"


def test_charts_are_written(fact: pd.DataFrame, tmp_path: Path) -> None:
    forecast = pd.DataFrame(
        {
            "series": ["basket_cost_zar"] * 3,
            "month": pd.date_range("2024-01-01", periods=3, freq="MS"),
            "forecast": [5000.0, 5010.0, 5020.0],
            "lower_80": [4950.0, 4940.0, 4930.0],
            "upper_80": [5050.0, 5080.0, 5110.0],
        }
    )
    paths = build_all(fact, forecast, tmp_path)
    assert [p.name for p in paths] == [
        "basket_vs_cpi_benchmark.png",
        "yoy_basket_vs_cpi.png",
        "basket_forecast.png",
    ]
    assert all(p.stat().st_size > 10_000 for p in paths)
