# gb-demand-forecast
This project serves as a demand forecast on Industrial and utilities: day-ahead half-hourly GB electricity demand from NESO open data.

This includes forecasting with back-testing and intervals, packaging, MLflow, Docker, API, CI/CD, scheduled scoring, monitoring, then replicating the same system on Databricks and on Azure ML

## Data Source

The data is historic demand data provided by NESO which contains historic electricity demand, interconnector, hydro storage pumping, Non-BM Short Term Operating Reserve (STOR), wind and solar outturn data. We will mainly be interested in the electricity demand for this forecasting project.

For convenience, it is likely I use both the recent 2024 & 2025 csv demand data files, however this projects data_module allows for one or more files as they are prepped, validated and combined.

Further information on the fields of data and where the files can be found is: [NESO Historic Data](https://www.neso.energy/data-portal/historic-demand-data)

No data is committed - You must download and place any NESO historic demand data csv files (do not rename) within the folder data/raw (create raw directory if doesn't exist). Any demand data files within this directory will be seen and ingested by the data_module

## Notable files
**tests/test_data_module.py**
- Pytest test suite that validated the data_module functions as expected assertions

**src/gb_demand_forecast/data_module.py**
- A data_module that handles the loading of raw NESO demand data files, adding localised timestamps (UTC, europe/London), validation handling (raise custom exceptions of data validation errors), builds a concatenated dataset if more than one file exists, and an additional daily_summary function that can be utilised for a daily summarised aggregation on demand data 'ND'

**scripts/build_dataset.py**
- An overall script that utilises the data_module function to build and return a combined dataset of all histori

## How to Run the tests & script

**Makefile** holds a few cl commands. Which means to run the test, all you need to run is "make test" which under the hood runs "uv run pytest -q". There are 3 other make targets.
1. make test - Runs all test_ suites using pytest - check all pass before committing
2. make lint - Runs ruff check and format to check before commit (check only)
3. make format - Does the same as lint, except with the argument to fix any issues found (check + fix)
4. make build_script - Runs the build_script that utilises the data_module and outputs reconciliation values to validate working

## Dependencies

This build includes;

**Full Dependencies**
- Pandas
- Matplotlib

**dev Dependencies**
- ipykernel
- ruff
- pytest
- pre-commit
- python-dotenv
