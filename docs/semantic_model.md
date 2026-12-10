# Semantic model

A Direct Lake semantic model on the `lh_food_inflation` lakehouse. Direct Lake reads the Delta
tables in place, so there is no import refresh to schedule; the model sees new data as soon as
the notebooks finish.

## Tables

| Model table | Lakehouse table | Grain | Key columns |
| --- | --- | --- | --- |
| Fact Food Inflation | `gold_fact_food_inflation` | month | `month`, `basket_cost_zar`, `cpi_food_index`, `cpi_headline_index`, `basket_if_cpi_food_zar`, precomputed `*_yoy` and `*_mom` |
| Forecast | `gold_forecast` | series x future month | `series`, `month`, `forecast`, `lower_80`, `upper_80`, `implied_yoy` |
| Forecast Metrics | `gold_forecast_metrics` | series | `holt_mape`, `drift_mape`, `alpha`, `beta`, `history_months` |
| Date | `gold_dim_date` | month | `month`, `year`, `quarter`, `month_short`, `year_month`, `year_month_key` |
| Food Inflation Scenario | calculated (what-if) | 0% to 20% in 0.5% steps | `Value` |
| Household Size | calculated (what-if) | 1 to 10 | `Value` |
| Monthly Income | calculated (what-if) | R2 000 to R30 000 in R250 steps | `Value` |

## Relationships

```mermaid
erDiagram
    DATE ||--o{ FACT_FOOD_INFLATION : "month"
    DATE ||--o{ FORECAST : "month"
    DATE {
        date month PK
        int year
        int quarter
        string month_short
        int year_month_key
    }
    FACT_FOOD_INFLATION {
        date month FK
        double basket_cost_zar
        double cpi_food_index
        double cpi_headline_index
        double basket_if_cpi_food_zar
    }
    FORECAST {
        string series
        date month FK
        double forecast
        double lower_80
        double upper_80
    }
    FORECAST_METRICS {
        string series
        double holt_mape
        double drift_mape
    }
```

- Both relationships are one-to-many, single direction, from Date to the fact tables.
- Forecast Metrics and the what-if tables are disconnected on purpose.
- Sort `Date[month_short]` by `Date[month_number]`, and `Date[year_month]` by `Date[year_month_key]`.
- Hide the raw numeric columns in the fact tables; report authors use measures.
- `Date` is not marked as a date table because it has one row per month. The measures shift
  months with `EDATE` instead of DATEADD (see the header of `measures.dax`).

## Measures

All measures are in `fabric/semantic_model/measures.dax`, grouped as:

| Folder | Measures |
| --- | --- |
| Basket | Basket Cost, Latest Basket Month, Latest Basket Cost, First Basket Cost, Basket Change Since Sept 2020 %, Basket YoY %, Basket MoM %, Latest Basket YoY %, Basket If CPI Food, Basket Above CPI Benchmark, NMW Hourly Rate, Hours Of NMW Work For Basket |
| CPI | CPI Food Index, CPI Headline Index, CPI Food YoY %, CPI Headline YoY %, Latest CPI Month, Latest CPI Food YoY %, Basket vs CPI Food Gap (pp) |
| Forecast | Forecast Basket, Forecast Basket Lower 80, Forecast Basket Upper 80, Basket Actual Or Forecast, Forecast CPI Food Index, Forecast Basket YoY In 12 Months %, Holt Holdout MAPE %, Drift Holdout MAPE % |
| What-if | Food Inflation Scenario Value, Household Size Value, Monthly Income Value, Household Food Cost Today, Household Food Cost In 12 Months, Extra Food Cost Per Month, Food Share Of Income In 12 Months %, Money Left After Food In 12 Months |

Formats: rand measures `"R" #,##0`, percentage measures `0.0%`, `Hours Of NMW Work For Basket`
as `0.0`.
