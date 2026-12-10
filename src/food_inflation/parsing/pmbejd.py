"""Pure text parsing for PMBEJD Household Affordability Index reports.

Every monthly report contains two sentences with the same shape, for example::

    Month-on-month: The cost of the average household food basket increased by R18,30 (0,3%)
    from R5 512,53 in October 2026 to R5 530,83 in November 2026.

    Year-on-year: The cost of the average household food basket increased by R117,30 (2,2%)
    from R5 413,53 in November 2025 to R5 530,83 in November 2026.

Each sentence gives two (month, basket cost) points, so one report yields the current month,
the previous month and the same month a year earlier. Nothing here touches the network or
the file system, which keeps it easy to test.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_RAND = r"R\s?(\d[\d\s.,]*\d)"
_MONTH_YEAR = r"([A-Za-z]+)\s+(\d{4})"

CHANGE_SENTENCE = re.compile(
    r"average household food basket\s+(?:increased|decreased)\s+by\s+"
    + _RAND
    + r".{0,40}?from\s+"
    + _RAND
    + r"\s+in\s+"
    + _MONTH_YEAR
    + r"\s+to\s+"
    + _RAND
    + r"\s+in\s+"
    + _MONTH_YEAR,
    re.IGNORECASE,
)

HEADLINE_COST = re.compile(
    r"Average cost of Household Food Basket \(all\s*areas\)\.?\s*" + _RAND, re.IGNORECASE
)

# File names look like "November-2026-Household-Affordability-Index-PMBEJD_25112026.pdf".
# Pietermaritzburg-only reports ("PMB-..."), isiZulu versions and research papers do not match.
REPORT_FILENAME = re.compile(
    r"^(?P<month>[A-Za-z]+)-(?P<year>\d{4})-Household-Affordability-Index-PMBEJD", re.IGNORECASE
)


@dataclass(frozen=True)
class BasketPoint:
    """One basket cost read from one report.

    ``relation`` says how the observed month relates to the report month:
    ``current``, ``prior_month`` or ``prior_year``.
    """

    report_month: date
    observed_month: date
    basket_cost_zar: float
    relation: str


def month_from_name(name: str, year: int | str) -> date:
    """Turn ``"November"``, ``"Nov"`` or the typo ``"Febuary"`` plus a year into a date."""
    key = name.strip().lower()[:3]
    if key not in MONTHS:
        raise ValueError(f"Unknown month name: {name!r}")
    return date(int(year), MONTHS[key], 1)


def parse_rand(text: str) -> float:
    """Parse a rand amount written South African style (``5 530,83``) or US style (``5,530.83``)."""
    cleaned = re.sub(r"\s", "", text)
    last_comma, last_dot = cleaned.rfind(","), cleaned.rfind(".")
    decimal_sep = "," if last_comma > last_dot else "."
    thousands_sep = "." if decimal_sep == "," else ","
    cleaned = cleaned.replace(thousands_sep, "").replace(decimal_sep, ".")
    return float(cleaned)


def report_month_from_filename(filename: str) -> date | None:
    """Return the report month for an all-areas index PDF, or ``None`` for other files."""
    match = REPORT_FILENAME.match(filename)
    if not match:
        return None
    try:
        return month_from_name(match["month"], match["year"])
    except ValueError:
        return None


def normalise_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace(" ", " "))


def _relation(report_month: date, observed: date) -> str:
    months_back = (report_month.year - observed.year) * 12 + report_month.month - observed.month
    return {0: "current", 1: "prior_month", 12: "prior_year"}.get(months_back, "other")


def extract_basket_points(text: str, report_month: date) -> list[BasketPoint]:
    """Find every (month, basket cost) pair in a report's text.

    Falls back to the headline "Average cost of Household Food Basket (all areas)" figure when
    the change sentences are missing or worded differently.
    """
    flat = normalise_whitespace(text)
    found: dict[date, float] = {}
    for m in CHANGE_SENTENCE.finditer(flat):
        _change, from_cost, from_name, from_year, to_cost, to_name, to_year = m.groups()
        try:
            found.setdefault(month_from_name(from_name, from_year), parse_rand(from_cost))
            found.setdefault(month_from_name(to_name, to_year), parse_rand(to_cost))
        except ValueError:
            continue

    if report_month not in found and (headline := HEADLINE_COST.search(flat)):
        found[report_month] = parse_rand(headline.group(1))

    return [
        BasketPoint(report_month, observed, cost, _relation(report_month, observed))
        for observed, cost in sorted(found.items())
    ]
