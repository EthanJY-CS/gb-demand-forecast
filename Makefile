.PHONY: test lint format build_script

build_script:
	uv run python scripts/build_dataset.py

test:
	uv run pytest -q

lint:
	uv run ruff check
	uv run ruff format --check

format:
	uv run ruff check --fix
	uv run ruff format
