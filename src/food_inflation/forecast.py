"""A deliberately simple forecast: Holt's linear trend method on the log of the series.

Why this model:
* Prices compound, so working on the log scale turns steady percentage growth into a
  straight line, and forecasts can never go negative.
* Holt's method has two smoothing weights (level and trend) and is easy to explain.
* The data is small (75 to 95 monthly points), so anything fancier would mostly fit noise.

The weights are picked by grid search on one-step-ahead error. A 12-month holdout backtest
compares the model against a naive "random walk with drift" baseline, so the README can say
honestly whether the model earns its keep. The 80% band is an approximation from the spread
of one-step errors, widened with the square root of the horizon.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

Z_80 = 1.2816  # two-sided 80% normal quantile
GRID = np.round(np.arange(0.05, 1.0, 0.05), 2)


@dataclass(frozen=True)
class HoltFit:
    alpha: float
    beta: float
    level: float
    trend: float
    residual_std: float


def holt_one_step_errors(
    y: np.ndarray, alpha: float, beta: float
) -> tuple[np.ndarray, float, float]:
    """Run Holt's recursions; return one-step-ahead errors and the final level and trend."""
    level, trend = y[0], y[1] - y[0]
    errors = np.empty(len(y) - 1)
    for t in range(1, len(y)):
        predicted = level + trend
        errors[t - 1] = y[t] - predicted
        new_level = alpha * y[t] + (1 - alpha) * predicted
        trend = beta * (new_level - level) + (1 - beta) * trend
        level = new_level
    return errors, level, trend


def fit_holt(y: np.ndarray) -> HoltFit:
    """Grid search alpha and beta on the sum of squared one-step errors."""
    if len(y) < 4:
        raise ValueError("Need at least 4 observations to fit a trend model")
    best: HoltFit | None = None
    best_sse = np.inf
    for alpha in GRID:
        for beta in GRID:
            errors, level, trend = holt_one_step_errors(y, alpha, beta)
            sse = float(np.sum(errors[1:] ** 2))  # skip the first error (initialisation)
            if sse < best_sse:
                best_sse = sse
                best = HoltFit(float(alpha), float(beta), level, trend, float(np.std(errors[1:])))
    assert best is not None
    return best


def holt_forecast(fit: HoltFit, horizon: int) -> np.ndarray:
    steps = np.arange(1, horizon + 1)
    return fit.level + steps * fit.trend


def drift_forecast(y: np.ndarray, horizon: int) -> np.ndarray:
    """Naive baseline: carry on at the average historical step."""
    step = (y[-1] - y[0]) / (len(y) - 1)
    return y[-1] + step * np.arange(1, horizon + 1)


def mape(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs((actual - predicted) / actual)))


def backtest(values: pd.Series, holdout: int = 12) -> dict[str, float]:
    """Fit on all but the last ``holdout`` months and score both models on the rest."""
    log_values = np.log(values.to_numpy(dtype=float))
    train, test = log_values[:-holdout], np.exp(log_values[-holdout:])
    holt = np.exp(holt_forecast(fit_holt(train), holdout))
    drift = np.exp(drift_forecast(train, holdout))
    return {"holt_mape": mape(test, holt), "drift_mape": mape(test, drift)}


def forecast_series(history: pd.Series, horizon: int = 12) -> pd.DataFrame:
    """Forecast a monthly series indexed by month start dates.

    Returns one row per future month with the point forecast, an 80% band and the implied
    year-on-year change against the actual (or forecast) value 12 months earlier.
    """
    history = history.dropna().sort_index()
    log_values = np.log(history.to_numpy(dtype=float))
    fit = fit_holt(log_values)
    point_log = holt_forecast(fit, horizon)
    spread = Z_80 * fit.residual_std * np.sqrt(np.arange(1, horizon + 1))

    future_months = pd.date_range(
        history.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS"
    )
    out = pd.DataFrame(
        {
            "month": future_months,
            "forecast": np.exp(point_log),
            "lower_80": np.exp(point_log - spread),
            "upper_80": np.exp(point_log + spread),
        }
    )
    combined = pd.concat([history, out.set_index("month")["forecast"]])
    out["implied_yoy"] = out["month"].map(
        lambda m: combined[m] / combined.get(m - pd.DateOffset(months=12), np.nan) - 1
    )
    out["alpha"], out["beta"] = fit.alpha, fit.beta
    return out


def build_forecasts(
    fact: pd.DataFrame, horizon: int = 12, holdout: int = 12
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Forecast the basket cost and food CPI from the gold fact table (as pandas).

    Returns ``(forecasts, metrics)``: one long table of forecasts for both series and one row
    of backtest scores per series.
    """
    series = {
        "basket_cost_zar": "PMBEJD household food basket (R)",
        "cpi_food_index": "CPI food and non-alcoholic beverages (index)",
    }
    frames, metrics = [], []
    indexed = fact.assign(month=pd.to_datetime(fact["month"])).set_index("month").sort_index()
    for column, label in series.items():
        history = indexed[column].dropna()
        frame = forecast_series(history, horizon)
        frame.insert(0, "series", column)
        frame.insert(1, "series_label", label)
        frames.append(frame)
        scores = backtest(history, holdout)
        metrics.append(
            {
                "series": column,
                "series_label": label,
                "history_months": len(history),
                "holdout_months": holdout,
                "holt_mape": round(scores["holt_mape"], 5),
                "drift_mape": round(scores["drift_mape"], 5),
                "alpha": frame["alpha"].iat[0],
                "beta": frame["beta"].iat[0],
            }
        )
    forecasts = pd.concat(frames, ignore_index=True)
    forecasts["month"] = forecasts["month"].dt.date
    return forecasts.round(5), pd.DataFrame(metrics)
