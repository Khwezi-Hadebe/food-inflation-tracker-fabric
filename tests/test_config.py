from datetime import date
from pathlib import Path

import pytest

from food_inflation.config import LakehousePaths, load_settings, parse_month
from food_inflation.theme import excel_hex, load_palette


def test_parse_month_returns_first_of_month() -> None:
    assert parse_month("2024-07") == date(2024, 7, 1)


def test_parse_month_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        parse_month("July 2024")


def test_local_paths_are_absolute(tmp_path: Path) -> None:
    paths = LakehousePaths.local(tmp_path)
    assert paths.raw_dir("cpi") == tmp_path.resolve() / "Files" / "raw" / "cpi"
    assert paths.table("silver_cpi") == f"{tmp_path.resolve()}/Tables/silver_cpi"


def test_fabric_paths_are_relative_for_spark() -> None:
    paths = LakehousePaths.fabric()
    assert paths.table("gold_fact_food_inflation") == "Tables/gold_fact_food_inflation"
    assert paths.spark_raw_path("cpi", "x.csv") == "Files/raw/cpi/x.csv"
    assert paths.raw_dir("cpi") == Path("/lakehouse/default/Files/raw/cpi")


def test_settings_read_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LAKEHOUSE_ROOT", str(tmp_path))
    monkeypatch.setenv("START_MONTH", "2020-03")
    settings = load_settings()
    assert settings.lakehouse.python_root == tmp_path.resolve()
    assert settings.start_month == date(2020, 3, 1)


def test_palette_loads_hex_values() -> None:
    palette = load_palette()
    assert palette.mango.startswith("#")
    assert excel_hex(palette.mango) == palette.mango[1:].upper()
