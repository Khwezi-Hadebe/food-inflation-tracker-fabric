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

# # 03 Silver
#
# Types and de-duplicates both sources.
#
# - `silver_cpi_monthly`: one row per month and series (`headline`, `food`).
# - `silver_food_basket_monthly`: one row per month. A month appears in up to three PMBEJD
#   reports; the latest report wins, and the first published value and revision are kept.

# CELL ********************

from food_inflation.config import LakehousePaths
from food_inflation.pipeline import run_silver

paths = LakehousePaths.fabric()
run_silver(spark, paths)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# Data quality check: which basket months were revised after first publication?

# CELL ********************

# MAGIC %%sql
# MAGIC SELECT month, first_published_zar, basket_cost_zar, revision_zar, report_count
# MAGIC FROM silver_food_basket_monthly
# MAGIC WHERE revision_zar <> 0
# MAGIC ORDER BY month

# METADATA ********************

# META {
# META   "language": "sparksql",
# META   "language_group": "synapse_pyspark"
# META }
