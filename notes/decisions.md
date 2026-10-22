# Decisions

Each entry records a choice, why I made it, and what I rejected.

## D1-001: Where the `checkpoints` volume lives
**Date:** 2026-10-15

**Decision:** The `checkpoints` volume is in `dld.raw`, next to `landing`.

**Why:**
- Checkpoints only track the Auto Loader streams that fill raw tables, so they belong with those tables.
- If I rebuild `raw`, the checkpoints go with it. A leftover checkpoint in another schema could make Auto Loader skip files it has never loaded into the new tables.
- One schema means one set of permissions for loading.

**Rejected:**
- `dld.meta`: it keeps all bookkeeping together, but it separates the checkpoint from the tables it protects, and the stale-checkpoint risk above.
- `dld.core`: that schema is for finished facts and dimensions, not ingestion files.

**Consequence:** The volume's path is permanent once data is in it. Moving it later means recreating it and changing every path that points to it.

## D1-002: Where the `landing` volume lives
**Date:** 2026-10-15

**Decision:** `landing` is in `dld.raw`, at `/Volumes/dld/raw/landing/`.

**Why:** It holds the original files unchanged, and the brief uses this path.

**Rejected:** None. The brief fixed this one.

## D1-003: Setup SQL lives in files, not UI clicks
**Date:** 2026-10-15

**Decision:** The catalog, schemas and volumes are created by `sql/ddl/001_schemas.sql`, with `IF NOT EXISTS` on every statement.

**Why:** The file can be re-run safely, is tracked in Git, and the migration ledger can hash it. A migration is never edited after it runs, so changes go in a new file.

**Rejected:** Creating objects through the Catalog UI. It leaves no record and can't be repeated.

## D1-004: Display grains for the mart
**Date:** 2026-10-15

**Decision:** The main display grain is **area x month x property type**.
One row in the monthly price table = one property type, in one area,
in one calendar month.

A second grain, **all of Dubai x month x property type**, gives a
market-wide line to compare each area against.

**Business question this answers:**
How has the market price of each property type moved over time in
each area of Dubai, and how does each area compare with the whole market?

**Why:**
- It matches the question I want the dashboard to answer: price trends
  by property type in different places, for investment-style analysis.
- Property types are never blended in the mart, so property type has to
  be part of the grain.
- Medians can't be added up or averaged to a bigger grain. Each
  grain I display gets its own median, computed from the individual
  sale rows. The Dubai-wide median is NOT the average of area medians.
- Month is detailed enough to show trends without making each group
  too small.

**Rejected:**
- Project x month x property type: more detail, but many groups would
  have only a few sales, so the medians would be noisy. Can be added later.
- Building-level grain: same problem, even smaller groups.
- Year or quarter: hides the short-term trend I want to see.
- Day or week: too few sales per group, and DLD dates are processing
  stamps on weekdays only.
- Averaging monthly medians to get a yearly figure: mathematically wrong.

**Consequence:**
- The mart tables (for example `price_monthly`) and the percentile
  tables are built at this grain, and the dashboard reads only those.
- A new grain later means a new table, built from the sale rows,
  and not a roll-up of this one.
- Check sample sizes once real data is loaded. If many groups
  have very few sales, note it as a known limit.

  ## D1-005: Shape of the migration ledger
**Date:** 2026-10-16

**Decision:** `dld.meta.schema_migration` has three columns, all NOT NULL: `file_name`, `file_hash` (SHA-256, 64 hex characters) and `applied_at`. `file_name` is the key. Files are numbered with zero padding (`001_`, `004_`), so sorting by name gives the right order and gaps are allowed.

**Why:** A row missing its name, hash or time is useless as proof of what ran. The file name already identifies a migration.

**Rejected:**
- A separate version-number column: it repeats what the file name says.
- A primary key: Delta does not enforce uniqueness, so duplicates must be caught in code.

## D1-006: Hash the raw bytes of each file
**Date:** 2026-10-21

**Decision:** The ledger hash is SHA-256 of the file's raw bytes, read with `read_bytes()`.

**Why:** Any change at all, even one space, gives a different hash. I checked that this method reproduces the stored hash for `004_meta.sql`.

**Rejected:**
- Hashing text read through `read_text()`: it can translate line endings and hide a change.
- Using the file's modified time: copying a file changes it without changing the content.

## D1-007: An edited migration is refused, and nothing is applied
**Date:** 2026-10-21

