# Food Inflation Tracker: common commands. Run `make help` for the list.

.PHONY: help setup paths ingest pipeline workbook report theme all wheel test test-live lint format clean

help:  ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-12s %s\n", $$1, $$2}'

setup:  ## Create the Python 3.12 venv and install pinned dependencies (incl. local PySpark)
	uv sync

paths:  ## Show where the local lakehouse lives
	uv run food-inflation paths

ingest:  ## Download Stats SA CPI and the PMBEJD reports into lakehouse/Files/raw (2 to 3 min first time)
	uv run food-inflation ingest

pipeline:  ## Build bronze, silver and gold Delta tables plus the forecast with local Spark
	uv run food-inflation pipeline

workbook:  ## Generate outputs/household_food_budget_what_if.xlsx from the gold exports
	uv run food-inflation workbook

report:  ## Regenerate docs/findings.md and the README charts from the gold exports
	uv run food-inflation report

theme:  ## Regenerate the Power BI theme (fabric/report/theme.json) from theme/tokens.json
	uv run food-inflation theme

all: ingest pipeline workbook report  ## Download, build every table, regenerate workbook and findings

wheel:  ## Build the package wheel to attach to a Fabric Environment
	uv build --wheel

test:  ## Run the test suite (offline; Spark tests need Java 17+)
	uv run pytest

test-live:  ## Check the two live data sources still respond in the expected format
	uv run pytest -m network

lint:  ## Check lint rules and formatting
	uv run ruff check .
	uv run ruff format --check .

format:  ## Auto-fix lint issues and format the code
	uv run ruff check --fix .
	uv run ruff format .

clean:  ## Remove caches (keeps downloaded data and the local lakehouse)
	rm -rf .pytest_cache .ruff_cache dist
