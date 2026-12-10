"""Turns the gold tables into the starting numbers for the household what-if workbook."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

# From the PMBEJD November 2026 report: the basket feeds a family of seven, and a full-time
# National Minimum Wage worker earns R30,23/hr, or R5 078,64 for an average 21-day month.
BASKET_HOUSEHOLD_SIZE = 7
NMW_MONTHLY_ZAR = 5078.64


@dataclass(frozen=True)
class Scenario:
    name: str
    annual_food_inflation: float
    basis: str


@dataclass(frozen=True)
class WorkbookInputs:
    as_of_basket: date
    latest_basket_zar: float
    as_of_cpi: date
    latest_cpi_food_yoy: float
    latest_cpi_headline_yoy: float
    scenarios: list[Scenario]
    history: pd.DataFrame


def _latest(fact: pd.DataFrame, column: str) -> tuple[date, float]:
    rows = fact.dropna(subset=[column])
    last = rows.iloc[-1]
    return pd.Timestamp(last["month"]).date(), float(last[column])


def build_scenarios(fact: pd.DataFrame, forecast: pd.DataFrame) -> list[Scenario]:
    """Low, base and high food inflation, each grounded in the data.

    * Low: the lowest basket YoY in the last 24 months (never above Base).
    * Base: the forecast's implied basket YoY twelve months ahead.
    * High: the highest basket YoY since the national basket started (never below Base).
    """
    yoy = fact.dropna(subset=["basket_yoy"]).sort_values("month")
    recent = yoy.tail(24)
    basket_fc = forecast[forecast["series"] == "basket_cost_zar"].sort_values("month")
    base = float(basket_fc["implied_yoy"].iloc[-1])
    peak_row = yoy.loc[yoy["basket_yoy"].idxmax()]
    low = min(float(recent["basket_yoy"].min()), base)
    high = max(float(peak_row["basket_yoy"]), base)
    return [
        Scenario("Low", round(low, 4), "Lowest PMBEJD basket YoY in the last 24 months"),
        Scenario("Base", round(base, 4), "Forecast basket YoY 12 months ahead (Holt model)"),
        Scenario(
            "High",
            round(high, 4),
            f"Highest basket YoY since Sept 2020 ({pd.Timestamp(peak_row['month']):%b %Y})",
        ),
    ]


def build_inputs(fact: pd.DataFrame, forecast: pd.DataFrame) -> WorkbookInputs:
    fact = fact.assign(month=pd.to_datetime(fact["month"])).sort_values("month")
    forecast = forecast.assign(month=pd.to_datetime(forecast["month"]))
    basket_month, basket = _latest(fact, "basket_cost_zar")
    cpi_month, cpi_food_yoy = _latest(fact, "cpi_food_yoy")
    _, headline_yoy = _latest(fact, "cpi_headline_yoy")
    history = fact[
        ["month", "basket_cost_zar", "basket_if_cpi_food_zar", "basket_yoy", "cpi_food_yoy"]
    ].dropna(subset=["basket_cost_zar"])
    return WorkbookInputs(
        as_of_basket=basket_month,
        latest_basket_zar=basket,
        as_of_cpi=cpi_month,
        latest_cpi_food_yoy=cpi_food_yoy,
        latest_cpi_headline_yoy=headline_yoy,
        scenarios=build_scenarios(fact, forecast),
        history=history.reset_index(drop=True),
    )
