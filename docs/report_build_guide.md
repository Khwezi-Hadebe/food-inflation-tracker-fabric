# Power BI report build guide

Four pages on the Direct Lake model in `docs/semantic_model.md`. Import
`fabric/report/theme.json` before building (View > Themes > Browse for themes). The theme gives
mint page backgrounds, white rounded cards with a soft purple shadow, purple text and mango as
the single accent colour.

## Layout rules I follow on every page

- Canvas 1280 x 720. A 24 px margin and 16 px gutters, so cards line up on a simple grid.
- Top band (height 96): page title as a text box, a one-line subtitle in the muted colour, and
  the "data as of" card on the right.
- KPI cards in a row under the band, then one large visual and one or two supporting visuals.
- Mango only for the series or number the page is about. Everything else is purple or muted.
- Titles say what the chart shows, in plain words. No bold body text, no em dashes.
- Every visual has alt text (Format > General > Alt text) describing the takeaway.
- Empty states: on cards, set "Show blank as" to a short message, for example "No data yet".

## Page 1: Overview

Question: how expensive is food for low-income households right now?

| Visual | Fields | Notes |
| --- | --- | --- |
| Card | Latest Basket Cost | Callout in purple; label "Household food basket, family of 7" |
| Card | Latest Basket YoY % | Mango if above Latest CPI Food YoY % (conditional formatting, field value) |
| Card | Latest CPI Food YoY % | Label "Official food inflation (Stats SA)" |
| Card | Hours Of NMW Work For Basket | Label "Hours at minimum wage to buy the basket" |
| Card | Latest Basket Month | Format `mmmm yyyy`, placed top right as "data as of" |
| Line chart | Date[month] x Basket Cost | Mango line, 2.5 px; markers off; spans Sept 2020 onwards |
| Text box | Two sentences on what the basket is | Source: PMBEJD, link to pmbejd.org.za |

## Page 2: Basket vs official food inflation

Question: does the low-income basket move with official food CPI?

| Visual | Fields | Notes |
| --- | --- | --- |
| Line chart | Date[month] x Basket Cost and Basket If CPI Food | Basket in mango, CPI benchmark in purple dashed; title "The basket vs the same basket grown with food CPI" |
| Line chart | Date[month] x Basket YoY % and CPI Food YoY % | Same colours; constant line at 0 |
| Column chart | Date[month] x Basket vs CPI Food Gap (pp) | Conditional colour: mango above 0, purple soft below 0 |
| Slicer | Date[year] | Tile style, single row |
| Card | Basket Change Since Sept 2020 % | |

## Page 3: Forecast

Question: where is the basket heading over the next 12 months, and how much do I trust that?

| Visual | Fields | Notes |
| --- | --- | --- |
| Line chart | Date[month] x Basket Actual Or Forecast, Forecast Basket Lower 80, Forecast Basket Upper 80 | Actuals mango; bounds purple soft at 60% transparency. Use an error band (Analytics pane) on Forecast Basket if your Power BI version has it |
| Card | Forecast Basket YoY In 12 Months % | |
| Card | Holt Holdout MAPE % and Drift Holdout MAPE % | Side by side, with a text box: "Average error on the last 12 months, held out" |
| Table | Forecast[month], Forecast Basket, bounds | Rand format, no totals |
| Text box | How the forecast works in three lines | Holt's linear trend on log values; 80% band is approximate |

## Page 4: Household what-if

Question: what does a food price rise mean for my household's budget?

| Visual | Fields | Notes |
| --- | --- | --- |
| Slider | Food Inflation Scenario | Default 5%; label "Food price rise over the next 12 months" |
| Slider | Household Size | Default 4 |
| Slider | Monthly Income | Default R5 079 (one full-time minimum wage worker) |
| Card | Household Food Cost Today | |
| Card | Household Food Cost In 12 Months | Mango callout |
| Card | Extra Food Cost Per Month | |
| Gauge | Food Share Of Income In 12 Months % | Min 0, max 1, target 0.4; mango needle |
| Card | Money Left After Food In 12 Months | Danger colour when negative |
| Text box | Link to the Excel workbook | The workbook adds transport, electricity and other costs plus a sensitivity grid |

## Publishing

- Save the report to the same workspace. No refresh schedule is needed for Direct Lake.
- Capture the screenshots listed in `docs/screenshots/README.md`.
