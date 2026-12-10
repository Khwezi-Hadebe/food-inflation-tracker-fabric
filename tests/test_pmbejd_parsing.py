from datetime import date

import pytest

from food_inflation.parsing.pmbejd import (
    extract_basket_points,
    month_from_name,
    parse_rand,
    report_month_from_filename,
)

# Text as pypdf extracts it from the November 2026 report (line breaks and double spaces kept).
NOV_2026_TEXT = """
Average cost of Household Food Basket (all
areas). R5 530,83
Month-on-month:  The cost of the average household food basket increased  by R18,30 (0,3%) from R5 512,53 in
October 2026 to R5 530,83 in November 2026.
Year-on-year:  The cost of the average household food basket increased  by R117,30 (2,2%) from R5 413,53 in
November 2025 to R5 530,83 in November 2026.
"""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("5 530,83", 5530.83),
        ("5 530,83", 5530.83),
        ("18,30", 18.30),
        ("5,530.83", 5530.83),
        ("4401.02", 4401.02),
    ],
)
def test_parse_rand_handles_both_number_styles(text: str, expected: float) -> None:
    assert parse_rand(text) == pytest.approx(expected)


def test_month_from_name_tolerates_typos_and_abbreviations() -> None:
    assert month_from_name("Febuary", 2024) == date(2024, 2, 1)
    assert month_from_name("Sept", "2021") == date(2021, 9, 1)


def test_month_from_name_rejects_unknown() -> None:
    with pytest.raises(ValueError):
        month_from_name("Smarch", 2024)


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("November-2026-Household-Affordability-Index-PMBEJD_25112026.pdf", date(2026, 11, 1)),
        ("Febuary-2024-Household-Affordability-Index-PMBEJD_21022024.pdf", date(2024, 2, 1)),
        ("September-2026-Household-Affordability-Index-PMBEJD_30092026.docx.pdf", date(2026, 9, 1)),
        ("March-2021-PMB-Household-Affordability-Index_31032021.pdf", None),
        ("isiZulu-version_December-2018-Household-Affordability-Index-PMBEJD.pdf", None),
        ("PMBEJD-Research-Report-30092020.pdf", None),
    ],
)
def test_report_month_from_filename(filename: str, expected: date | None) -> None:
    assert report_month_from_filename(filename) == expected


def test_extract_points_reads_both_change_sentences() -> None:
    points = extract_basket_points(NOV_2026_TEXT, date(2026, 11, 1))
    by_relation = {p.relation: p for p in points}
    assert by_relation["current"].basket_cost_zar == pytest.approx(5530.83)
    assert by_relation["prior_month"].observed_month == date(2026, 10, 1)
    assert by_relation["prior_month"].basket_cost_zar == pytest.approx(5512.53)
    assert by_relation["prior_year"].observed_month == date(2025, 11, 1)
    assert by_relation["prior_year"].basket_cost_zar == pytest.approx(5413.53)
    assert len(points) == 3


def test_extract_points_handles_decreases() -> None:
    text = (
        "The cost of the average household food basket decreased by R31,05 (-0,6%) "
        "from R5 330,00 in June 2025 to R5 298,95 in July 2025."
    )
    points = extract_basket_points(text, date(2025, 7, 1))
    assert [p.basket_cost_zar for p in points] == [pytest.approx(5330.0), pytest.approx(5298.95)]


def test_extract_points_falls_back_to_headline_figure() -> None:
    text = "Average cost of Household Food Basket (all areas). R4 401,02 and some other text"
    points = extract_basket_points(text, date(2022, 1, 1))
    assert len(points) == 1
    assert points[0].relation == "current"
    assert points[0].basket_cost_zar == pytest.approx(4401.02)


def test_extract_points_ignores_pietermaritzburg_only_wording() -> None:
    # Pre-September 2020 reports say "the household food basket", not "the average ...".
    text = (
        "Year-on-year: The cost of the household food basket increased by R112,23 (3,6%) "
        "from R3 108,77 in March 2019 to R3 221,00 in March 2020."
    )
    assert extract_basket_points(text, date(2020, 3, 1)) == []
