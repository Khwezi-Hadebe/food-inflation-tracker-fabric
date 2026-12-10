import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from food_inflation.budget.scenarios import build_inputs, build_scenarios
from food_inflation.budget.workbook import INPUT_ROWS, build_workbook
from food_inflation.theme import load_palette, powerbi_theme


@pytest.fixture
def gold() -> tuple[pd.DataFrame, pd.DataFrame]:
    months = pd.date_range("2020-09-01", periods=30, freq="MS")
    basket = 4000 * 1.006 ** np.arange(30)
    yoy = np.r_[np.full(12, np.nan), basket[12:] / basket[:-12] - 1]
    yoy[15] = 0.14  # a shock month, should become the High scenario
    yoy[27] = 0.03  # a calm recent month, should become the Low scenario
    fact = pd.DataFrame(
        {
            "month": months.strftime("%Y-%m-%d"),
            "basket_cost_zar": basket,
            "basket_if_cpi_food_zar": basket * 0.98,
            "basket_yoy": yoy,
            "cpi_food_yoy": np.r_[np.full(12, np.nan), np.full(18, 0.05)],
            "cpi_headline_yoy": 0.045,
        }
    )
    forecast = pd.DataFrame(
        {
            "series": ["basket_cost_zar"] * 3 + ["cpi_food_index"] * 3,
            "month": ["2023-03-01", "2023-04-01", "2023-05-01"] * 2,
            "implied_yoy": [0.05, 0.055, 0.06, 0.01, 0.01, 0.01],
        }
    )
    return fact, forecast


def test_scenarios_come_from_the_data(gold: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    fact, forecast = gold
    scenarios = {s.name: s for s in build_scenarios(fact, forecast)}
    assert scenarios["Base"].annual_food_inflation == 0.06  # last forecast month
    assert scenarios["High"].annual_food_inflation == 0.14
    assert "Dec 2021" in scenarios["High"].basis
    assert scenarios["Low"].annual_food_inflation == 0.03


def test_low_and_high_never_cross_base(gold: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    fact, forecast = gold
    forecast = forecast.assign(implied_yoy=0.01)  # forecast below every recent month
    scenarios = {s.name: s.annual_food_inflation for s in build_scenarios(fact, forecast)}
    assert scenarios["Low"] <= scenarios["Base"] <= scenarios["High"]


def test_inputs_pick_latest_values(gold: tuple[pd.DataFrame, pd.DataFrame]) -> None:
    fact, forecast = gold
    inputs = build_inputs(fact, forecast)
    assert inputs.latest_basket_zar == pytest.approx(4000 * 1.006**29)
    assert inputs.as_of_basket.isoformat() == "2023-02-01"
    assert inputs.latest_cpi_food_yoy == 0.05
    assert len(inputs.history) == 30


def test_workbook_has_live_formulas_names_and_dropdown(
    gold: tuple[pd.DataFrame, pd.DataFrame], tmp_path: Path
) -> None:
    fact, forecast = gold
    target = build_workbook(build_inputs(fact, forecast), tmp_path / "what_if.xlsx")
    wb = load_workbook(target)

    assert wb.sheetnames == [
        "Start here",
        "Inputs",
        "Scenarios",
        "Projection",
        "Sensitivity",
        "History",
    ]
    for name, row in INPUT_ROWS.items():
        assert wb.defined_names[name].attr_text == f"'Inputs'!$C${row}"

    inputs = wb["Inputs"]
    assert inputs["C12"].value == "=BasketCost*HouseholdSize/BasketHouseholdSize"
    assert inputs["C21"].value.startswith('=IF(Scenario="Custom"')
    validations = inputs.data_validations.dataValidation
    assert any("C19" in str(v.sqref) and "Custom" in v.formula1 for v in validations)

    projection = wb["Projection"]
    assert projection["E5"].value == "=FoodSpend*(1+FoodInflation)^(B5/12)"
    assert projection["B17"].value == 12
    assert projection["J17"].value == "=D17-I17"

    sensitivity = wb["Sensitivity"]
    assert sensitivity["B14"].value == pytest.approx(0.2)
    assert "MonthlyIncome*(1+0.1)" in sensitivity["H14"].value

    history_months = [c.value for c in wb["History"]["B"][4:] if c.value is not None]
    assert len(history_months) == 30


def test_workbook_uses_palette_colours(
    gold: tuple[pd.DataFrame, pd.DataFrame], tmp_path: Path
) -> None:
    fact, forecast = gold
    wb = load_workbook(build_workbook(build_inputs(fact, forecast), tmp_path / "w.xlsx"))
    mango_soft = load_palette().mango_soft.lstrip("#").upper()
    assert wb["Inputs"]["C7"].fill.fgColor.rgb.endswith(mango_soft)


def test_powerbi_theme_is_built_from_tokens() -> None:
    palette = load_palette()
    theme = powerbi_theme(palette)
    assert theme["dataColors"][0] == palette.mango
    page_bg = theme["visualStyles"]["page"]["*"]["background"][0]["color"]["solid"]["color"]
    assert page_bg == palette.mint
    json.dumps(theme)  # must be serialisable


def test_committed_powerbi_theme_matches_tokens() -> None:
    committed = Path(__file__).parents[1] / "fabric" / "report" / "theme.json"
    assert json.loads(committed.read_text()) == powerbi_theme(load_palette()), (
        "Run `make theme` after changing theme/tokens.json"
    )
