"""Live checks against the real sources. Skipped by default; run with `make test-live`."""

from datetime import date

import pytest

from food_inflation.config import OECD_CPI_URL, PMBEJD_INDEX_URL
from food_inflation.ingest.cpi import validate_cpi_csv
from food_inflation.ingest.http import make_client
from food_inflation.ingest.pmbejd import find_report_links

pytestmark = pytest.mark.network


def test_oecd_cpi_endpoint_returns_expected_csv() -> None:
    with make_client() as http:
        response = http.get(
            OECD_CPI_URL, params={"startPeriod": "2024-01", "format": "csvfilewithlabels"}
        )
    response.raise_for_status()
    assert validate_cpi_csv(response.text) > 0


def test_pmbejd_index_lists_recent_reports() -> None:
    with make_client() as http:
        response = http.get(PMBEJD_INDEX_URL)
    response.raise_for_status()
    links = find_report_links(response.text)
    assert links[-1].report_month >= date(2026, 1, 1)
