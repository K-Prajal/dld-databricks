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

## D2-001: D2 is built inside `dld`
- **Date:** 2026-11-05 | **Status:** agreed, replaces my 1 Nov "separate catalog" rule
- **Context:** the gate re-checked dld: zero tables in raw/stg/core/mart, both volumes (landing, checkpoints) empty, only the two meta tables, leftover-objects list empty.
- **Decision:** build D2 inside `dld`.
- **Rejected:** a separate catalog — it would need its own migrations, checks and grants, and `dld` was created for exactly this project.
- **Why:** the state was verified with information_schema queries, not assumed.

## D2-002: The SAS URL lives in secret scope `dld`, key `sas_url`
- **Date:** 2026-11-05 | **Status:** scope created and proven; real secret not stored yet (link broken)
- **Decision:** a workspace secret scope `dld` holds the SAS as key `sas_url`; ETL cells read it with `dbutils.secrets.get`. Scope created with the SDK (`WorkspaceClient`), not the UI.
- **Proof:** dummy round trip (put_secret → get → equal True), `[REDACTED]` in output when printed directly, and a deleted key fails fast with "Secret does not exist with scope: dld and key: sas_url".
- **Rejected:** SAS in code, notebooks, Git or chat (never); a job parameter, because its value is visible in run details.
- **Note:** Free Edition docs do not list secret scopes as unsupported — verified by run, not by docs alone.

## D2-003: Check B parked — the SAS link is broken in transit
- **Date:** 2026-11-05 | **Status:** parked, deadline before Step 5
- **Context:** fresh SAS from sir. Clicking it gives AuthenticationFailed "Signature did not match". The string-to-sign shows: account `zohopms`, container `$root`, valid 2026-11-05 13:30 IST to 2026-11-30 21:45 IST — so not expired, not early.
- **Decision:** park the check. Fix = select the whole link across line breaks, join to one line, test in the browser; if it still fails, ask sir for a fresh link sent as plain text. The link must work before Step 5 (the copy).
- **Design note:** `$root` is the special container whose blob URLs have no container segment — path building in Step 5 must account for it.

## D2-004: Check C is "the real copy is the test"
- **Date:** 2026-11-05
- **Decision:** no separate space test before the copy; Step 5 itself is the test.
- **Why:** no documented volume size limit for Free Edition exists, there is no quota API, and a small write proves nothing about 1.9 GB.

## D2-005: COPY INTO with Excel works — names-vs-types choice is open
- **Date:** 2026-11-05 | **Status:** proven in `learn.raw` (d2_excel_test, d2_excel_test2); Step 3 must pick a mode
- **Measured facts:** headerRows unset → ALL columns STRING, names `_c0`…, header row loads as data. `headerRows=1` → real names from row 1, but type inference: `id` → bigint, `sale_date` → timestamp_ntz, `name` → string; typed dates need `ALTER TABLE … SET TBLPROPERTIES ('delta.feature.timestampNtz' = 'supported')` first. File names with spaces work. Excel needs Runtime 17.1+ (docs).
- **Rejected:** `'header'` as an option name — silently ignored (the real option is `headerRows`). Unknown options fail silently: dangerous.
- **Open question for Step 3:** the PDF wants raw tables with real names AND all-text columns; the engine offers one or the other.

## D2-006: Prediction as a first-line comment; TYPE cells stay the default
- **Date:** 2026-11-05
- **Decision:** every cell that runs in this project starts with a comment line holding the written prediction — the run's timestamp proves the prediction came first. TYPE cells (I type to learn) remain the default; a cell delivered directly into the notebook by the assistant happens only when chat formatting breaks, is labelled, and is the exception.
- **Rejected:** predicting after running, or not at all (three predictionless runs today).
- **Division of learning:** prediction, run and comparison are always mine; typing is glue, not the learning.

