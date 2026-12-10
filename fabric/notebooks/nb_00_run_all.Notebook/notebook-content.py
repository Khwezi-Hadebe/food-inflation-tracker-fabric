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

# # 00 Run all
#
# Runs the four notebooks in order as one DAG. Schedule this notebook monthly (PMBEJD publishes
# in the last week of each month, Stats SA CPI around the third week).

# CELL ********************

dag = {
    "activities": [
        {"name": "ingest", "path": "nb_01_ingest_raw", "timeoutPerCellInSeconds": 1800},
        {"name": "bronze", "path": "nb_02_bronze", "dependencies": ["ingest"]},
        {"name": "silver", "path": "nb_03_silver", "dependencies": ["bronze"]},
        {
            "name": "gold",
            "path": "nb_04_gold_forecast",
            "dependencies": ["silver"],
            "args": {"HORIZON_MONTHS": 12},
        },
    ],
    "concurrency": 1,
}
notebookutils.notebook.runMultiple(dag)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
