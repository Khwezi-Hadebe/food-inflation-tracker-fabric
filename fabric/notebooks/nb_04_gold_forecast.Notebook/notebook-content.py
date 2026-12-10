# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse_name": "lh_food_inflation"
# META     }
# META   }
# META }

# MARKDOWN ********************

# # 04 Gold and forecast
#
# Builds the tables the semantic model reads:
#
# | Table | Grain |
# | --- | --- |
# | `gold_fact_food_inflation` | month |
# | `gold_forecast` | series x future month |
# | `gold_forecast_metrics` | series |
# | `gold_dim_date` | month (contiguous over actuals and forecast) |
#
# The forecast is Holt's linear trend on the log of each series. The fact table is about a
# hundred rows, so the forecast runs in pandas on the driver, then is written back as Delta.

# PARAMETERS CELL ********************

HORIZON_MONTHS = 12

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

from food_inflation.config import LakehousePaths
from food_inflation.pipeline import export_gold_csvs, run_gold

paths = LakehousePaths.fabric()
run_gold(spark, paths, horizon=HORIZON_MONTHS)
export_gold_csvs(spark, paths)  # small CSV copies in Files/exports for the Excel workbook

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

display(spark.read.format("delta").load(paths.table("gold_forecast_metrics")))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
