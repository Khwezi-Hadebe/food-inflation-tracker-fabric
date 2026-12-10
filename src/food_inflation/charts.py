"""README charts (PNG) styled with the palette tokens."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

from food_inflation.theme import Palette, load_palette  # noqa: E402

RAND_AXIS = FuncFormatter(lambda v, _: f"R{v:,.0f}".replace(",", " "))


def _style(ax: plt.Axes, palette: Palette, title: str, subtitle: str) -> None:
    ax.set_facecolor(palette.white)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(palette.mint_deep)
    ax.tick_params(colors=palette.muted, labelsize=9)
    ax.grid(axis="y", color=palette.mint_deep, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", fontsize=14, color=palette.purple, pad=26, fontweight="bold")
    ax.text(0, 1.03, subtitle, transform=ax.transAxes, fontsize=9.5, color=palette.muted)


def _figure(palette: Palette) -> tuple[plt.Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=150)
    fig.patch.set_facecolor(palette.mint)
    return fig, ax


def _legend(ax: plt.Axes, palette: Palette) -> None:
    legend = ax.legend(frameon=False, fontsize=9, loc="upper left")
    for text in legend.get_texts():
        text.set_color(palette.ink)


def _save(fig: plt.Figure, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(target, facecolor=fig.get_facecolor())
    plt.close(fig)
    return target


def basket_vs_benchmark(fact: pd.DataFrame, target: Path) -> Path:
    palette = load_palette()
    data = fact.dropna(subset=["basket_cost_zar"])
    fig, ax = _figure(palette)
    ax.plot(
        data["month"],
        data["basket_if_cpi_food_zar"],
        color=palette.purple_soft,
        linewidth=2,
        linestyle="--",
        label="Same basket grown with food CPI",
    )
    ax.plot(
        data["month"],
        data["basket_cost_zar"],
        color=palette.mango,
        linewidth=2.6,
        label="PMBEJD household food basket",
    )
    ax.yaxis.set_major_formatter(RAND_AXIS)
    _style(
        ax,
        palette,
        "The low-income food basket vs the same basket grown with food CPI",
        "Monthly cost of the 44-item basket for a family of seven, Sept 2020 onwards",
    )
    _legend(ax, palette)
    return _save(fig, target)


def yoy_comparison(fact: pd.DataFrame, target: Path) -> Path:
    palette = load_palette()
    data = fact.dropna(subset=["basket_yoy", "cpi_food_yoy"], how="all")
    data = data[data["month"] >= data.dropna(subset=["basket_yoy"])["month"].min()]
    fig, ax = _figure(palette)
    ax.axhline(0, color=palette.muted, linewidth=0.8)
    ax.plot(
        data["month"],
        data["cpi_food_yoy"],
        color=palette.purple,
        linewidth=2,
        label="Food CPI (Stats SA)",
    )
    ax.plot(
        data["month"],
        data["cpi_headline_yoy"],
        color=palette.purple_soft,
        linewidth=1.4,
        linestyle=":",
        label="Headline CPI",
    )
    ax.plot(
        data["month"], data["basket_yoy"], color=palette.mango, linewidth=2.6, label="PMBEJD basket"
    )
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    basket_peak = data.loc[data["basket_yoy"].idxmax(), "month"]
    cpi_peak = data.loc[data["cpi_food_yoy"].idxmax(), "month"]
    _style(
        ax,
        palette,
        "Year-on-year change in food prices",
        f"Basket peak {basket_peak:%b %Y}, food CPI peak {cpi_peak:%b %Y}",
    )
    _legend(ax, palette)
    return _save(fig, target)


def basket_forecast(fact: pd.DataFrame, forecast: pd.DataFrame, target: Path) -> Path:
    palette = load_palette()
    history = fact.dropna(subset=["basket_cost_zar"])
    history = history[history["month"] >= history["month"].max() - pd.DateOffset(months=36)]
    fc = forecast[forecast["series"] == "basket_cost_zar"]
    fig, ax = _figure(palette)
    ax.fill_between(
        fc["month"],
        fc["lower_80"],
        fc["upper_80"],
        color=palette.purple_soft,
        alpha=0.22,
        linewidth=0,
        label="80% band (approximate)",
    )
    ax.plot(
        fc["month"],
        fc["forecast"],
        color=palette.purple,
        linewidth=2,
        linestyle="--",
        label="Forecast (Holt, log scale)",
    )
    ax.plot(
        history["month"],
        history["basket_cost_zar"],
        color=palette.mango,
        linewidth=2.6,
        label="Actual",
    )
    ax.yaxis.set_major_formatter(RAND_AXIS)
    _style(
        ax,
        palette,
        "Basket forecast for the next 12 months",
        "Last three years of actuals, then the forecast with an approximate 80% band",
    )
    _legend(ax, palette)
    return _save(fig, target)


def build_all(fact: pd.DataFrame, forecast: pd.DataFrame, out_dir: Path) -> list[Path]:
    fact = fact.assign(month=pd.to_datetime(fact["month"])).sort_values("month")
    forecast = forecast.assign(month=pd.to_datetime(forecast["month"])).sort_values("month")
    return [
        basket_vs_benchmark(fact, out_dir / "basket_vs_cpi_benchmark.png"),
        yoy_comparison(fact, out_dir / "yoy_basket_vs_cpi.png"),
        basket_forecast(fact, forecast, out_dir / "basket_forecast.png"),
    ]
