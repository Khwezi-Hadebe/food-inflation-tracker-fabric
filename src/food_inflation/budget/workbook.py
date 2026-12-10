"""Builds the household food budget what-if workbook with openpyxl.

Every number a user can change lives on the Inputs sheet in an orange cell with a defined name
(``MonthlyIncome``, ``FoodInflation`` and so on). The Projection and Sensitivity sheets are
live Excel formulas over those names, so the workbook keeps working after it leaves Python.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from food_inflation.budget.scenarios import (
    BASKET_HOUSEHOLD_SIZE,
    NMW_MONTHLY_ZAR,
    WorkbookInputs,
)
from food_inflation.theme import Palette, excel_hex, load_palette

RAND = '"R" #,##0.00'
RAND_WHOLE = '"R" #,##0'
PCT = "0.0%"
PROJECTION_MONTHS = 12
FOOD_STEPS = [i * 0.025 for i in range(9)]  # 0% to 20%
INCOME_STEPS = [i * 0.02 for i in range(6)]  # 0% to 10%


class Styles:
    """Cell styles derived from the palette tokens (60% mint, 30% purple, 10% mango)."""

    def __init__(self, palette: Palette) -> None:
        font = palette.font_fallback
        self.title = Font(name=font, size=20, bold=True, color=excel_hex(palette.purple))
        self.subtitle = Font(name=font, size=11, color=excel_hex(palette.muted))
        self.section = Font(name=font, size=12, bold=True, color=excel_hex(palette.purple))
        self.body = Font(name=font, size=11, color=excel_hex(palette.ink))
        self.note = Font(name=font, size=9, italic=True, color=excel_hex(palette.muted))
        self.header_font = Font(name=font, size=11, bold=True, color=excel_hex(palette.white))
        self.header_fill = PatternFill("solid", fgColor=excel_hex(palette.purple))
        self.surface_fill = PatternFill("solid", fgColor=excel_hex(palette.mint))
        self.band_fill = PatternFill("solid", fgColor=excel_hex(palette.mint_deep))
        self.input_fill = PatternFill("solid", fgColor=excel_hex(palette.mango_soft))
        self.kpi_font = Font(name=font, size=16, bold=True, color=excel_hex(palette.purple))
        edge = Side(style="thin", color=excel_hex(palette.mango))
        self.input_border = Border(left=edge, right=edge, top=edge, bottom=edge)
        self.warn_fill = PatternFill("solid", fgColor=excel_hex(palette.mango_soft))
        self.danger_font = Font(name=font, bold=True, color=excel_hex(palette.danger))


def _define(wb: Workbook, name: str, sheet: str, ref: str) -> None:
    """Create a workbook-level name such as ``MonthlyIncome`` -> ``'Inputs'!$C$7``."""
    col = "".join(ch for ch in ref if ch.isalpha())
    row = "".join(ch for ch in ref if ch.isdigit())
    absolute = f"${col}${row}"
    wb.defined_names[name] = DefinedName(name, attr_text=f"'{sheet}'!{absolute}")


def _paint_surface(ws: Worksheet, styles: Styles, max_row: int, max_col: int) -> None:
    ws.sheet_view.showGridLines = False
    for row in ws.iter_rows(min_row=1, max_row=max_row, min_col=1, max_col=max_col):
        for cell in row:
            cell.fill = styles.surface_fill


def _header_row(ws: Worksheet, styles: Styles, row: int, labels: list[str], start_col: int = 2):
    for offset, label in enumerate(labels):
        cell = ws.cell(row=row, column=start_col + offset, value=label)
        cell.font = styles.header_font
        cell.fill = styles.header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _input_row(
    ws: Worksheet,
    styles: Styles,
    row: int,
    label: str,
    value: object,
    number_format: str,
    note: str,
    editable: bool = True,
) -> None:
    ws.cell(row=row, column=2, value=label).font = styles.body
    cell = ws.cell(row=row, column=3, value=value)
    cell.number_format = number_format
    cell.font = styles.body
    if editable:
        cell.fill = styles.input_fill
        cell.border = styles.input_border
    ws.cell(row=row, column=4, value=note).font = styles.note


# Row numbers on the Inputs sheet, kept in one place so formulas and names stay in sync.
INPUT_ROWS = {
    "HouseholdSize": 6,
    "MonthlyIncome": 7,
    "IncomeGrowth": 8,
    "FoodShareLimit": 9,
    "FoodSpend": 12,
    "Transport": 13,
    "Electricity": 14,
    "OtherEssentials": 15,
    "OtherInflation": 16,
    "Scenario": 19,
    "CustomFoodInflation": 20,
    "FoodInflation": 21,
    "BasketCost": 24,
    "BasketHouseholdSize": 25,
    "CpiFoodYoY": 26,
}


def build_start_sheet(ws: Worksheet, styles: Styles, inputs: WorkbookInputs) -> None:
    _paint_surface(ws, styles, 30, 10)
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 110
    ws["B2"] = "Household food budget what-if"
    ws["B2"].font = styles.title
    ws["B3"] = "How far does a household budget stretch if food prices keep rising?"
    ws["B3"].font = styles.subtitle
    sections = {
        "How to use it": [
            "1. Go to the Inputs sheet and change the orange cells to match your household.",
            "2. Pick a food price scenario (Low, Base, High or Custom) from the dropdown.",
            "3. Read the results on the right of Inputs, and month by month on Projection.",
            "4. Sensitivity shows the month-12 surplus across food inflation and income growth.",
        ],
        "Where the numbers come from": [
            f"PMBEJD Household Affordability Index: average household food basket "
            f"R{inputs.latest_basket_zar:,.2f} in {inputs.as_of_basket:%B %Y} "
            f"(44 foods, a family of {BASKET_HOUSEHOLD_SIZE}).",
            f"Stats SA CPI via the OECD: food inflation {inputs.latest_cpi_food_yoy:.1%} and "
            f"headline inflation {inputs.latest_cpi_headline_yoy:.1%} year on year in "
            f"{inputs.as_of_cpi:%B %Y}.",
            "Scenarios come from the basket history and the forecast (see the Scenarios sheet).",
            "History holds the monthly basket series from the Fabric lakehouse gold table.",
        ],
        "Caveats": [
            "Food spend is scaled from a family of seven by head count, which ignores age and "
            "economies of scale.",
            "Transport, electricity and other costs are example values. Replace them.",
            "Growth is applied smoothly month by month; real price and wage changes come in steps.",
        ],
    }
    row = 5
    for heading, lines in sections.items():
        ws.cell(row=row, column=2, value=heading).font = styles.section
        for text in lines:
            row += 1
            cell = ws.cell(row=row, column=2, value=text)
            cell.font = styles.body
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        row += 2


def build_inputs_sheet(ws: Worksheet, styles: Styles, inputs: WorkbookInputs) -> None:
    _paint_surface(ws, styles, 32, 9)
    for col, width in {"A": 3, "B": 34, "C": 16, "D": 52, "E": 3, "F": 40, "G": 18}.items():
        ws.column_dimensions[col].width = width
    ws["B2"] = "Inputs"
    ws["B2"].font = styles.title
    ws["B3"] = "Change the orange cells. Everything else updates."
    ws["B3"].font = styles.subtitle

    r = INPUT_ROWS
    ws.cell(row=5, column=2, value="Your household").font = styles.section
    _input_row(
        ws,
        styles,
        r["HouseholdSize"],
        "People in the household",
        4,
        "0",
        "PMBEJD's wage scenarios use 4",
    )
    _input_row(
        ws,
        styles,
        r["MonthlyIncome"],
        "Monthly household income",
        NMW_MONTHLY_ZAR,
        RAND,
        "Default: one full-time National Minimum Wage worker (R30,23/hr, 21 days)",
    )
    _input_row(
        ws,
        styles,
        r["IncomeGrowth"],
        "Income growth per year",
        0.05,
        PCT,
        "The NMW rose 5% in March 2026",
    )
    _input_row(
        ws,
        styles,
        r["FoodShareLimit"],
        "Food share warning level",
        0.40,
        PCT,
        "Projection highlights months where food takes more than this share of income",
    )

    ws.cell(row=11, column=2, value="Monthly costs today").font = styles.section
    _input_row(
        ws,
        styles,
        r["FoodSpend"],
        "Food",
        "=BasketCost*HouseholdSize/BasketHouseholdSize",
        RAND,
        "PMBEJD basket scaled to your household. Type over it with your own figure.",
    )
    _input_row(ws, styles, r["Transport"], "Transport", 1200, RAND, "Example value")
    _input_row(ws, styles, r["Electricity"], "Electricity", 800, RAND, "Example value")
    _input_row(
        ws,
        styles,
        r["OtherEssentials"],
        "Other essentials",
        1500,
        RAND,
        "Example value: rent, school, airtime",
    )
    _input_row(
        ws,
        styles,
        r["OtherInflation"],
        "Inflation on non-food costs",
        round(inputs.latest_cpi_headline_yoy, 4),
        PCT,
        f"Default: headline CPI YoY, {inputs.as_of_cpi:%b %Y}",
    )

    ws.cell(row=18, column=2, value="Food price scenario").font = styles.section
    _input_row(ws, styles, r["Scenario"], "Scenario", "Base", "@", "Low, Base, High or Custom")
    _input_row(
        ws,
        styles,
        r["CustomFoodInflation"],
        "Custom food inflation per year",
        0.08,
        PCT,
        "Used when Scenario is Custom",
    )
    _input_row(
        ws,
        styles,
        r["FoodInflation"],
        "Food inflation used",
        '=IF(Scenario="Custom",CustomFoodInflation,'
        "INDEX(Scenarios!$C$5:$C$7,MATCH(Scenario,Scenarios!$B$5:$B$7,0)))",
        PCT,
        "Calculated from the scenario",
        editable=False,
    )

    ws.cell(row=23, column=2, value="Reference data from the lakehouse").font = styles.section
    _input_row(
        ws,
        styles,
        r["BasketCost"],
        "PMBEJD basket cost",
        round(inputs.latest_basket_zar, 2),
        RAND,
        f"{inputs.as_of_basket:%B %Y}, family of {BASKET_HOUSEHOLD_SIZE}",
        editable=False,
    )
    _input_row(
        ws,
        styles,
        r["BasketHouseholdSize"],
        "Basket household size",
        BASKET_HOUSEHOLD_SIZE,
        "0",
        "PMBEJD methodology",
        editable=False,
    )
    _input_row(
        ws,
        styles,
        r["CpiFoodYoY"],
        "CPI food inflation (YoY)",
        round(inputs.latest_cpi_food_yoy, 4),
        PCT,
        f"Stats SA via OECD, {inputs.as_of_cpi:%b %Y}",
        editable=False,
    )

    dropdown = DataValidation(type="list", formula1='"Low,Base,High,Custom"', allow_blank=False)
    dropdown.error = "Pick Low, Base, High or Custom"
    ws.add_data_validation(dropdown)
    dropdown.add(f"C{r['Scenario']}")

    for name, row in INPUT_ROWS.items():
        _define(ws.parent, name, ws.title, f"C{row}")

    build_result_cards(ws, styles)


RESULTS = [
    ("Food cost per month in 12 months", f"=Projection!E{5 + PROJECTION_MONTHS}", RAND),
    (
        "Extra food cost per month vs today",
        f"=Projection!E{5 + PROJECTION_MONTHS}-Projection!E5",
        RAND,
    ),
    ("Surplus or shortfall today", "=Projection!J5", RAND),
    ("Surplus or shortfall in 12 months", f"=Projection!J{5 + PROJECTION_MONTHS}", RAND),
    ("Food share of income today", "=Projection!K5", PCT),
    ("Food share of income in 12 months", f"=Projection!K{5 + PROJECTION_MONTHS}", PCT),
    (
        "Income needed in 12 months to stay under the food share warning level",
        f"=Projection!E{5 + PROJECTION_MONTHS}/FoodShareLimit",
        RAND,
    ),
]


def build_result_cards(ws: Worksheet, styles: Styles) -> None:
    ws.cell(row=5, column=6, value="Results").font = styles.section
    for offset, (label, formula, fmt) in enumerate(RESULTS):
        row = 6 + offset * 2
        label_cell = ws.cell(row=row, column=6, value=label)
        label_cell.font = styles.note
        label_cell.alignment = Alignment(wrap_text=True)
        value_cell = ws.cell(row=row + 1, column=6, value=formula)
        value_cell.font = styles.kpi_font
        value_cell.number_format = fmt
        for col in (6, 7):
            ws.cell(row=row, column=col).fill = styles.band_fill
            ws.cell(row=row + 1, column=col).fill = styles.band_fill
    shortfall_cells = "F11:F13"  # today and month-12 surplus values
    ws.conditional_formatting.add(
        shortfall_cells, CellIsRule(operator="lessThan", formula=["0"], font=styles.danger_font)
    )


def build_scenarios_sheet(ws: Worksheet, styles: Styles, inputs: WorkbookInputs) -> None:
    _paint_surface(ws, styles, 12, 6)
    for col, width in {"A": 3, "B": 14, "C": 22, "D": 64}.items():
        ws.column_dimensions[col].width = width
    ws["B2"] = "Food price scenarios"
    ws["B2"].font = styles.title
    _header_row(ws, styles, 4, ["Scenario", "Annual food inflation", "Basis"])
    for offset, scenario in enumerate(inputs.scenarios):
        row = 5 + offset
        ws.cell(row=row, column=2, value=scenario.name).font = styles.body
        cell = ws.cell(row=row, column=3, value=scenario.annual_food_inflation)
        cell.number_format, cell.font = PCT, styles.body
        ws.cell(row=row, column=4, value=scenario.basis).font = styles.body
    row = 5 + len(inputs.scenarios)
    ws.cell(row=row, column=2, value="Custom").font = styles.body
    custom = ws.cell(row=row, column=3, value="=CustomFoodInflation")
    custom.number_format, custom.font = PCT, styles.body
    ws.cell(row=row, column=4, value="Whatever you type on the Inputs sheet").font = styles.body


def build_projection_sheet(ws: Worksheet, styles: Styles, start_month: date) -> None:
    last_row = 5 + PROJECTION_MONTHS
    _paint_surface(ws, styles, last_row + 22, 12)
    ws.column_dimensions["A"].width = 3
    for col in "BCDEFGHIJK":
        ws.column_dimensions[col].width = 15
    ws["B2"] = "Month by month projection"
    ws["B2"].font = styles.title
    headers = [
        "Month #",
        "Month",
        "Income",
        "Food",
        "Transport",
        "Electricity",
        "Other",
        "Total costs",
        "Surplus",
        "Food share",
    ]
    _header_row(ws, styles, 4, headers)
    for m in range(PROJECTION_MONTHS + 1):
        row = 5 + m
        year, month = divmod(start_month.month - 1 + m, 12)
        values = [
            m,
            date(start_month.year + year, month + 1, 1),
            f"=MonthlyIncome*(1+IncomeGrowth)^(B{row}/12)",
            f"=FoodSpend*(1+FoodInflation)^(B{row}/12)",
            f"=Transport*(1+OtherInflation)^(B{row}/12)",
            f"=Electricity*(1+OtherInflation)^(B{row}/12)",
            f"=OtherEssentials*(1+OtherInflation)^(B{row}/12)",
            f"=SUM(E{row}:H{row})",
            f"=D{row}-I{row}",
            f"=E{row}/D{row}",
        ]
        formats = ["0", "mmm yyyy", RAND, RAND, RAND, RAND, RAND, RAND, RAND, PCT]
        for offset, (value, fmt) in enumerate(zip(values, formats, strict=True)):
            cell = ws.cell(row=row, column=2 + offset, value=value)
            cell.number_format, cell.font = fmt, styles.body
    ws.conditional_formatting.add(
        f"J5:J{last_row}", CellIsRule(operator="lessThan", formula=["0"], font=styles.danger_font)
    )
    ws.conditional_formatting.add(
        f"K5:K{last_row}", FormulaRule(formula=["K5>FoodShareLimit"], fill=styles.warn_fill)
    )
    ws.freeze_panes = "B5"

    chart = LineChart()
    chart.title = "Income vs total costs"
    chart.y_axis.title = "Rand per month"
    chart.y_axis.numFmt = RAND_WHOLE
    chart.height, chart.width = 8, 22
    data = Reference(ws, min_col=4, min_row=4, max_row=last_row)
    costs = Reference(ws, min_col=9, min_row=4, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.add_data(costs, titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=3, min_row=5, max_row=last_row))
    _colour_series(chart, [load_palette().purple, load_palette().mango])
    ws.add_chart(chart, f"B{last_row + 3}")


def build_sensitivity_sheet(ws: Worksheet, styles: Styles) -> None:
    first_row, first_col = 6, 3
    _paint_surface(ws, styles, first_row + len(FOOD_STEPS) + 4, first_col + len(INCOME_STEPS) + 2)
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 24
    ws["B2"] = "Sensitivity: surplus in 12 months"
    ws["B2"].font = styles.title
    ws["B3"] = (
        "Rows: food inflation per year. Columns: income growth per year. Other inputs as set."
    )
    ws["B3"].font = styles.subtitle
    ws.cell(row=first_row - 1, column=2, value="Food inflation \\ income growth").font = styles.note
    _header_row(ws, styles, first_row - 1, [f"{g:.0%}" for g in INCOME_STEPS], start_col=first_col)
    for i, food in enumerate(FOOD_STEPS):
        row = first_row + i
        label = ws.cell(row=row, column=2, value=food)
        label.number_format, label.font, label.fill = PCT, styles.header_font, styles.header_fill
        for j, growth in enumerate(INCOME_STEPS):
            col = first_col + j
            ws.column_dimensions[ws.cell(row=row, column=col).column_letter].width = 14
            formula = (
                f"=MonthlyIncome*(1+{growth})"
                f"-(FoodSpend*(1+$B{row})+(Transport+Electricity+OtherEssentials)*(1+OtherInflation))"
            )
            cell = ws.cell(row=row, column=col, value=formula)
            cell.number_format, cell.font = RAND_WHOLE, styles.body
    palette = load_palette()
    last_col_letter = ws.cell(row=1, column=first_col + len(INCOME_STEPS) - 1).column_letter
    ws.conditional_formatting.add(
        f"C{first_row}:{last_col_letter}{first_row + len(FOOD_STEPS) - 1}",
        ColorScaleRule(
            start_type="min",
            start_color=excel_hex(palette.mango),
            mid_type="num",
            mid_value=0,
            mid_color=excel_hex(palette.white),
            end_type="max",
            end_color=excel_hex(palette.mint_deep),
        ),
    )


def build_history_sheet(ws: Worksheet, styles: Styles, inputs: WorkbookInputs) -> None:
    history = inputs.history
    last_row = 4 + len(history)
    _paint_surface(ws, styles, last_row + 2, 8)
    ws.column_dimensions["A"].width = 3
    for col in "BCDEF":
        ws.column_dimensions[col].width = 20
    ws["B2"] = "Basket history"
    ws["B2"].font = styles.title
    _header_row(
        ws,
        styles,
        4,
        ["Month", "PMBEJD basket", "Basket if it tracked CPI food", "Basket YoY", "CPI food YoY"],
    )
    formats = ["mmm yyyy", RAND, RAND, PCT, PCT]
    for i, record in enumerate(history.itertuples(index=False), start=5):
        values = [
            record.month.date(),
            record.basket_cost_zar,
            record.basket_if_cpi_food_zar,
            record.basket_yoy,
            record.cpi_food_yoy,
        ]
        for offset, (value, fmt) in enumerate(zip(values, formats, strict=True)):
            clean = None if value != value else value  # NaN -> empty cell
            cell = ws.cell(row=i, column=2 + offset, value=clean)
            cell.number_format, cell.font = fmt, styles.body
    ws.freeze_panes = "B5"

    chart = LineChart()
    chart.title = "PMBEJD basket vs the same basket grown with CPI food"
    chart.y_axis.numFmt = RAND_WHOLE
    chart.height, chart.width = 9, 24
    chart.add_data(
        Reference(ws, min_col=3, max_col=4, min_row=4, max_row=last_row), titles_from_data=True
    )
    chart.set_categories(Reference(ws, min_col=2, min_row=5, max_row=last_row))
    palette = load_palette()
    _colour_series(chart, [palette.mango, palette.purple])
    ws.add_chart(chart, "H4")


def _colour_series(chart: LineChart, colours: list[str]) -> None:
    for series, colour in zip(chart.series, colours, strict=False):
        series.graphicalProperties.line.solidFill = excel_hex(colour)
        series.graphicalProperties.line.width = 28000
        series.smooth = False


def build_workbook(inputs: WorkbookInputs, target: Path) -> Path:
    styles = Styles(load_palette())
    wb = Workbook()
    start = wb.active
    start.title = "Start here"
    build_start_sheet(start, styles, inputs)
    build_inputs_sheet(wb.create_sheet("Inputs"), styles, inputs)
    build_scenarios_sheet(wb.create_sheet("Scenarios"), styles, inputs)
    # Month 0 is the latest basket month ("today"); months 1 to 12 are projected.
    build_projection_sheet(wb.create_sheet("Projection"), styles, inputs.as_of_basket)
    build_sensitivity_sheet(wb.create_sheet("Sensitivity"), styles)
    build_history_sheet(wb.create_sheet("History"), styles, inputs)
    wb.active = 1  # open on Inputs
    target.parent.mkdir(parents=True, exist_ok=True)
    wb.save(target)
    return target