**Decision:** `migrate.py` works in two phases. First it verifies every file already in the ledger (hash must match, file must exist). Only then does it apply new files. Any problem raises `RuntimeError`, so the job fails.

**Why:** If a file changed after it ran, the file and the database disagree about what exists. Stopping before anything changes means no new migration is built on an unchecked state.

**Rejected:**
- Skipping the edited file quietly: nobody learns the two disagree.
- Running it again: it could change tables that already hold data.
- One loop that checks and applies file by file: a later new file could be applied before an earlier problem is found.

**Consequence:** A change after a migration has run goes in a new numbered file, never an edit.

## D1-008: Record the ledger row after the statements succeed
**Date:** 2026-10-21

**Decision:** `apply_migration` runs all statements first, then inserts the ledger row.

**Why:** A crash in between leaves a file that ran but is not recorded. The next run applies it again, which is safe because every statement uses `IF NOT EXISTS`.

**Rejected:** Recording first: a crash could record a file that never ran, and the ledger would be wrong.

## D1-009: Read each file once
**Date:** 2026-10-21

**Decision:** The file is read once as bytes. The hash and the SQL text both come from those same bytes.

**Why:** Two reads leave a gap where an edit could make the ledger describe different content than what ran.

## D1-010: A ledger row with no file is an error
**Date:** 2026-10-21

**Decision:** If a file name is in the ledger but missing from `sql/ddl/`, `verify_applied` raises an error.

**Why:** A missing file means someone deleted a migration that already ran.

## D1-011: How a migration file is split into statements
**Date:** 2026-10-21

**Decision:** `split_statements` drops full-line comments, then splits on `;` and discards empty pieces. `spark.sql` runs one statement per call.

**Assumptions:** comments are on their own lines, and no string value contains a `;`.

**Rejected:** A full SQL parser. It would remove both assumptions but is too much for D1.

## D1-012: Pass values as named parameters
**Date:** 2026-10-21

**Decision:** Values go into SQL as `:name` placeholders with `args={...}`. The table name comes from the `LEDGER` constant in an f-string.

**Why:** A quote inside a value cannot break the statement, and outside input cannot inject SQL. Placeholders cannot stand in for table names, and the constant is our own code.

**Rejected:** f-strings for values.

## D1-013: Migration code is an importable module
**Date:** 2026-10-21

**Decision:** The logic lives in `etl/migrate.py` and runs nothing on import. It takes `spark` and the folder as arguments. The notebook `notebooks/d1_foundation` imports `main` and calls it.

**Why:** Tests will import these functions, and importing must never apply real migrations.

## D1-014: Fixed line endings for SQL files
**Date:** 2026-10-21

**Decision:** `.gitattributes` contains `*.sql text eol=lf`.

**Why:** On Windows, Git can add `\r` to line endings, which changes a file's hash without any real edit.

## D1-015: LinkedIn verification done, option A for the data
**Date:** 2026-10-19

 I get the SAS URL from my mentor after D1.

## D1-016: Tests run inside Databricks
**Date:** 2026-10-21

**Decision:** pytest runs in Databricks, not on my laptop.

**Why:** No local Java or PySpark setup is needed.

## D1-017: Ledger re-baselined after editing 001
**Date:** 2026-10-21

**Decision:** I removed the `;` from comments in `001_schemas.sql`, which changed its hash (`dfe54696…` to `2d44dac2…`). I truncated the ledger and re-inserted both rows. The history shows it as version 7 (`TRUNCATE`).

**Why:** The change was comments only, no object changed, and nothing depended on the ledger yet.

**Rejected:** A new file `002`: nothing needed to change in the database.

**Consequence:** On a real team this would not be allowed. The edit should have been reverted, or put in a new numbered file. `DESCRIBE HISTORY` keeps the record.

## D1-018: Run all checks, record every result, then fail the job
- **Date:** 2026-10-22 | **Status:** applied in checks/run_all.py, proven by a deliberate failure test
- **Context:** checks/run_all.py writes evidence to dld.meta.check_run. A check can fail.
- **Decision:** run ALL checks, record one row per check, then raise at the end if any failed.
- **Rejected:** stop at the first failure. Later checks would never run, the evidence would be incomplete, and I would fix one problem only to meet the next.
- **Why:** evidence that stops halfway proves less. Raising at the end still turns the job red.
- **Related choices:** run_id is a uuid string made once per run. checked_at is also taken once per run. Write mode is append, because overwrite would erase earlier runs.
- **Proof:** I added a fake schema "bogus" to EXPECTED_SCHEMAS. The cell raised "Checks failed: ['schemas_exist']", but all 4 rows were still written (schemas_exist false with detail "missing: ['bogus']", the other three true). The healthy run from earlier stayed in the table because the write mode is append.

