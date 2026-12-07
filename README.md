# This is the complete template for Data Science Projects
## Template Guidance
This template serves as the base data science project structure for any new starting project in data science, including all relevant file structure, reproducable environment builds, dependencies, and tests.

## Install and setup guide - Starting a new project from this template

1. On GitHub, click **Use this template** and create the new repo. Clone it using the SSH URL.
2. Rename the package folder: `src/ds_project_template/` to `src/<new_name>/`
   (lowercase, underscores, a valid Python name, for example `gb_demand_forecast`).
3. Edit `pyproject.toml`:
   - `name` (hyphens are fine, for example `gb-demand-forecast`) and `description`
4. Update imports: replace `ds_project_template` with `<new_name>` in `tests/` and any code.
5. Update the README file, updating the title and description, and delete this checklist section
6. Run `uv sync`, then `make test` and `make lint`. Both must pass before you go further.
7. Run `uv run pre-commit install` (hooks are local to each clone, so this is needed every time).
8. Copy `.env.example` to `.env` and fill in real values. Never commit `.env`.
9. Check nothing was missed: `grep -ri "ds_project_template\|ds-project-template" .` should return nothing
   (ignore `.git` and `.venv`).
10. Delete `example.py` and `tests/test_example.py` once you have real code and tests.
11. Add project-specific dependencies with `uv add <package>` (see "Common additions").

## Folder Structure
The folder structure is setup to include all the basic folders you would need for Data Science

**Folders**

src
- reusable python modules, the code you import

tests
- tests for your code

scripts
- python and bash scripts, plus .ipynb notebooks.

data
- Raw data for the project (kept out of source control)

results
- outputs such as checkpoints, figures, tables (heavy files kept out of source control)

docs
- Documentation, such as markdown

**Files**

pyproject.toml
- The project's ID card and settings: name, Python version, dependencies (with version ranges), and the config for ruff and pytest. One place for everything.

uv.lock
- The lockfile, which pins every dependency and its dependencies to exact versions

.python-version
- Pins which Python version uv uses.

.gitignore
- Files Git must never track: .env, .venv, data/ and results/ contents, __pycache__, and so on.

.env / .env.example
- .env holds real secrets and is ignored. .env.example lists the variable names with fake values so others know what to set. It's committed, and this is how a secret never reaches Git.

.pre-commit-config.yaml
- Lists the checks that run automatically before every commit.

Makefile
- Named shortcuts for commands (explained below).

README.md
- What this is, how to install it, how to run the tests.

src/.../example.py and tests/test_example.py
- A tiny pure function and its test, so you can prove the whole machine works.

## How to Run the tests

**Makefile** holds a few cl commands. Which means to run the test, all you need to run is "make test" which under the hood runs "uv run pytest -q". There are 2 other make targets.
1. make lint - Runs ruff check and format to check before commit (check only)
2. make format - Does the same as lint, except with the argument to fix any issues found (check + fix)

## Dependencies

The template is minimal in dependencies. This build includes;

**Full Dependencies**
- Pandas
- Matplotlib

**dev Dependencies**
- ipykernel
- ruff
- pytest
- pre-commit

**Common Additions** to these dependencies per data science project can be but not limited to;
- scikit-learn
- lightgbm
- duckdb
- mlflow
