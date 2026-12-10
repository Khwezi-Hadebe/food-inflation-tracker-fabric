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


POWERBI_THEME_PATH = PROJECT_ROOT / "fabric" / "report" / "theme.json"


def _solid(colour: str) -> dict:
    return {"solid": {"color": colour}}


def powerbi_theme(palette: Palette) -> dict:
    """A Power BI report theme: mint pages, white rounded cards, purple text, mango accents.

    Power BI only renders fonts it ships with, so the report uses the fallback font family.
    """
    font = palette.font_fallback
    return {
        "name": "Food Inflation Tracker (mint, purple, mango)",
        "dataColors": [
            palette.mango,
            palette.purple,
            palette.purple_soft,
            palette.mango_soft,
            palette.mint_deep,
            palette.muted,
        ],
        "background": palette.white,
        "foreground": palette.ink,
        "tableAccent": palette.mango,
        "good": palette.purple_soft,
        "neutral": palette.muted,
        "bad": palette.danger,
        "textClasses": {
            "title": {"fontFace": f"{font} Semibold", "fontSize": 14, "color": palette.purple},
            "header": {"fontFace": f"{font} Semibold", "fontSize": 12, "color": palette.purple},
            "label": {"fontFace": font, "fontSize": 10, "color": palette.muted},
            "callout": {"fontFace": f"{font} Semibold", "fontSize": 28, "color": palette.purple},
        },
        "visualStyles": {
            "page": {"*": {"background": [{"color": _solid(palette.mint), "transparency": 0}]}},
            "*": {
                "*": {
                    "background": [{"color": _solid(palette.white), "transparency": 8}],
                    "border": [{"show": True, "color": _solid(palette.mint_deep), "radius": 14}],
                    "dropShadow": [
                        {"show": True, "color": _solid(palette.purple_soft), "transparency": 85}
                    ],
                    "padding": [{"top": 12, "bottom": 12, "left": 14, "right": 14}],
                }
            },
        },
    }


def write_powerbi_theme(target: Path = POWERBI_THEME_PATH) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(powerbi_theme(load_palette()), indent=2) + "\n", encoding="utf-8")
    return target