## D1-019: check_run.detail stays nullable
- **Date:** 2026-10-22 | **Status:** applied in 006
- **Decision:** run_id, checked_at, check_name, target and passed are NOT NULL. detail is nullable.
- **Rejected:** NOT NULL on detail. A passing check has nothing to report, and I would have to invent filler text like "ok".
- **Why:** NULL honestly means "no problem to report".

## D1-020: Fix check_run by a new migration (fix forward)
- **Date:** 2026-10-22 | **Status:** applied (ledger has 4 rows, 006 last)
- **Context:** I created dld.meta.check_run by hand from an early draft (run_id bigint, checked_at string). 005 used CREATE TABLE IF NOT EXISTS, did nothing, and the ledger still recorded it as applied.
- **Decision:** add sql/ddl/006_fix_check_run.sql (DROP TABLE IF EXISTS, then CREATE TABLE without IF NOT EXISTS). 005 stays untouched so the history shows the mistake.
- **Rejected:** (B) hand-edit the ledger and re-run, which falsifies the history. (C) drop the table only, which leaves the ledger saying it exists. ALTER TABLE, because Delta cannot change these column types in place (bigint to string, string to timestamp), so the table has to be rebuilt.
- **Why the drop is safe:** the table was empty (version 0).
- **Root cause and rule:** never create objects in dld by hand. DDL goes through migration files.
- **Verified:** DESCRIBE TABLE shows run_id string and checked_at timestamp. The ledger lists 001, 004, 005, 006.

## D1-021: One run_id and one checked_at per run, taken before the checks
- **Date:** 2026-10-22 | **Status:** applied
- **Decision:** main() creates run_id (str(uuid.uuid4())) and now (datetime.now()) once, and stamps them on every row of that run.
- **Rejected:** letting each check make its own id and time. Four rows would share nothing, so "WHERE run_id = ..." could not return one run. current_timestamp() was also rejected, because it is a Spark column expression, not a fixed Python value I can reuse.
- **Note:** checked_at is stored in UTC (+00:00), about 5.5 hours behind IST.

## D1-022: Explicit DDL-string schema when writing check results
- **Date:** 2026-10-22 | **Status:** applied
- **Decision:** createDataFrame(rows, "run_id string, checked_at timestamp, ... detail string").
- **Rejected:** letting Spark infer types. On an all-pass run every detail is None, so Spark has nothing to infer the type from and the call fails.

## D1-023: The job runs a notebook that calls main(), not run_all.py directly
- **Date:** 2026-10-22 | **Status:** applied (job `run_checks`, task `run_checks`, serverless)
- **Decision:** notebooks/d1_run_checks adds the repo to sys.path, imports main from checks.run_all and calls it with spark and the sql/ddl path. The job's task type is Notebook, source Workspace.
- **Rejected:** a Python-file task. It would need its own Spark session and path handling, plus an `if __name__ == "__main__":` guard so that importing run_all in tests does not trigger a run. A notebook reuses the pattern already proven in d1_foundation and keeps its output in the run history.
- **Rule:** the notebook must not catch the error from main. The RuntimeError has to reach the job so the run shows Failed.

## D1-024: Serverless auto-optimization (automatic retries) is switched off for run_checks
- **Date:** 2026-10-22 | **Status:** applied
- **Context:** a deliberate failure ("bogus" schema) was retried automatically 24 seconds later, because "Enable serverless auto-optimization" allows up to 3 retries. It wrote a second set of 4 rows with the same failure.
- **Decision:** untick auto-optimization, with "No retries" and no retry on timeout.
- **Rejected:** leaving retries on. The checks are deterministic, so a missing schema is still missing on the second try. A retry only repeats the failure and adds duplicate evidence to check_run.
- **Proof:** run history showed "Launched: By retry scheduler" on the failed run. check_run held 28 rows, with the failed run and its retry both recorded (rows 6e819c59 and 5a45f300).
- **Not applied:** the suggested table-update trigger on dld.meta.schema_migration. A trigger is a later design decision, so D1 stays with manual runs.

















































