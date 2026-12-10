"""Download PMBEJD Household Affordability Index PDFs and extract the food basket cost.

Steps:
1. Read the PMBEJD index page and collect links to the monthly all-areas PDFs.
2. Download each PDF from ``start_month`` onwards into ``Files/raw/pmbejd/pdfs`` (cached).
3. Extract text from the first pages with pypdf, parse basket costs, and write one CSV of
   points to ``Files/raw/pmbejd/basket_points.csv``. Spark picks it up from there.
"""

from __future__ import annotations

import csv
import logging
import re
import time
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx
from pypdf import PdfReader

from food_inflation.config import PMBEJD_INDEX_URL, LakehousePaths
from food_inflation.ingest.http import make_client
from food_inflation.parsing.pmbejd import (
    BasketPoint,
    extract_basket_points,
    report_month_from_filename,
)

log = logging.getLogger(__name__)

PMBEJD_SOURCE = "pmbejd"
POINTS_FILENAME = "basket_points.csv"
# Before September 2020 the index priced a 38-item basket in Pietermaritzburg only. From
# September 2020 it is a 44-item basket averaged across several cities, which is the series
# this project tracks. Earlier reports are a different basket, so they are not downloaded.
NATIONAL_BASKET_START = date(2020, 9, 1)
PAGES_TO_READ = 5  # the summary sentences are always on the first few pages
_PDF_LINK = re.compile(r'href="(https?://[^"]+\.pdf)"', re.IGNORECASE)


@dataclass(frozen=True)
class ReportLink:
    report_month: date
    url: str

    @property
    def filename(self) -> str:
        return unquote(Path(urlparse(self.url).path).name)


def find_report_links(index_html: str) -> list[ReportLink]:
    """Pull the monthly all-areas report links out of the index page, one per month."""
    by_month: dict[date, ReportLink] = {}
    for url in _PDF_LINK.findall(index_html):
        url = url.replace("http://", "https://", 1)
        month = report_month_from_filename(unquote(Path(urlparse(url).path).name))
        if month is not None:
            by_month.setdefault(month, ReportLink(month, url))
    return [by_month[m] for m in sorted(by_month)]


def download_reports(
    paths: LakehousePaths,
    start_month: date,
    delay_seconds: float = 0.5,
    client: httpx.Client | None = None,
) -> list[Path]:
    """Download every all-areas report from ``start_month`` (or September 2020, whichever is
    later) onwards. Files already on disk are not downloaded again."""
    first_month = max(start_month, NATIONAL_BASKET_START)
    pdf_dir = paths.raw_dir(PMBEJD_SOURCE) / "pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    with client or make_client() as http:
        index = http.get(PMBEJD_INDEX_URL)
        index.raise_for_status()
        links = [link for link in find_report_links(index.text) if link.report_month >= first_month]
        log.info("Found %d PMBEJD reports from %s", len(links), f"{first_month:%Y-%m}")
        for link in links:
            target = pdf_dir / link.filename
            if not target.exists():
                response = http.get(link.url)
                response.raise_for_status()
                target.write_bytes(response.content)
                log.info("Downloaded %s", link.filename)
                time.sleep(delay_seconds)
            saved.append(target)
    return saved


def read_pdf_text(pdf_path: Path, max_pages: int = PAGES_TO_READ) -> str:
    reader = PdfReader(pdf_path)
    return "\n".join(page.extract_text() or "" for page in reader.pages[:max_pages])


def parse_reports(pdf_paths: list[Path]) -> tuple[list[BasketPoint], list[str]]:
    """Parse every PDF; return the points found and the names of files that yielded none."""
    points: list[BasketPoint] = []
    unparsed: list[str] = []
    for pdf_path in sorted(pdf_paths):
        report_month = report_month_from_filename(pdf_path.name)
        if report_month is None:
            continue
        found = extract_basket_points(read_pdf_text(pdf_path), report_month)
        if not found:
            unparsed.append(pdf_path.name)
        points.extend(found)
    return points, unparsed


def write_points_csv(points: list[BasketPoint], target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    fields = ["report_month", "observed_month", "basket_cost_zar", "relation"]
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for point in points:
            writer.writerow(asdict(point))
    return target


def ingest_pmbejd(paths: LakehousePaths, start_month: date, delay_seconds: float = 0.5) -> Path:
    """Download, parse and save PMBEJD basket points. Returns the CSV path."""
    pdfs = download_reports(paths, start_month, delay_seconds)
    points, unparsed = parse_reports(pdfs)
    if unparsed:
        log.warning("No basket cost found in %d report(s): %s", len(unparsed), ", ".join(unparsed))
    target = write_points_csv(points, paths.raw_dir(PMBEJD_SOURCE) / POINTS_FILENAME)
    log.info("Saved %d basket points from %d reports to %s", len(points), len(pdfs), target)
    return target
