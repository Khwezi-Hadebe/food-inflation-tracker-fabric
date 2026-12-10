# Food Inflation Tracker: common commands. Run `make help` for the list.

.PHONY: help setup paths ingest pipeline test test-live lint format clean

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
