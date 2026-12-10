"""Ingestion tests use httpx.MockTransport, so nothing touches the real websites."""

from datetime import date
from pathlib import Path

import httpx
import pytest

from food_inflation.config import LakehousePaths
from food_inflation.ingest.cpi import download_cpi, validate_cpi_csv
from food_inflation.ingest.pmbejd import (
    download_reports,
    find_report_links,
    write_points_csv,
)
from food_inflation.parsing.pmbejd import BasketPoint

CPI_CSV = (
    "STRUCTURE,REF_AREA,EXPENDITURE,Expenditure,TIME_PERIOD,OBS_VALUE\n"
    "DATAFLOW,ZAF,_T,Total,2024-01,150.1\n"
    "DATAFLOW,ZAF,CP01,Food and non-alcoholic beverages,2024-01,170.2\n"
)

INDEX_HTML = """
<a href="https://pmbejd.org.za/wp-content/uploads/2026/11/November-2026-Household-Affordability-Index-PMBEJD_25112026.pdf">Nov</a>
<a href="https://pmbejd.org.za/wp-content/uploads/2026/11/November-2026-Household-Affordability-Index-PMBEJD_25112026.pdf">Nov again</a>
<a href="http://pmbejd.org.za/wp-content/uploads/2020/03/March-2020-Household-Affordability-Index-PMBEJD.pdf">Mar 2020</a>
<a href="https://pmbejd.org.za/wp-content/uploads/2021/03/March-2021-PMB-Household-Affordability-Index_31032021.pdf">PMB only</a>
<a href="https://pmbejd.org.za/wp-content/uploads/2024/02/Febuary-2024-Household-Affordability-Index-PMBEJD_21022024.pdf">Feb</a>
"""


def test_validate_cpi_csv_counts_rows() -> None:
    assert validate_cpi_csv(CPI_CSV) == 2


def test_validate_cpi_csv_rejects_html_error_page() -> None:
    with pytest.raises(ValueError, match="missing columns"):
        validate_cpi_csv("<html>Request unsuccessful</html>")


def test_download_cpi_saves_raw_csv(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text=CPI_CSV)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    target = download_cpi(LakehousePaths.local(tmp_path), date(2019, 1, 1), client=client)

    assert target.read_text() == CPI_CSV
    assert seen[0].url.params["startPeriod"] == "2019-01"


def test_find_report_links_dedupes_and_filters() -> None:
    links = find_report_links(INDEX_HTML)
    assert [link.report_month for link in links] == [
        date(2020, 3, 1),
        date(2024, 2, 1),
        date(2026, 11, 1),
    ]
    assert all(link.url.startswith("https://") for link in links)


def test_download_reports_skips_old_basket_and_cached_files(tmp_path: Path) -> None:
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        if request.url.path.endswith(".pdf"):
            return httpx.Response(200, content=b"%PDF-1.4 fake")
        return httpx.Response(200, text=INDEX_HTML)

    paths = LakehousePaths.local(tmp_path)
    cached = (
        paths.raw_dir("pmbejd")
        / "pdfs"
        / ("Febuary-2024-Household-Affordability-Index-PMBEJD_21022024.pdf")
    )
    cached.parent.mkdir(parents=True)
    cached.write_bytes(b"already here")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    saved = download_reports(paths, date(2019, 1, 1), delay_seconds=0, client=client)

    assert [p.name[:13] for p in saved] == ["Febuary-2024-", "November-2026"]
    pdf_requests = [r for r in requested if r.endswith(".pdf")]
    assert len(pdf_requests) == 1  # March 2020 is pre-national basket, Feb 2024 is cached
    assert cached.read_bytes() == b"already here"


def test_write_points_csv(tmp_path: Path) -> None:
    point = BasketPoint(date(2026, 11, 1), date(2026, 10, 1), 5512.53, "prior_month")
    target = write_points_csv([point], tmp_path / "points.csv")
    lines = target.read_text().splitlines()
    assert lines[0] == "report_month,observed_month,basket_cost_zar,relation"
    assert lines[1] == "2026-11-01,2026-10-01,5512.53,prior_month"
