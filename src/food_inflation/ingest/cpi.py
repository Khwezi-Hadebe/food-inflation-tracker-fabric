"""Download Stats SA CPI (headline and food) from the OECD SDMX API.

Stats SA publishes CPI as Excel files behind a bot-protection layer that blocks scripted
downloads, so I use the OECD's republication of the same Stats SA series. It is monthly,
not seasonally adjusted, and rebased to 2015 = 100.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date
from pathlib import Path

import httpx

from food_inflation.config import OECD_CPI_URL, LakehousePaths
from food_inflation.ingest.http import make_client

log = logging.getLogger(__name__)

CPI_SOURCE = "cpi"
CPI_FILENAME = "oecd_cpi_zaf.csv"
REQUIRED_COLUMNS = {"TIME_PERIOD", "OBS_VALUE", "EXPENDITURE"}


def validate_cpi_csv(text: str) -> int:
    """Check the response looks like the SDMX CSV we expect; return the number of rows."""
    reader = csv.DictReader(io.StringIO(text))
    missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"CPI response is missing columns: {sorted(missing)}")
    rows = sum(1 for _ in reader)
    if rows == 0:
        raise ValueError("CPI response has a header but no rows")
    return rows


def download_cpi(
    paths: LakehousePaths, start_month: date, client: httpx.Client | None = None
) -> Path:
    """Fetch the CPI series and save the raw CSV to ``Files/raw/cpi``."""
    params = {"startPeriod": f"{start_month:%Y-%m}", "format": "csvfilewithlabels"}
    with client or make_client() as http:
        response = http.get(OECD_CPI_URL, params=params)
        response.raise_for_status()

    rows = validate_cpi_csv(response.text)
    target = paths.raw_dir(CPI_SOURCE) / CPI_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(response.text, encoding="utf-8")
    log.info("Saved %d CPI rows to %s", rows, target)
    return target
