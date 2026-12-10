"""Loads the colour palette from ``theme/tokens.json``, the single place the hex values live.

The Excel workbook, the README charts and the Power BI report theme all read from here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from food_inflation.config import PROJECT_ROOT

TOKENS_PATH = PROJECT_ROOT / "theme" / "tokens.json"


@dataclass(frozen=True)
class Palette:
    mint: str
    mint_deep: str
    purple: str
    purple_soft: str
    mango: str
    mango_soft: str
    ink: str
    muted: str
    white: str
    danger: str
    font: str
    font_fallback: str


@cache
def load_palette(path: Path = TOKENS_PATH) -> Palette:
    tokens = json.loads(path.read_text(encoding="utf-8"))
    c = tokens["colors"]
    return Palette(
        mint=c["mint"],
        mint_deep=c["mintDeep"],
        purple=c["purple"],
        purple_soft=c["purpleSoft"],
        mango=c["mango"],
        mango_soft=c["mangoSoft"],
        ink=c["ink"],
        muted=c["muted"],
        white=c["white"],
        danger=c["danger"],
        font=tokens["font"]["family"],
        font_fallback=tokens["font"]["fallback"],
    )


def excel_hex(colour: str) -> str:
    """openpyxl wants ``RRGGBB`` without the leading ``#``."""
    return colour.lstrip("#").upper()
