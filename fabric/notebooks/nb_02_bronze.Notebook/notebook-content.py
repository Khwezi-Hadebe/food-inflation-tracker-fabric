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

# # 02 Bronze
#
# Loads the raw CSVs into Delta tables exactly as received (every column a string) and adds
# `_source` and `_ingested_at` lineage columns.
#
# | Table | Source file |
# | --- | --- |
# | `bronze_cpi_raw` | `Files/raw/cpi/oecd_cpi_zaf.csv` |
# | `bronze_pmbejd_basket_points` | `Files/raw/pmbejd/basket_points.csv` |

# CELL ********************

from food_inflation.config import LakehousePaths
from food_inflation.pipeline import run_bronze

paths = LakehousePaths.fabric()
run_bronze(spark, paths)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

display(spark.read.format("delta").load(paths.table("bronze_cpi_raw")).limit(10))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
