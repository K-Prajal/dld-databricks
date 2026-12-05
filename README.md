# dld-databricks

A rebuild of the Dubai Land Department (DLD) property data warehouse on Databricks, using Delta Lake, Auto Loader, a star schema and a dashboard. This is a learning project, built on Databricks Free Edition.

## Pipeline

Azure Blob -> landing volume -> raw -> stg -> core -> mart -> dashboard

Catalog `dld`, with schemas `raw`, `stg`, `core`, `mart` and `meta`.

## Status

| Milestone | Scope | Status |
|---|---|---|
| D1 | Foundation: catalog, schemas, volumes, migration ledger, first test | Done |
| D2 | Ingestion: source files to landing volume, raw tables, file registry, load log | Done |
| D3 to D5 | Staging, core dimensions, area matching, name bridges, conforming, fact merge | Done |
| D6 to D8 | Optional milestones | Not built, by choice |
| D9 | Mart tables, mart checks, reader access controls, dashboard, freshness alert (demo), maintenance policy | Done |

The project is closed at D9.

## How it works

- **Migrations:** every table is created by a numbered SQL file in `sql/ddl/`. `etl/migrate.py` applies each file once and records it in a ledger table with a SHA-256 hash of the file's bytes. An applied file is never edited. A fix goes in a new file (for example 019 to 020 for the reader row filter). `.gitattributes` enforces LF line endings on SQL files, so the hashes stay stable on every platform.
- **Ingestion:** source `.csv` and `.xlsx` files are copied into a volume. Auto Loader and COPY INTO load them into raw tables. All raw columns are text and carry lineage columns. A file registry (SHA-256) and a load log in `meta` record what was loaded.
- **Transformations:** `etl/` builds dimensions, resolves areas, builds name bridges, conforms staging data and merges the fact table.
- **Mart:** `etl/build_mart.py` runs the SQL in `sql/mart/`, which rebuilds the mart tables with `INSERT OVERWRITE`: date, monthly price, price percentiles and monthly market tables.
- **Access control:** a reader group with deny-by-default grants, plus a column mask and a row filter. These are demonstrations, and their limits are written in `notes/decisions.md`.
- **Checks:** `checks/run_all.py` runs small checks and `checks/check_reconcile.py` does reconciliation. Every check returns the same result shape, and each run's results are written to a check-run table in `meta`, grouped by a shared run ID. A check is only trusted after it has been made to fail once on purpose.
- **Dashboard:** `dashboards/dld_mart_dashboard.lvdash.json` is a Databricks dashboard with 4 pages and 10 widgets, built on the mart tables.
- **Maintenance:** table maintenance is left to Predictive Optimization (see D9-009 in `notes/decisions.md`).

## Project structure

| Folder | Purpose |
|---|---|
| `sql/ddl/` | Numbered SQL setup files, each run once by the migration ledger |
| `sql/mart/` | SQL for the mart tables and views |
| `sql/dq/` | Placeholder, not used |
| `etl/` | Python code for migration, loading, load logging, dimensions, area matching, name bridges, conforming, fact merge and mart build |
| `checks/` | Scripts that check the data is right |
| `tests/` | pytest tests for the migration runner, registry and file loaders, run inside Databricks |
| `notebooks/` | Notebooks for D1 and D2 |
| `dashboards/` | Exported dashboard definition (JSON) |
| `config/` | Placeholder, not used |
| `resources/` | Placeholder, not used. Jobs are recorded in `notes/decisions.md` |
| `notes/` | `decisions.md`, `learning_log.md` and `cheat_sheet.md` |

## Not included

- **Data:** no source data is in this repo. The files came from a private Azure Blob container.
- **Secrets:** the access token for that container is kept in a Databricks secret and is never in the code.
- **Jobs and dashboard:** a Databricks job is not stored in Git, so jobs are recorded in `notes/decisions.md`. The dashboard is exported as JSON.

## Limits

- Built on Databricks Free Edition (serverless only): no external locations, and all tables are managed.
- D6 to D8 were skipped on purpose.
- The source data is private, so this repo cannot be re-run end to end by others.

## Notes

Numbered design decisions are in `notes/decisions.md`. What I learned at each step is in `notes/learning_log.md`.