## D2-007: Raw tables keep the reader's inferred types
- **Date:** 2026-11-05 | **Status:** decided after mentor guidance; reverses my first Step 3 choice
- **Context:** the PDF wants raw columns all text. Measured today: the Excel reader with `headerRows=1` ALWAYS infers types, and `'inferSchema'='false'` is silently ignored (second fake option name today, after `header`). All-string with real names in one COPY INTO is impossible.
- **Decision:** raw tables are typed as the reader infers them: single `COPY INTO` with `FORMAT_OPTIONS ('headerRows'='1')`. `stg` casts are the safety net for wrong or drifting types.
- **Rejected:** forcing all text (two-hop cast, or headerRows=0 + rename + cleanup) — my mentor says it is not needed, and it fights the engine, which always infers.
- **Accepted risk:** inference follows the file's contents. A future file with a malformed value can change a column type or fail the load. Drift checks and stg casts catch this after the fact.
- **Proof:** learn.raw.d2_excel_test2 and d2_excel_test3: 3 rows, id bigint, name string, sale_date timestamp_ntz.

## D2-008: CSVs load with Auto Loader, not COPY INTO
- **Date:** 2026-11-05 | **Status:** decided
- **Decision:** every CSV source (the 3 small v1 CSVs and the 722 MB dld_transactions-open.csv) loads with Auto Loader: one readStream per source table, its own schemaLocation and checkpointLocation under dld.raw.checkpoints, `trigger(availableNow=True)`, `cloudFiles.inferColumnTypes='true'`.
- **Why:** COPY INTO re-scans the whole source on every run — wrong for 722 MB and for the big data I will meet at work. Auto Loader's checkpoint remembers processed files; a re-run loads nothing new.
- **Note:** Auto Loader's CSV default is ALL-STRING — the mirror opposite of the Excel reader. `inferColumnTypes='true'` is required to match the typed-raw decision D2-007.
- **Boundary:** Auto Loader's idempotency replaces file-tracking for the load itself; the PDF's hash checks are integrity checks on top, not replaced.

## D2-009: Landing volume mirrors the Blob layout (REVISED 15 Nov — supersedes the per-source folders chosen 5 Nov)
- **Date:** 2026-11-05, revised 2026-11-15 | **Status:** decided — final
- **Context:** first choice (5 Nov) was per-source subfolders (`buildings/`, `developers/`, …) because Auto Loader maps one directory to one table and `extract-1/` mixes sources. The PDF re-read then showed the brief REQUIRES the Blob subfolders preserved in landing, 15 files, names unchanged. I chose the brief's layout so I can compare with my seniors and ask for help.
- **Decision:** dld.raw.landing mirrors the Blob structure: `landing/extract-1/`, `landing/extract-2/`, `landing/landing/`, 15 data files with exact names. README.txt and the 4 folder entries are not copied.
- **Consequence for D2-008:** with sources mixed inside each folder, each Auto Loader stream needs a `pathGlobFilter` per file — one stream still means one table.
- **Also found:** `extract-2/` holds the main tables, with transactions split into 2x 568 MB files (the split-file case, D2's "refuse part 1 without part 2"), and the container's `landing/` folder holds the D6 daily feed (transactions-2026-08-24.csv).

## D2-010: Copy skips the listing — Read-only SAS, 15 known paths
- **Date:** 2026-11-15 | **Status:** decided, executed, verified
- **Context:** the fresh SAS from my mentor is container-scoped and Read-only (`sp=r`, `sr=c`, valid to 30 Nov). Browser test: the list request fails with `AuthorizationPermissionMismatch` — the signature is valid, the List permission is missing. Downloads by exact name work.
- **Decision:** the copy has NO listing step. The 15 exact file paths come from the Blob tree (trusted: 3+ seniors completed D5 with these files), guarded by `assert len(FILES) == 15` (fail fast before any download). Each file is downloaded by exact name, streamed chunk by chunk.
- **Why:** avoids a third round-trip to my mentor; the brief's Option A never requires a listing — the "20 entries" note is a trip-up warning for when you do list.
- **Accepted risk:** a typo'd filename would fail with `BlobNotFound` naming the path. Did not happen: all 15 copied and byte-verified (722,684,422 bytes for the transactions file).
- **Verified:** first run copied=15 skipped=0 (1.88 GB); immediate re-run copied=0 skipped=15 — idempotent, per the brief's re-run rule.

















































