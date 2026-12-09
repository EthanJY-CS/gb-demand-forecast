.PHONY: test lint format data_module

data_module:
	uv run python src/gb_demand_forecast/data_module.py

test:
	uv run pytest -q

lint:
	uv run ruff check
	uv run ruff format --check

format:
	uv run ruff check --fix
	uv run ruff format
