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

# # 01 Ingest raw files
#
# Downloads the two public sources into the lakehouse `Files/raw` area:
#
# - Stats SA CPI (headline and food) from the OECD SDMX API, saved as CSV.
# - PMBEJD Household Affordability Index PDFs (September 2020 onwards), parsed into
#   `Files/raw/pmbejd/basket_points.csv`.
#
# The logic lives in the `food_inflation` Python package, attached to this workspace through the
# `env_food_inflation` Environment (see `fabric/README.md`). PDFs already in the lakehouse are not
# downloaded again.

# CELL ********************

from datetime import date

from food_inflation.config import LakehousePaths
from food_inflation.ingest.cpi import download_cpi
from food_inflation.ingest.pmbejd import ingest_pmbejd

paths = LakehousePaths.fabric()
START_MONTH = date(2019, 1, 1)  # CPI needs 12 months before the basket starts for YoY

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

cpi_file = download_cpi(paths, START_MONTH)
basket_file = ingest_pmbejd(paths, START_MONTH, delay_seconds=0.5)
print(cpi_file, basket_file, sep="\n")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
