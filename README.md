# dld-databricks
Rebuilding the Dubai Land Department property warehouse on Databricks: Delta Lake, Auto Loader, star schema and dashboard.
## Pipeline
Azure Blob -> landing volume -> raw -> stg -> core -> mart -> dashboard

Catalog: `dld` with schemas `raw`, `stg`, `core`, `mart`, `meta`.

## Project structure
| Folder | Purpose |
|---|---|
| `sql/ddl/` | Numbered SQL setup files run once each by the migration ledger |
| `sql/dq/` | One SQL file per data quality rule |
| `sql/mart/` | SQL that builds the gold views and tables for the dashboard |
| `etl/` | Reusable Python code for loading, cleaning, matching and merging |
| `checks/` | Scripts that prove the data is right (counts, keys, reconciliation) |
| `tests/` | pytest tests on small made-up data |
| `notebooks/` | One notebook per milestone, D1 to D9 |
| `config/` | Settings such as expected columns per file type |
| `resources/` | Job definitions for deployment with a bundle |
| `notes/` | `learning_log.md` and `decisions.md` |

## Status
- [x] Git folder connected
- [ ] D1 Foundation: catalog, schemas, volumes, migration ledger, first test
- [ ] D2 to D9

## Rules
- No secrets or data files in Git (the SAS URL is never committed).
- A SQL migration is never edited after it has run. Changes go in a new file.