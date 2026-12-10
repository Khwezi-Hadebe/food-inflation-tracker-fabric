import numpy as np
import pandas as pd
import pytest

from food_inflation.forecast import (
    backtest,
    build_forecasts,
    drift_forecast,
    fit_holt,
    forecast_series,
    mape,
)


def monthly(values: np.ndarray, start: str = "2020-01-01") -> pd.Series:
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"))


def test_holt_recovers_steady_growth_on_log_scale() -> None:
    log_values = np.log(100 * 1.005 ** np.arange(60))
    fit = fit_holt(log_values)
    assert fit.trend == pytest.approx(np.log(1.005), rel=1e-3)


def test_fit_holt_needs_enough_points() -> None:
    with pytest.raises(ValueError):
        fit_holt(np.array([1.0, 2.0, 3.0]))


def test_drift_forecast_continues_average_step() -> None:
    assert drift_forecast(np.array([1.0, 2.0, 3.0]), 2).tolist() == [4.0, 5.0]


def test_mape() -> None:
    assert mape(np.array([100.0, 200.0]), np.array([110.0, 180.0])) == pytest.approx(0.1)


def test_forecast_series_shape_bands_and_yoy() -> None:
    history = monthly(100 * 1.004 ** np.arange(48) + np.sin(np.arange(48)))
    out = forecast_series(history, horizon=6)

    assert len(out) == 6
    assert out["month"].iloc[0] == pd.Timestamp("2024-01-01")
    assert (out["lower_80"] < out["forecast"]).all()
    assert (out["forecast"] < out["upper_80"]).all()
    # Bands widen with the horizon.
    widths = out["upper_80"] - out["lower_80"]
    assert widths.is_monotonic_increasing
    expected_yoy = out["forecast"].iloc[0] / history[pd.Timestamp("2023-01-01")] - 1
    assert out["implied_yoy"].iloc[0] == pytest.approx(expected_yoy)


def test_backtest_beats_drift_when_growth_changes() -> None:
    # Growth slows half way through, which a fixed drift handles badly.
    growth = np.r_[np.full(40, 1.01), np.full(30, 1.002)]
    history = monthly(100 * np.cumprod(growth))
    scores = backtest(history, holdout=12)
    assert scores["holt_mape"] < scores["drift_mape"]


def test_build_forecasts_from_fact_table() -> None:
    months = pd.date_range("2020-01-01", periods=40, freq="MS")
    fact = pd.DataFrame(
        {
            "month": months.date,
            "cpi_food_index": 150 * 1.005 ** np.arange(40),
            "basket_cost_zar": np.r_[np.full(10, np.nan), 4000 * 1.006 ** np.arange(30)],
        }
    )
    forecasts, metrics = build_forecasts(fact, horizon=3, holdout=6)
    assert set(forecasts["series"]) == {"cpi_food_index", "basket_cost_zar"}
    assert len(forecasts) == 6
    assert metrics.set_index("series").loc["basket_cost_zar", "history_months"] == 30
