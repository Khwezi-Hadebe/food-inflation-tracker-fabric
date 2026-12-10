"""Project settings and lakehouse paths.

The same code runs in two places:

* locally, where the "lakehouse" is a folder (``./lakehouse``) with ``Files/`` and ``Tables/``
  sub-folders, and Spark writes Delta tables into ``Tables/``;
* in a Microsoft Fabric notebook, where the default lakehouse is mounted at
  ``/lakehouse/default`` for plain Python, and Spark resolves relative ``Files/...`` and
  ``Tables/...`` paths against the same lakehouse.

``LakehousePaths`` hides that difference so ingestion and transform code never hard-codes paths.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FABRIC_MOUNT = Path("/lakehouse/default")
OUTPUT_DIR = PROJECT_ROOT / "outputs"
DOCS_DIR = PROJECT_ROOT / "docs"
WORKBOOK_NAME = "household_food_budget_what_if.xlsx"

# Stats SA CPI, as republished by the OECD SDMX API (Stats SA's own site blocks scripted
# downloads). Headline CPI (_T) and food and non-alcoholic beverages (CP01), index 2015=100.
# The COICOP 2018 dataflow is the current one; the older COICOP 1999 flow stops at Dec 2024.
OECD_CPI_URL = (
    "https://sdmx.oecd.org/public/rest/data/"
    "OECD.SDD.TPS,DSD_PRICES_COICOP2018@DF_PRICES_C2018_ALL,1.0/ZAF.M.N.CPI.IX._T+CP01.N._Z"
)

# PMBEJD publishes one Household Affordability Index PDF per month on this page.
PMBEJD_INDEX_URL = "https://pmbejd.org.za/index.php/household-affordability-index/"

HTTP_USER_AGENT = "food-inflation-tracker/1.0 (portfolio project; public data)"


@dataclass(frozen=True)
class LakehousePaths:
    """Resolves Files/ and Tables/ locations for plain Python and for Spark."""

    python_root: Path
    spark_root: str

    @classmethod
    def local(cls, root: str | Path) -> LakehousePaths:
        absolute = Path(root).resolve()
        return cls(python_root=absolute, spark_root=str(absolute))

    @classmethod
    def fabric(cls) -> LakehousePaths:
        """Paths inside a Fabric notebook with a default lakehouse attached."""
        return cls(python_root=FABRIC_MOUNT, spark_root="")

    def raw_dir(self, source: str) -> Path:
        """Folder for raw downloads of one source, e.g. ``Files/raw/pmbejd``."""
        return self.python_root / "Files" / "raw" / source

    def spark_raw_path(self, source: str, filename: str) -> str:
        return _join(self.spark_root, "Files", "raw", source, filename)

    def table(self, name: str) -> str:
        """Spark path of a Delta table, e.g. ``Tables/silver_cpi``."""
        return _join(self.spark_root, "Tables", name)

    def export_dir(self) -> Path:
        """Folder for small CSV extracts of the gold tables (used by the Excel workbook)."""
        return self.python_root / "Files" / "exports"


@dataclass(frozen=True)
class Settings:
    lakehouse: LakehousePaths
    start_month: date
    download_delay_seconds: float


def _join(*parts: str) -> str:
    return "/".join(p.strip("/") if i else p.rstrip("/") for i, p in enumerate(parts) if p)


def parse_month(value: str) -> date:
    """Parse ``YYYY-MM`` into the first day of that month."""
    year, month = value.strip().split("-")
    return date(int(year), int(month), 1)


def load_settings() -> Settings:
    """Read settings from the environment (and ``.env`` if present)."""
    load_dotenv(PROJECT_ROOT / ".env")
    root = os.getenv("LAKEHOUSE_ROOT", "./lakehouse")
    root_path = Path(root) if Path(root).is_absolute() else PROJECT_ROOT / root
    return Settings(
        lakehouse=LakehousePaths.local(root_path),
        start_month=parse_month(os.getenv("START_MONTH", "2019-01")),
        download_delay_seconds=float(os.getenv("DOWNLOAD_DELAY_SECONDS", "0.5")),
    )
