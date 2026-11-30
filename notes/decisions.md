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

## D1-015: Withdrawn
**Date:** 2026-10-19

This entry was a status note, not a decision. The data source is recorded in D2-009 and D2-010.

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

## D2-006: Withdrawn
**Date:** 2026-11-05

This entry described a working habit, not an engineering decision, and has been withdrawn.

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

## D2-011: The production extract is a notebook, run as a deliberate no-op
- **Date:** 2026-11-15 | **Status:** decided, created, evidence run executed
- **Context:** Step 4 proved the copy logic in the scratch notebook and the 15 files are already in landing, byte-verified. The brief's deliverable is the copy in production form with evidence.
- **Decision:** `notebooks/d2_extract` holds the production copy in 3 cells: profiling (fails fast if `dld.raw.landing` is missing), pinned `%pip install azure-storage-blob==12.22.0` (rule A11), and the D2-010 copy cell ending in an ENFORCED done-when: `assert` exactly 15 data files in landing. Landing already holds the files, so the correct production run is a no-op by design: copied=0 skipped=15.
- **Rejected:** widgets (nothing to parameterize — the 15 paths and the landing location are fixed by the brief; the widgets rule starts at the load step). A separate etl/copy module (the brief names etl/registry.py, load_csv.py, load_xlsx.py — no copy module).
- **Verified (evidence run):** copied=0 skipped=15, total files in landing=15, assert never fired. Spark 4.2.0, serverless.
- **Fixed en route:** the profiling cell read `spark.conf.get("spark.databricks.clusterUsageTags.sparkVersion", "unknown")` — on serverless the config is absent and conf.get(key, default) STILL raises CONFIG_NOT_AVAILABLE; the default argument does not protect. Guarded with try/except; the user now comes from `SELECT current_user()`. Second case this project of an API assumption that had to be tested, not assumed (after the context-manager one).
- **Also measured:** a fresh session has azure-storage-blob 12.29.0 preinstalled; the pinned install downgrades to 12.22.0 and pip prints a dependency-conflict warning (azure-storage-file-datalake wants >=12.29.0). Install succeeded and the import worked with NO restart — the pip "you may need to restart" note is generic, not a requirement.

## D2-012: Raw tables are all-STRING (supersedes D2-007 and the type part of D2-008)
- **Date:** 2026-11-18 | **Status:** applied in 009_raw_csv_tables.sql and 010_raw_excel_tables.sql
- **Context:** D2-007 says raw keeps inferred types and D2-008 sets inferColumnTypes true. I later chose all-STRING. I leave both untouched so the history stays honest.
- **Decision:** every data column in the 14 raw tables is STRING. Lineage columns come last: _file_id STRING NOT NULL, _row_num BIGINT (nullable), _ingested_at TIMESTAMP NOT NULL. Raw tables are created only by migration.
- **Why:** with text, no value can fail a cast or silently become NULL on load. Examples: the literal text 'null', number-like text, long decimals such as 1.1890000000000001. Raw stays a faithful copy of the file.
- **Cost:** every typing and cleaning problem moves to stg.
- **Still valid from D2-008:** Auto Loader for CSVs. Only the type inference is replaced.
- **Rejected:** inferred types in raw. One malformed value could fail the load or change a column type.
- **Verified:** NOT NULL on _file_id and _ingested_at checked in information_schema.columns. _row_num is nullable.

## D2-013: The registry decides load, skip or refuse (four rules)
- **Date:** 2026-11-18 | **Status:** applied in etl/registry.py, function decide. Table created by 007_file_registry.sql
- **Decision:** the key is the relative path (relative_path cuts the root off). The identity is the SHA-256 of the content (file_sha256, 8 MB chunks). For each file:
  1. path known, same hash: skip
  2. path known, different hash: refuse (same name, changed content)
  3. path new, hash already registered under another path: refuse (same content, other name)
  4. path new, hash new: load
- **Why:** content is the identity. A rename or copy cannot load the same data twice, and a changed file is never loaded silently.
- **Related:** register_file runs only after a successful load and refuses a path already registered. The load log only records the outcome and never decides. _file_id on every row is the registry SHA-256.
- **Rejected:** skipping by path only (a changed file would be skipped unseen). Using the load log as the gate (it is a record, not a rule). Auto Loader's checkpoint stays as a backup only.

## D2-014: Loader per file type
- **Date:** 2026-11-18 | **Status:** applied in etl/load_csv.py and etl/load_xlsx.py
- **Decision:**
  - CSV: Auto Loader, one stream per table, trigger availableNow. The load path is the FOLDER, and pathGlobFilter limits it to the planned files. An exact file path as the load path failed. This includes the three v1 CSVs (my choice, the PDF did not say).
  - CSV_TARGETS maps file to table. A CSV not in the map is refused.
  - _row_num for CSV is monotonically_increasing_id() inside foreachBatch. _file_id is a lookup of _metadata.file_path in a path-to-hash map.
  - _rescued_data is dropped in the CSV write. Accepted risk.
  - Excel: COPY INTO with FILEFORMAT = EXCEL (XLSX_TARGETS). The header names in the file's first row must match the table columns as a set. The header row comes in as data and is deleted by its values afterwards. _row_num starts at 1. Checked on all 7 COPY INTO files.
  - The Strict OOXML file (extract-1 sale index) is read with zipfile and xml.etree (STRICT_TARGETS). Its header must equal the table columns in the same order. read_strict_sheet is pure Python and load_strict_file is the Spark part.
  - An .xlsx not in the maps is refused and logged. The run fails at the end.
  - run_xlsx_load merges the maps once. load_one picks the loader by path.
  - Failure unit: CSV is a table (both transactions_v2 parts fail together). Excel is a file.
- **Why:** Auto Loader remembers files in a checkpoint and COPY INTO re-scans, so the 722 MB file settles the CSV choice. COPY INTO FILEFORMAT = EXCEL works on serverless (verified 5 Nov). openpyxl is not available.
- **Rejected:** merging the two transactions parts into one file. Reading Excel with Python, because openpyxl is not available.
- **Big-file test:** transactions_v1, 1,181,158 rows, 1 micro-batch, 22 seconds.

## D2-015: Split-file rule (transactions_v2)
- **Date:** 2026-11-18 | **Status:** applied in registry.py, check_groups
- **Decision:** the two parts stay two files and load into one table. check_groups uses file names only. PART_PATTERN reads a 4-digit part number, and EXPECTED_PARTS says how many parts a stem needs (extract-2/transactions_2026-08-21_18-30-31 needs 2, any other stem needs 1). A group with a wrong file count or a gap in part numbers is refused as a whole, so part 1 without part 2 never loads.
- **Order in plan_files:** target map first, then check_groups, then the hash and decide. It is a different gate from the registry. The Excel plan has no group gate.
- **Why:** half a transactions table is worse than none.
- **Known limit:** the rule trusts file names. It cannot see inside the files.

## D2-016: Order of steps and what a crash leaves behind
- **Date:** 2026-11-18 | **Status:** applied in the loaders
- **Decision:** per file (CSV: per table): guard, write, count, register, log.
  1. Guard: count rows in the target table with this file's hash as _file_id. If any exist, raise RuntimeError and refuse. The same guard is in load_csv_file, load_xlsx_file and load_strict_file.
  2. Write.
  3. Count rows once, fresh, by _file_id. 0 rows is refused and not registered.
  4. Register.
  5. Log the loaded row.
- **Why:** the registry is the gate, so it is written only after a confirmed count above 0. The log is written last because it only records.
- **Crash table:**

| Crash point | What is left | Caught by |
|---|---|---|
| During the write | partial rows, file not registered | guard refuses next run, orphan check flags rows |
| Between write and register | full rows, file not registered | guard refuses next run, orphan check flags rows |
| Between register and log | registered file with no loaded row | check: registered file has a loaded row (next load run skips the file) |

- **Two orphan layers:** the loader guard looks at rows with this file's hash before the write. check_orphans in run_all.py looks at any row whose _file_id is not a registered hash.
- **Zero rows:** 0 rows after a planned load is refused, then the run fails. A loaded row is never written with 0.
- **Note:** ACID covers one commit, not the whole pipeline. That is why the checks exist.

## D2-017: Load log and the three ledger checks
- **Date:** 2026-11-18 | **Status:** applied in etl/load_log.py and checks/run_all.py. Table created by 008_load_log.sql
- **Decision:** load_log has run_id, file_name (the same relative path as the registry), target_table, status (loaded, skipped or refused), rows_loaded, logged_at, detail. Skipped and refused files are logged during planning. log_outcome rejects a bad status, and rejects rows_loaded other than 0 for any status except loaded.
- **Checks:**
  - orphan rows: a raw table has rows whose _file_id is not a file_hash in the registry. One dict per table. Uses LEFT ANTI JOIN and count, no collect.
  - registered file with no loaded row. One dict.
  - a loaded row with rows_loaded NULL or 0 or less. One dict.
- **Rule:** the orphan check fails and refuses. It never deletes automatically.
- **Facts:** file_registry holds 15 files. load_log holds 45 rows, every file has a loaded row and the rest are skipped. A re-run gives 15 skipped and 0 rows.
- **Rule 11:** rows in meta tables are never deleted and never receive test rows.

## D2-018: The d2_load job and its notebook
- **Date:** 2026-11-18 | **Status:** applied
- **Decision:** one notebook task, Source Workspace, path dld-databricks/notebooks/d2_load, serverless, retries off, "Enable serverless auto-optimization" unticked, no trigger, Performance optimized on. Two JOB-level parameters: landing_root=/Volumes/dld/raw/landing and checkpoint_root=/Volumes/dld/raw/checkpoints. Table names are constants, never parameters.
- **Notebook:** three code cells. The first collects every problem and raises once before any write. run_id is made inside the notebook (uuid4). The last cell raises if any file failed.
- **Verified:** the etl import works in a job without sys.path, and job parameters reach the notebook.
- **Why retries are off:** same reason as D1-024. A deterministic failure only repeats and adds duplicate evidence.
- **Record:** a job is not in Git, so this entry is its record. The run_checks job (D1-023, D1-024) is unchanged.

## D2-019: Drift check and error handling in checks
- **Date:** 2026-11-18 | **Status:** applied in checks/run_all.py
- **Decision:** expected names and columns are constants typed by me and never read from the tables. The migration file is the second witness (option A). Constants: LINEAGE_TYPES (one dict), NOT_NULL_COLUMNS (one list), RAW_DATA_COLUMNS (14 entries, 395 data columns, copied exactly from 009 and 010 including the source typos parent_parmits_id and paricipant_name_en).
- **Rules:**
  1. missing = expected minus actual
  2. extra = actual minus expected
  3. type: for a name in both, a finding if the expected type differs from the actual (STRING, LONG, TIMESTAMP)
  4. _file_id and _ingested_at must have is_nullable NO
- **Details:** a missing table is ONE finding and the check goes on. check_raw_drift returns a list of 14 four-key dicts and main uses extend. Actual columns come from dld.information_schema.columns filtered by table_schema AND table_name, one table at a time. Without the table_name filter, rule 2 fires on a correct warehouse. information_schema keeps the migration's column case (transactions_daily stays UPPERCASE) and spells bigint as LONG.
- **Not drift:** half-loaded rows. The orphan check handles them.
- **Error handling:** every check catches its own errors into data (could_not_run). A RuntimeError from the ledger check is a finding and any other error is "could not run". Both give passed False and the run continues. main runs everything, writes all rows, then raises. One run writes 34 rows (4 + 14 + 14 + 1 + 1).
- **check_drift (D1)** stays hardcoded to dld.meta.check_run on purpose.

## D2-020: How every new check was broken once
- **Date:** 2026-11-18 | **Status:** done
- **Drift:** the EXPECTED side was changed in memory, never a real table.
- **Ledger-side checks:** session-only temp views (fake registry without Buildings.csv, fake log without Projects.csv loaded, fake log with Developers.csv rows set to 0) were passed through function defaults. Counts were printed first (registry 15 to 14, log 45 to 44, zero-row 1) to prove the input changed.
- **Results:** the orphan check failed only buildings_v1 (190,573 rows), check 2 named Projects.csv and check 3 named Developers.csv. Nothing was created in dld.
- **Healthy proof:** the run_checks job added 34 rows and 34 passed.

## D2-021: Safe-edit order
- **Job-read files:** never paste new code straight into checks/run_all.py. Create checks/run_all_new.py, paste the full file, test from d2_scratch with importlib.reload, copy into the real file, delete the _new file, commit only the real file, run the job once.

## D2-022: Learn catalog cleanup
- **Date:** 2026-11-18 | **Status:** done
- **Decision:** dropped 39 tables in learn.raw and 13 items in /Volumes/learn/raw/scratch_vol/. Names came from a listing with a guard assert, not from retyping. Kept demo/ and t5/ (contents unknown).

## D2-023: Known gaps (accepted for D2)
- Two new files with the same hash in one run both get "load".
- register_file re-reads the registry, so two simultaneous runs could race (not verified).
- Each CSV file is hashed twice.
- If register_file or log_outcome raises after a good load, the run stops uncaught (both are outside the try). The guard and checks catch the leftover next run.
- Orphan repair is more than deleting rows. Resetting the table's checkpoint and COPY INTO's loaded-file list are not verified.
- Excel DELETE of the header row is not atomic with COPY INTO. It would also delete a data row identical to the header.
- The CSV write drops _rescued_data silently.
- Log and table counts come from the same load, so they cannot catch a doubled or missing row.
- A wrong sql_dir in check_ledger gives a misleading "file is missing" message.
- Cut from the slim list: NULL _row_num count per table, and log-versus-table count comparison.
- The orphan check cannot tell a half-loaded file from a file registered and then removed from the registry.
- The group check trusts file names only.

## D2-024: Not verified
- How all-STRING columns work with COPY INTO for Excel. Likely because 010 pre-creates the STRING tables, but I have not proven it.
- Quoted line breaks in the big CSVs (low priority, the transactions_v2 count matched).
- Arabic text and number-like text in the 6 new Excel tables.
- Whether a glob that matches nothing raises.
- Whether DELETE or a repair clears COPY INTO's loaded-file list.
- How a job treats a widget the notebook also creates.
- Whether .pytest_cache is git-ignored.
- Why Performance optimized showed Off before the task existed and On after.
- Whether list_migrations on a missing folder returns an empty list.

## D2-025: Row counts measured (not trusted from the PDF)
- Total 3,581,451 rows across 14 tables. buildings_v1 190,573, buildings_v2 255,976, developers_v1 1,474, developers_v2 2,346, lkp_areas_v2 301, lkp_transaction_groups_v2 3, permits_v2 174,007, projects_v1 2,041, projects_v2 3,039, sale_index_v1 151, sale_index_v2 159, transactions_daily 31, transactions_v1 1,181,158, transactions_v2 1,770,192.
- Later cleaning for stg: literal 'null' text in both sale index tables, rename daily columns to common names, lowercase, long decimal text.

## D2-026: Status updates to earlier entries (history left unedited)
- **Date:** 2026-11-19
- D2-002: the real SAS was stored in scope dld, key sas_url, in Step 4.
- D2-003: no longer parked. A fresh Read-only link from my mentor worked (see D2-010).
- D2-005: the names-vs-types question is closed by D2-012 (all-STRING).
- D2-007: superseded by D2-012.
- D2-008: Auto Loader for CSVs still stands. inferColumnTypes true is superseded by D2-012.
- The SAS expires on 30 Nov. The copy no longer needs it.

## D2-027: No profiling cell in three production notebooks
- **Date:** 2026-11-26 | **Status:** accepted deviation
- **Context:** the brief asks for a profiling cell first in every notebook. d2_extract has one. notebooks/d1_run_checks, notebooks/d1_foundation and notebooks/d2_load do not (the d1 notebooks were reported without one, not verified beyond their first cells).
- **Decision:** no profiling cell is added to these three.
- **Why:** d1_run_checks only calls main, which already checks the ledger and tables and writes every result to dld.meta.check_run, so a profiling cell would repeat recorded evidence. d1_foundation applies migrations and its saved outputs are its run record. d2_load already starts with a cell that checks the two job parameters and the 14 raw tables and raises before any write (D2-018).
- **Rejected:** adding a cell to notebooks that a job reads, with no new evidence gained.

## D3-001: Dimensions are built from the v2 tables
- **Date:** 2026-11-24 | **Status:** applied in etl/build_dims.py
- **Decision:** dim_area, dim_developer, dim_project and dim_building come from the v2 raw tables. v1 is not used for buildings or projects.
- **Why:** only 13 property_id values are shared between buildings_v1 and buildings_v2 (190,573 in v1, 255,976 in v2). The cause is not verified (id format or really separate id spaces).
- **Rows (including -1 and -2):** dim_area 303, dim_developer 2,374, dim_project 3,041, dim_building 255,978. Duplicate keys and bad keys: 0 in every source.
- **Exception:** D3-003 adds the 26 developer ids that exist only in developers_v1 to dim_developer.

## D3-002: Missing keys use two sentinel rows
- **Date:** 2026-11-24 | **Status:** applied (migration 011)
- **Decision:** a blank child key maps to -2 (Not Applicable). A key that is present but missing from its dimension maps to -1 (Unassigned). Both rows exist in every dimension.
- **Why:** it keeps "no project" apart from "unknown project".
- **Measured:** buildings with project -2: 107,398. With -1: 16,334 (cause unknown). Projects with developer -1: 1, with -2: 2. Area -1 and -2: 0 for projects and buildings.

## D3-003: dim_developer adds the v1-only developers
- **Date:** 2026-11-24 | **Status:** applied
- **Decision:** the 26 developer ids that exist only in developers_v1 are added. On overlap the v2 row wins.
- **Measured:** v1 1,474, v2 2,346, both 1,448, v1-only 26, v2-only 898. Total 2,346 + 26 + 2 sentinels = 2,374.

## D3-004: Two date formats for license_expiry_date
- **Date:** 2026-11-24 | **Status:** applied
- **Decision:** v2 dates are ISO and v1 dates are dd-MM-yyyy. The build uses coalesce(try_cast to date, try_to_date with dd-MM-yyyy) and reports non-blank source against parsed.
- **Measured:** 2,223 non-blank in source, 2,223 parsed.

## D3-005: Area crosswalk and review table
- **Date:** 2026-11-24 | **Status:** applied (migration 012, etl/resolve_area.py)
- **Decision:** core.area_crosswalk has one row per distinct raw area name (raw_name, area_id, rung, _built_at). An unresolved name gets area_id -1 and rung 0. meta.crosswalk_review (raw_name, suggested_area_id, distance, reason, _built_at) holds rows where rungs disagree or a fuzzy suggestion exists.
- **Why:** the daily file has no area_id, so names must be resolved by a ladder of rules.

## D3-006: Area ladder result on the daily file
- **Date:** 2026-11-24 | **Status:** measured
- **Result:** 20 distinct names. Rung 1 exact 4, rung 2 normalised 2, rung 3 master project in one area 8, rung 4 own project in one area 6, unassigned 0, review rows 0. The crosswalk was rebuilt after the last patch and gave the same tally.
- **Break test:** a fake temp view caught 3 of 3 rung disagreements and skipped the agreeing row.
- **Limit:** rung 5 (levenshtein, distance 5 or less) was never exercised on real data.

## D3-007: Name bridges
- **Date:** 2026-11-24 | **Status:** applied (migration 013, etl/build_bridges.py)
- **Decision:** name_area_bridge, name_project_bridge and developer_name_bridge are keyed by a normalised name (lower, trim, & to and, collapsed spaces) with n_keys. n_keys above 1 means the name is ambiguous. The project bridge keeps area_id. Project names come only from buildings_v2.

## D3-008: Bridge sizes
- **Date:** 2026-11-24 | **Status:** measured twice (build output and my own query)
- **Rows / names / ambiguous names:** area 602 / 599 / 3. Project 2,945 / 2,939 / 6. Developer 2,372 / 2,347 / 25.
- **Gap:** 94 real projects have a blank project_name_en and get no bridge row.

## D3-009: Real-row filters use NOT IN (-1, -2)
- **Date:** 2026-11-24 | **Status:** applied
- **Decision:** a filter for real rows uses NOT IN (-1, -2), never "> 0".
- **Why:** one real project has a negative source id (-14590397, FIRST CENTRAL). "> 0" dropped it. The other three dimensions have 0 negative real ids.

## D3-010: A fix is not finished until the table is rebuilt
- **Date:** 2026-11-24 | **Status:** done
- **Context:** after the D3-009 patch the project bridge still had 2,944 keys and First Central was missing. The code was correct. The table had been built before the patch.
- **Decision:** after patching a build function, rebuild the table and re-measure before recording any number.
- **Result:** rebuild gave 2,945 keys and First Central present.

## D3-011: 21 new checks in checks/run_all.py
- **Date:** 2026-11-24 | **Status:** applied, run_checks job run once
- **Checks:** sentinel rows (4), duplicate keys (4), dangling keys (4), crosswalk no NULL area_id (1), crosswalk names equal distinct daily names (1), crosswalk rungs valid and rung 0 matches area_id -1 (1), bridge no NULL keys (3), bridge n_keys equals real key count per name (3).
- **Dangling keys:** a child key missing from its parent, other than -1 and -2, fails the check. The detail counts -1 and -2 only for real child rows. The sentinel rows point at themselves and would add 1 to each count.
- **Break tests:** each new check was broken once with a session-only TEMP VIEW passed through a function default. All failed as expected.
- **Proof:** one run wrote 55 rows (34 old + 21 new), 0 failed. The job run finished Succeeded.

## D3-012: Open items and known gaps
- **Date:** 2026-11-24
- The 16,334 buildings with project -1 carry 512 distinct raw project ids. 6 exist in projects_v1, 0 in projects_v2, 506 in no projects table. Cause unknown.
- Developer id 830 exists in neither developers_v1 nor developers_v2 (1 project row in each projects table).
- Literal text 'null' exists in projects_v1.developer_id (2 rows) and buildings_v1.is_free_hold (2,744 rows). buildings_v2.is_free_hold has real NULL (4,591 rows). Values otherwise 1 and 0.
- Arabic names: no two raw values collapse after removing diacritics and tatweel in developer_name_ar and lkp_areas_v2.name_ar. Other Arabic columns not tested.


## D4-001: v2 wins on shared transaction ids
- **Date:** 2026-11-25 | **Status:** applied (drop_superseded in etl/conform.py)
- **Decision:** a v1 row whose transaction_id is in v2 is dropped and the v2 row stays.
- **Why:** v2 is the later extract, and one id must give one row.
- **Measured:** 1,175,437 v1 rows superseded, 5,721 v1-only rows kept.
- **Not verified:** 346 actual_worth differences between v1 and v2 may mean v2 is wrong in some cases.

## D4-002: Arabic transaction columns stay in raw
- **Date:** 2026-11-25 | **Status:** applied
- **Decision:** TEXT_COLUMNS holds the English columns only. The Arabic columns are not carried into stg.

## D4-003: Amount precision in stg, rounding for display later
- **Date:** 2026-11-25 | **Status:** applied for stg, mart not built yet
- **Decision:** money and area are cast to DECIMAL(18,2) in stg. There is no other rounding step in stg. Display rounding (3 decimals) belongs in the mart.
- **Not verified:** the mart rounding, because the mart does not exist yet.

## D4-004: Clean first, cast second, per-source date formats
- **Date:** 2026-11-25 | **Status:** applied (clean_text, cast_columns)
- **Decision:** clean_text trims, and turns blank text and the literal text null (any case) into NULL. Then try_cast runs on the cleaned value. A row is quarantined for a missing key or for present text that fails the cast (the daily sub-type rule is D4-013). A NULL value in a typed column is not quarantined.
- **Types:** instance_date DATE, five money and area columns DECIMAL(18,2), all id and party columns BIGINT.
- **Date formats:** v2 yyyy-MM-dd, v1 dd-MM-yyyy, daily yyyy-MM-dd HH:mm:ss.
- **Why:** a missing value is not a bad value. Quarantine is for text that should have been a number or a date.

## D4-005: Columns kept in stg.transaction
- **Date:** 2026-11-25 | **Status:** applied (migration 014)
- **Decision:** 36 columns, in the order of the constant STG_COLUMNS in conform.py. They hold the key, source and _file_id, the typed columns, the English text columns, rooms_en, has_parking, the three no_of_parties columns, project_number, _ingested_at and _conformed_at.
- **Why:** one list drives both the build and the column check, so code and table cannot drift apart.

## D4-006: Migration 014 was run by hand once
- **Date:** 2026-11-25 | **Status:** fixed forward
- **Context:** the stg tables existed before the ledger row for 014.
- **Decision:** run main, which applies 014 with IF NOT EXISTS and records the row. Migrations run only through main.

## D4-007: CAST_ORDER decides which bad column is reported
- **Date:** 2026-11-25 | **Status:** applied (split_good_bad)
- **Decision:** the first bad column in the CAST_ORDER list is the one written to column_name and bad_value. The other bad values stay in original_row_json.

## D4-008: Reason codes are constants
- **Date:** 2026-11-25 | **Status:** applied
- **Decision:** REASON_KEY = key_missing, REASON_CAST = cast_failed and REASON_MISMATCH = column_mismatch are constants in conform.py. The check ALLOWED_REASON_CODES in run_all.py lists the same three values.

## D4-009: One quarantine row per bad source row
- **Date:** 2026-11-25 | **Status:** applied
- **Decision:** a bad source row gives exactly one quarantine row. A missing key wins over a cast failure. The daily mismatch rule only looks at rows that are not already bad.
- **Why:** rows in = rows out + quarantined + superseded stays plain addition.

## D4-010: rooms_en NULL becomes (not stated)
- **Date:** 2026-11-25 | **Status:** applied (bulk and daily)
- **Decision:** rooms_en is cleaned, and a blank or literal null becomes the text (not stated). The row is kept.
- **Why:** rooms_en is a category (studio, shop, office, number of rooms) and not a bedroom count. Dropping blank rows would change every total.
- **Not counted:** the share of blanks in stg.

## D4-011: Superseded v1 rows are removed after the split
- **Date:** 2026-11-25 | **Status:** applied (drop_superseded)
- **Decision:** a left anti-join removes v1_good rows whose id is in the key set of raw v2. The key set is cleaned with the same clean_text and does not depend on v2_good.
- **Why:** a v1 row is dropped even if its v2 twin were quarantined. This happens 0 times today.
- **Known gap:** a quarantined v1 row whose id is in v2 stays in quarantine and is not counted as superseded. 0 rows today.

## D4-012: term_map holds wording differences only
- **Date:** 2026-11-25 | **Status:** applied
- **Decision:** the TERM_MAP constant has 2 rows: (trans_group, Mortgage, Mortgages) and (procedure, Sale, Sell). It is applied only to daily rows and written to stg.term_map from the same constant.
- **Not verified:** Sale to Sell is a plausible mapping, not proven.

## D4-013: column_mismatch quarantine for the daily sub-type
- **Date:** 2026-11-25 | **Status:** applied (conform_daily)
- **Decision:** a daily row is quarantined with reason column_mismatch when its cleaned sub-type equals its cleaned USAGE_EN, case-insensitive. The rule is equality, not a word list.
- **Rejected:** setting the sub-type to NULL. It would hide the fault and make it uncountable.
- **Measured:** 2 daily rows quarantined. The same equality test on bulk data found 0 rows (separate measurement, the rule does not run on bulk).

## D4-014: Daily rows keep their own id shape and look up area by name
- **Date:** 2026-11-25 | **Status:** applied
- **Decision:** daily rows stay in stg.transaction with source daily and the id as given (3 parts, bulk ids have 4). The area is found by joining upper(trim(name)) to area_crosswalk. An unmatched name gets area_id -1.
- **Not verified:** the meaning of the daily id and of TRANS_VALUE as actual_worth. Risk: one transaction under two id shapes, findable by date.

## D4-015: Daily columns with no source stay NULL
- **Date:** 2026-11-25 | **Status:** applied (DAILY_NO_SOURCE)
- **Decision:** the three no_of_parties columns and the other listed columns are NULL for daily rows. TOTAL_BUYER and TOTAL_SELLER are not mapped because each has one distinct value.

## D4-016: build_stg_all runs bulk first, then daily
- **Date:** 2026-11-25 | **Status:** applied
- **Decision:** build_stg_transaction runs INSERT OVERWRITE on stg.transaction and stg.transaction_quarantine. build_stg_daily then deletes source daily from both tables, inserts its good and bad rows, and overwrites term_map.
- **Why:** the bulk build erases daily rows, so the order matters.

## D4-017: Six staging check functions added (8 rows per run)
- **Date:** 2026-11-25 | **Status:** applied, run_checks job run once
- **Checks:** stg_columns (3 tables, names and order), stg_key_unique, stg_rows_balance, quarantine_reason_codes, stg_no_null_dates, stg_no_null_area.
- **Break tests:** a TEMP VIEW passed through a function default. All six check types failed under their break tests. The duplicate-row test made stg_key_unique (1 duplicate) and stg_rows_balance (2,951,382 against 2,951,381) fail.
- **Proof:** one run wrote 63 rows (55 + 8), 0 failed. On real data 2,951,381 = 1,775,942 + 2 + 1,175,437.

## D4-018: Open items
- **Date:** 2026-11-25
- stg.transaction min instance_date is 1416-07-02 (count not verified).
- property_usage_en holds an Arabic value in 6,295 rows.
- build_stg_daily was not run twice to test idempotency.
- A crashed first download leaves a partial file that the copy skips forever. Fix: download to a temporary name, then rename.


## D5-001: One fact row per transaction_id
- **Date:** 2026-11-26 | **Status:** applied (build_source in etl/merge_fact.py)
- **Decision:** core.fact_transaction has one row per transaction_id. Daily ids (3 parts) stay as given next to bulk ids (4 parts). No year or date is parsed out of an id, because part 3 of a bulk id is not the transaction year. build_source also keeps one row per id with row_number, ordered by _conformed_at DESC, then source DESC, so the newest stg row wins if stg ever held two.
- **Why:** one id is one deal, and the mart counts deals.
- **Rejected:** dropping the daily rows. They are real sales.
- **Known gap:** the same deal could arrive once under a daily id and later under a bulk id. The check daily_bulk_duplicate detects it and does not fix it. Today it finds 0 (bulk max date 2026-08-20, daily dates 2026-08-23 and 24, no overlap).
- **Measured:** 1,775,942 rows (v2 1,770,192 + v1-only 5,721 + daily 29), all ids unique.

## D5-002: project_id comes from the name bridge, joined on name and area
- **Date:** 2026-11-26 | **Status:** applied (build_source)
- **Decision:** area_id is taken straight from stg. project_id is looked up in name_project_bridge, joined on the normalised name AND area_id. The bridge is first grouped to one row per (name_key, area_id) with n_ids = count distinct project_id. Blank name gives -2. Exactly one project gives its id. Anything else gives -1 (name not found in that area, or more than one project).
- **Why:** the bridge column n_keys counts a name across all areas, so it would mark a name as ambiguous when it is unique inside one area. Grouping by name and area removes the extra rows a join would otherwise create.
- **Rejected:** using n_keys. Putting a building or developer link in the fact: stg has no developer name and no building bridge exists, so both are reached through project.
- **Measured:** -2: 468,251. -1: 58,098. Linked: 1,249,593. Ambiguous: 0. Total 1,775,942.
- **Known gap:** 12,141 rows have a project name found only in another area and get -1. 94 real projects have a blank name and no bridge row.

## D5-003: record_hash covers 19 business columns
- **Date:** 2026-11-26 | **Status:** applied (HASH_COLUMNS, _hash_expr)
- **Decision:** record_hash is sha2 (256) over 19 columns, each cast to STRING, NULL replaced by the marker <NULL>, joined with the separator |. Out of the hash: place and project names, the other text labels (trans_group_en, procedure_name_en, property_type_en, property_sub_type_en, reg_type_en, building_name_en, master_project_en, nearest_metro_en, nearest_mall_en, nearest_landmark_en), the resolved project_id, source, and the lineage columns.
- **Why:** the hash answers one question: did the business facts of this deal change. A renamed area or label must not restate thousands of rows.
- **Rejected:** hashing every column (a rename restates thousands of rows). Hashing only date and price (a change in area, type or parties would go unseen).
- **Measured:** 1,689,744 distinct hashes for 1,775,942 rows. The hash has no transaction_id, so it is not a key.
- **Consequence:** a change only in an unhashed column does not update the fact. See D5-010.
- **Known gap:** a real value equal to the text <NULL> would hash like a NULL (not tested).

## D5-004: Columns of the fact and history tables
- **Date:** 2026-11-26 | **Status:** applied (SOURCE_COLUMNS, migration 015)
- **Decision:** fact_transaction has 38 columns: the 36 stg columns minus area_name_en and project_name_en, plus project_id, record_hash, _first_loaded_at and _last_changed_at. fact_transaction_history has 24: transaction_id, record_hash, the 19 hashed columns, valid_from, valid_to, is_current. NOT NULL: transaction_id and record_hash in both tables, and valid_from and is_current in history. valid_to is NULL for the current row.
- **Why:** names are reached through the dimensions. The 4 bad dates (all v2, years 1416 to 1422) stay in the fact, and the mart filters them later. A sale-only filter is a mart rule.

## D5-005: History is SCD2, written in two statements, before the fact
- **Date:** 2026-11-26 | **Status:** applied (merge_history, merge_fact)
- **Decision:** a change is the same id with a different record_hash. Statement A is a MERGE that closes the current history row (valid_to = run time, is_current = false) when the hash differs. Statement B is an INSERT of a current row for every id with no current row. merge_fact then updates a matched fact row only when the hash differs, and sets _last_changed_at. valid_from, valid_to and _last_changed_at are the build run time, taken once per run, not a business date. Ids missing from stg are never deleted (no NOT MATCHED BY SOURCE). History is written before the fact.
- **Why:** one MERGE cannot both close the old row and insert the new one for the same id without a union trick. Two plain statements are easier to read and to check.
- **Rejected:** one MERGE with a union trick. SCD1 (overwrite only), because it loses the old values.
- **Parameters:** values go in as named parameters (args={"ts": run_ts}), which works on serverless.
- **Known gap:** a crash between the history write and the fact write leaves history ahead of the fact. fact_history_hash_agree would flag that state, and the next run fixes the fact with a later run time (not tested).

## D5-006: Liquid clustering, chosen per table
- **Date:** 2026-11-26 | **Status:** applied (migration 015)
- **Decision:** fact_transaction is CLUSTER BY (instance_date, area_id), because the mart reads by month and area. fact_transaction_history is CLUSTER BY (transaction_id), because the close step looks up one id.
- **Why:** each table is clustered for the query that hits it hardest. CLUSTER BY is never mixed with PARTITIONED BY or ZORDER.
- **Rejected:** fact clustered on transaction_id only. It suits the merge but not the mart.

## D5-007: merge_history and merge_fact take the table name as a parameter
- **Date:** 2026-11-26 | **Status:** applied (commit "Give merge_history and merge_fact table-name defaults")
- **Decision:** both functions take history= and fact= with the real tables as defaults. A normal run passes nothing. A test passes a scratch table.
- **Why:** the change path can be tested on copies, so a fault cannot touch dld.
- **Rejected:** copying the code into a test version, which could drift from the real one.

## D5-008: Merge proofs
- **Date:** 2026-11-26 | **Status:** measured
- **First run:** history 1,775,942 rows, all current. Fact 1,775,942 rows, all never changed.
- **Second run (new run time):** same counts, 0 closed, 0 updated.
- **Empty merges still commit:** DESCRIBE HISTORY shows the fact MERGE (inserted 0, updated 0, files 0), the history MERGE (0 rows) and the history INSERT (numFiles 0) each as a version.
- **Change path, on scratch copies in learn.core (1,000 rows):** 3 ids got actual_worth + 1000. After the merge, history had 1,003 rows (1,000 current, 3 closed) and the fact had 997 never-changed rows. The 3 closed history rows and the 3 changed fact rows are the same ids (1-102-2000-2, 1-102-2003-103, 1-102-2003-110). Each new worth is the old worth + 1000, valid_to equals _last_changed_at, and the new current history row has valid_to NULL and a hash equal to the fact row.
- **Cleanup:** the two scratch tables were dropped. Nothing in dld was touched.

## D5-009: Seven fact checks
- **Date:** 2026-11-26 | **Status:** applied in checks/run_all.py
- **Checks:**
  - fact_key_unique: no duplicate or NULL transaction_id in the fact.
  - history_one_current: every id in history has exactly one current row.
  - history_flag_agrees: is_current true has valid_to NULL, is_current false has a valid_to.
  - fact_history_hash_agree: every fact row has a current history row with the same hash.
  - fact_project_sentinels: no NULL project_id, and every project_id exists in dim_project.
  - fact_rows_match_stg: fact row count equals stg row count.
  - daily_bulk_duplicate: no daily row matches a bulk row on area_id, procedure_area, actual_worth and instance_date.
- **Break tests:** each was broken once with a session-only TEMP VIEW passed through a function default. history_flag_agrees first passed its break, because the view copied a closed row and no closed rows existed. The fault was rebuilt from a current row and then it failed.
- **Rule learned:** a break test must plant a fault the check can see.
- **Proof:** one run_checks run wrote 70 rows (63 + 7), 0 failed.
- **Limit:** fact_history_hash_agree looks one way only. A current history row with no fact row is not caught. fact_rows_match_stg compares counts, not ids.

## D5-010: Known gaps (accepted)
- **Date:** 2026-11-26
- Before the scratch test, the change path had never run. The checks cover the end state only.
- A change only in an unhashed column (labels, building name, master project, nearby places, project_id) does not reach the fact. Read from the MERGE condition, not tested.
- Same deal under a daily id and a bulk id: detected, not fixed.
- A NULL in any of the four matched columns makes daily_bulk_duplicate skip that daily row.
- Each run adds no-op commits to the fact and history logs.
- Carried from D4: min date 1416-07-02 (4 rows, all v2), 346 actual_worth differences between v1 and v2, Arabic property_usage_en in 6,295 rows, build_stg_daily not run twice.
- A change only in source (for example a row moving from daily to bulk with the same facts) does not reach the fact.
- An empty stg would not delete anything from the fact, because the MERGE has no NOT MATCHED BY SOURCE. fact_rows_match_stg would fail. Read from the code, not tested.


## D5-011: Reconcile the fact against the sale index with three median lines
- **Date:** 2026-11-26 | **Status:** applied (checks/check_reconcile.py)
- **Decision:** the check compares the monthly median sale price in core.fact_transaction with raw.sale_index_v2, in three lines. flat: property_type_en = Unit and property_sub_type_en = Flat, against flat_monthly_price_index. villa_a: property_type_en = Villa, any sub-type, against villa_monthly_price_index. villa_b: property_type_en = Villa and property_sub_type_en = Villa, against villa_monthly_price_index. Only trans_group_en = Sales rows count.
- **Why:** the index has a Flat line and a Villa line, and its own definition of Villa cannot be seen from the data. Two Villa lines measure how much the answer depends on that definition. The result can say one line is closer. It cannot say which one is correct.
- **Rejected:** a single Villa line, which would hide the dependence on the definition. Land and Building have no index line, so they are not compared.
- **Measured (sales):** Unit 1,049,192 (Flat 937,068), Villa 186,104 (sub-type Villa 108,743, blank sub-type 77,361), Land 109,931, Building 16,105.

## D5-012: What the reconcile check computes and records
- **Date:** 2026-11-26 | **Status:** applied
- **Decision:** per line, the exact median of actual_worth per calendar month (percentile_cont(0.5) WITHIN GROUP, month from trunc(instance_date, 'MM')) is joined to the index month (to_date(first_date_of_month)). gap_pct = 100 * (median / index_value - 1). The index text is read with try_cast to DOUBLE, and months with a NULL or non-positive index are skipped. The check returns one four-key dict per line with months compared, mean absolute gap, maximum absolute gap with its month, and first and last month. passed means at least one month was compared. The check does not fail on the size of the gap.
- **Why:** the index is a different measure from ours, so a gap is a finding to record, not an error. A median is computed at the grain shown (month and line) and never averaged from smaller medians.
- **Rejected:** percentile_approx. The exact median for the Flat line ran 247 months in 1.9 seconds on serverless, so there is no accuracy to record. Failing on a gap threshold, because no threshold can be justified from the data.
- **Design:** check_reconcile does not import run_all.py, to avoid a circular import once run_all.py imports it. It catches its own errors into the dict, and table names are function defaults so a break test can pass a TEMP VIEW. It returns a list, so main uses extend.

## D5-013: The reconcile check runs inside the run_checks job
- **Date:** 2026-11-26 | **Status:** applied (run_all.main calls check_reconcile)
- **Decision:** main extends its results with the three reconcile dicts, so the gap is measured again on every run. One run now writes 73 rows (70 + 3).
- **Why:** the gap is measured again on every run of run_checks, so a change in the fact shows up without anyone having to remember a manual check. A scratch notebook runs only when I open it.
- **Rejected:** running it only from a scratch notebook and writing the gap once in this file, because the number would go stale.
- **Proof:** one run_checks run wrote 73 rows, 0 failed (the two runs before wrote 70 and 63). Run time was 2m 16s against 2m 3s for the previous run. These are single runs, so the difference is not proven to come from this check.

## D5-014: Reconcile results and how they were verified
- **Date:** 2026-11-26 | **Status:** measured
- **Result:** every line compared 159 months (2011-03-01 to 2024-05-01), the whole index range. flat: mean absolute gap 13.4%, maximum 34.1% in 2018-09. villa_a: mean 23.4%, maximum 77.4% in 2015-07. villa_b: mean 11.9%, maximum 32.9% in 2018-06. villa_b is closer to the index than villa_a. This does not show which definition of Villa the index uses.
- **Own-query check (flat, 2018-09):** a separate query with a date range instead of trunc found 1,530 sales rows, median 715,000 and index value 1,084,357. The gap is 100 * (715,000 / 1,084,357 - 1) = -34.06%, which matches the 34.1% the check printed. The check records absolute values, so the sign of the other gaps is not stored.
- **Break test:** every actual_worth multiplied by 10 in a session-only TEMP VIEW, passed as fact. Mean absolute gaps rose to 802.5% (flat, maximum 1,196.6% in 2021-11), 1,091.7% (villa_a, maximum 1,673.8% in 2015-07) and 862.7% (villa_b, maximum 1,218.9% in 2011-12). passed stayed True on all three lines, as designed. The fault shows only in the detail text. For villa_a the printed 1,673.8% equals 100 * (10 * 1.774 - 1), so the arithmetic of the check agrees with the healthy gap of 77.4%.
- **Not verified:** that the index columns are a total price in AED. They are text and look like prices, but their unit is not documented in the data.

## D5-015: Sales count differs from the brief
- **Date:** 2026-11-26 | **Status:** measured, cause unknown
- **Measured:** core.fact_transaction has 1,361,332 rows with trans_group_en = Sales (Mortgages 348,638, Gifts 65,972, total 1,775,942, no NULL actual_worth). The brief states 1,355,793 sales. The difference is 5,539.
- **Decision:** the difference is recorded as measured. The fact is not adjusted to match the brief.
- **Note:** 5,539 is close to the 5,721 v1-only rows, but no link between them was tested.

## D5-016: Reconcile limits and a date split
- **Date:** 2026-11-26
- The index ends in 2024-05 and the fact runs to 2026-08, so only the overlapping months are compared.
- A month with few sales gives a noisy median, and the check does not weight months by their count.
- A median line and an index line can differ for real reasons (property mix, method), not only because of data faults.
- Dates before 2000 split into two different groups. Impossible years: 4 rows, all v2, 1416-07-02 to 1422-11-23 (the D5-004 and D5-010 number). Old but plausible years: 5,759 rows, v1 3 (1999) and v2 5,756 (1966-01-18 to 1999-12-29), kept and not investigated. Together 5,763. Both groups fall before the index starts, so neither affects the reconcile.
- Whether the blank Villa sub-type is a real NULL or the text null is not verified. It does not change any reconcile line.

## D5-017: Fact sales count against raw v2 and the brief
- **Date:** 2026-11-26 | **Status:** measured, partly explained. Adds to D5-015, which stays unedited.
- **Measured on raw.transactions_v2 (1,770,192 rows):** reg_type_en Existing 1,126,981 and Off-Plan 643,211. trans_group_en Sales 1,355,773, Mortgages 348,502, Gifts 65,917. Each set sums to 1,770,192.
- **Against the brief:** Sales is 20 below 1,355,793. Existing is 18 below 1,126,999 and Off-Plan is 9 below 643,220. The brief's two reg_type figures sum to 1,770,219, which is 27 above the row count it states.
- **Fact by source (query on core.fact_transaction):** v2 Sales 1,355,773, Mortgages 348,502, Gifts 65,917, equal to raw v2. v1-only Sales 5,541, Mortgages 126, Gifts 54 (5,721 rows). Daily Sales 18, Mortgages 10, Gifts 1 (29 rows).
- **Reading:** fact Sales 1,361,332 = 1,355,773 + 5,541 + 18. The 5,539 in D5-015 is 5,559 added sales minus 20 (raw v2 below the brief).
- **Not verified:** why raw v2 is below the brief. No cause was tested.

## D5-018: dim_building is not linked to the fact (documented limit)
- **Date:** 2026-11-26 | **Status:** accepted limit
- **Decision:** the fact links to dim_area through area_id and to dim_project through project_id. dim_developer is reached through dim_project. dim_building has no key in the fact.
- **Why:** stg holds only building_name_en and no building key, and names can repeat across areas. A real link needs a building bridge, a change to merge_fact.py and the fact table, migration 016, a rebuild and new checks. The same kind of name join already left 12,141 rows with project -1 (D5-002).
- **Rejected:** linking through project, because one project has many buildings and cannot pick one. A name-only link, for the same reason as above.
- **Consequence:** building_name_en stays in the fact as an unhashed label. A sale can be filtered by building name but not joined to dim_building. Next step if needed: a building bridge.

## D5-019: The 20 sales rows are the daily feed, not a gap in v2 (measured)
- **Date:** 2026-11-26 | **Status:** measured, closes D5-017's open question
- **Measured:** raw.transactions_v2 is complete: 1,770,192 rows, 1,770,192 distinct ids, no NULL or blank in trans_group_en and reg_type_en, en↔ar 1:1. No rows are missing from the load.
- **Measured:** the brief's three check numbers exceed v2 by exactly the daily file's counts for Sales (+20 = daily raw Sales 20) and Off-Plan (+9 = daily raw Off-Plan 9). Existing is +18 where the daily file has 22 Ready. The brief's reg_type pair sums to v2 + 27; our daily file has 31 rows.
- **Reading (inferred, not observed):** the brief's numbers were computed on a dataset that included a snapshot of the live daily feed with 27 reg_type rows (18 Existing + 9 Off-Plan) and 20 Sales, 4 Ready rows fewer than the file we downloaded. Two exact matches (Sales, Off-Plan) plus the +27 sum make this the only reading consistent with all four numbers.
- **Side finding:** the 2 quarantined daily rows are both Sales, so the fact holds 18 of the daily 20. All 29 daily rows in stg and the fact have reg_type_en NULL, because conform.py does not map IS_OFFPLAN_EN ('Ready'/'Off-Plan') to the v2 vocabulary. Not recorded before. Next step if needed: map the two values in conform_daily and rebuild.

## D9-001: build_mart is a full rebuild with INSERT OVERWRITE
- **Date:** 2026-11-26 | **Status:** applied in etl/build_mart.py
- **Decision:** build_mart runs the five INSERT OVERWRITE statements from the sql/mart files (dim_date, price_monthly, price_percentiles_monthly, price_percentiles_dubai_monthly, market_monthly), counts rows after each write, returns the five (table, count) pairs, and appends one refresh_log row per table (run_id, target_table, rows_written, refreshed_at). sale is a view over core.fact_transaction and refresh_log is the log, so neither is overwritten.
- **Why:** the mart is fully derived from core, so replacing whole tables each run cannot accumulate duplicates or leave a half-written table, and needs no merge key. The count after each write is the evidence that the write landed.

## D9-002: Seven mart checks in run_all.py
- **Date:** 2026-11-27 | **Status:** applied; last run_checks result 89 rows, 89 passed, 0 failed
- **Decision:** seven mart checks, each one small function returning the four-key dict with table names as function defaults, each broken once to prove it can fail (both sides where the check has two sides):
  - mart_grain_unique — grain keys unique per table (the_date for dim_date; area_id, month_start, property_type_en, property_sub_type_en for the other four)
  - mart_totals_match_sale — market_monthly's sum(sales_count) and sum(total_value) equal the sale view's count(*) and sum(actual_worth), so the aggregate cannot drift from the rows it was built from
  - mart_prices_valid — the price columns (mean_sqft_price, p25_price) on the tables that have them
  - mart_percentile_order
  - mart_dubai_keys_agree
  - mart_dim_date_complete
  - mart_refresh_log_latest — the latest run_id logged exactly the five expected tables, and each logged rows_written equals the current count
- **Break tests:** run by passing a different object through the function defaults, never by touching a dld object.
- **Known limit:** the value side of mart_totals_match_sale is not proven by its break test alone.

## D9-003: Small mart rules
- **Date:** 2026-11-27 | **Status:** applied
- **Decision:** refresh_log.refreshed_at is stored in UTC (IST is +5:30), same rule as check_run.checked_at (D1-021). dim_date.is_weekend marks Saturday and Sunday only. The partial-month rule reads dim_date.

## D9-004: The dashboard is a workspace object, recorded like a job
- **Date:** 2026-11-27 | **Status:** built by hand, not in Git
- **Decision:** dld_mart_dashboard has 3 charts and reads price_percentiles_dubai_monthly and market_monthly only; widget 3 was skipped. It is recorded here like the jobs (D1-023).
- **Chart choice:** the percentile chart shows the total AED price, not the sqft price. Unit / Flat is the safe percentile group; Villa / Villa is thin; the rest are too thin. The thin-cell counts are check level, not verified.
- **Not verified:** whether the dashboard is published and how it would look to a reader.

## D9-005: Unexplained mart findings, recorded not investigated
- **Date:** 2026-11-27 | **Status:** recorded; nothing was adjusted
- **Measured:** an unexplained step down in the market line from April to May 2026. Tiny actual_worth values. 3 percentile-only keys (check level).
- **Cross-reference:** the 5,759 old dates (1966 to 1999) are already recorded in D5-016 and were not investigated there either.
- **Decision:** all recorded as-is, no cause was tested before the D9 wrap-up.

## D9-006: dld_reader — a hand-made group with deny-by-default grants
- **Date:** 2026-11-29 | **Status:** applied, migrations 019 to 021
- **Decision:** group dld_reader was created by hand (an account-level object, not DDL in dld). Entitlements: Consumer access On, Databricks SQL access On, Workspace access Off, Admin Off. I am not a member.
- **Grants:** USE CATALOG dld, USE SCHEMA dld.mart, SELECT on price_percentiles_monthly, price_percentiles_dubai_monthly, market_monthly. Nothing else.
- **Rejected:** schema-level SELECT on dld.mart — it would also expose mart.sale, the sales view over the fact.
- **Design:** grants deny by default (an ungranted table is invisible to the reader), while the row filter and column mask on the granted tables are default-open demonstrations (D9-008).

## D9-007: The filter that hid nothing — fix forward 019 to 020
- **Date:** 2026-11-29 | **Status:** applied
- **Context:** the first row filter (migration 019) hid nothing.
- **Decision:** migration 020 added the working filter (dld.mart.reader_labelled_filter on property_sub_type_en of price_percentiles_monthly). 019 stayed applied and unedited, so the ledger and history show both. Fix forward, never edit an applied migration.
- **Limits:** the filter depends on the literal '(not stated)' — if that label ever changes upstream, the filter must change too. The owner is not exempt from filters and masks.
- **Proof order and cleanup:** INSERT OVERWRITE with the filter attached was proven on learn.probe_d9 first, then run on the real table. learn.probe_d9 was dropped in the end-of-D9 cleanup on 30 Nov (CASCADE, taking price_percentiles_probe with it), verified gone by SHOW SCHEMAS; learn.raw held no practice tables by then, they had already been cleaned earlier.

## D9-008: Masks and filters are demonstrations, and their limits
- **Date:** 2026-11-29 | **Status:** applied
- **Decision:** the mart holds no personal data, so the mask (reader_p50_mask on p50_price) and the filter are demonstrations of the mechanism, not protection.
- **Known gap:** the mask is on price_percentiles_monthly only; price_percentiles_dubai_monthly is granted UNMASKED.
- **Proof limit:** grants are proven only by SHOW GRANTS — there is no second user and I am not in dld_reader.
- **Not investigated:** why the mart has no -1 or -2 rows.
- **Maintenance:** mart_reader_grants pins the literal names from migrations 019 to 021, so a new mart table needs a new grant and a check update. Two small checks (mart_reader_grants, mart_reader_controls) were chosen over one combined check, per the one-fault-per-function rule.
- **Not verified:** whether a reader needs EXECUTE on the functions; whether a reader can query mart.sale without access to core.fact_transaction; whether SHOW GRANTS works on a TEMP VIEW; whether DROP ROW FILTER is safe on a table with no filter.

## D9-009: Maintenance belongs to Predictive Optimization
- **Date:** 2026-11-30 | **Status:** observed
- **Observed:** Predictive Optimization is ENABLE at metastore level; it ran OPTIMIZE and COMPUTE STATS on core.fact_transaction on 26 and 27 Nov, and nothing on market_monthly (my reading: one small file — not verified).
- **Decision:** no OPTIMIZE or VACUUM of our own in code, jobs or migrations. They act on files, not table definitions, so they do not belong in the migration ledger; ownership stays with Predictive Optimization. Its schedule and limits on Free Edition are unknown (known gap).
- **Manual actions:** one manual OPTIMIZE on core.fact_transaction, a demonstration no-op: 0 files added, 0 removed, both files already inside the 16 to 64 MB target ranges, no commit written. VACUUM RETAIN 168 HOURS DRY RUN returned 0 files on fact_transaction and market_monthly (all files under 168 hours old). No real VACUUM was ever run.
- **Verified on 30 Nov (recheck):** SHOW TBLPROPERTIES sets no retention property on fact_transaction or market_monthly, so the 7-day deletedFileRetentionDuration default applies. The fact's history: CREATE 25 Nov, two MERGEs 26 Nov, two OPTIMIZE commits 9 seconds apart 26 Nov (why two: not verified), SET TBLPROPERTIES 27 Nov (what it set: not verified), COMPUTE STATS 27 Nov, and nothing after — the manual Step 8 OPTIMIZE wrote no commit, confirmed. market_monthly holds three WRITE versions (27 Nov 09:44, before the first refresh_log run at 10:47 — the build before refresh_log existed; 27 Nov 10:47; 30 Nov 05:59) against two refresh_log runs.
- **Dropped:** a file-count check. Its limit would have been a guess, run_checks has no trigger so nothing would re-assert it, and refresh_log itself grows about five files per run (10 rows in 10 files of about 1.8 KB after 2 runs, nothing compacts it).
- **From creation:** core.fact_transaction has deletion vectors and row tracking.

## D9-010: The freshness alert is a demonstration with no recipient
- **Date:** 2026-11-30 | **Status:** live in the workspace, not in Git
- **Decision:** alert d9_freshness_alert, recorded here like the jobs and the dashboard. The query reads days_old = datediff(current_date(), max(instance_date)) from core.fact_transaction; condition FIRST_ROW days_old > 7; notify Once; no recipient, because the data is a one-off snapshot; schedule daily 08:00 IST.
- **State:** the newest instance_date is 2026-08-24, so the alert is red on purpose (98 days old when measured on 30 Nov). Manual run 30 Nov: Triggered, "No notifications were sent" (no recipient). The quiet state was proven at threshold 120 (OK).
- **Not verified:** the first scheduled 08:00 run — check the evaluation history after 08:00 IST on 1 Dec, one new row expected.
- **Cleanup:** pause or delete, decision due after the first scheduled 08:00 IST run is observed on 1 Dec.

## D9-011: Dashboard extended to 4 pages and 10 widgets (supersedes the 3-chart state in D9-004, which stays unedited as history)
- **Date:** 2026-11-30 | **Status:** built in the dashboard editor; state read from the dashboard file, not in Git
- **Change:** the dashboard grew from 3 charts to 4 pages with 10 widgets:
  - dubai_unit_flat_percentiles: Unit/Flat p25/p50/p75 total sale price (AED) by month, last 60 full months (line).
  - monthly_sales_and_value: sales per month (bar) and total sale value per month (bar), last 60 full months.
  - dubai_market_structure: two KPI counters (transactions, total value, last 12 full months), a percent-stacked area of the monthly sales mix by property type ('(not stated)' excluded), and top 10 areas by sales count (bar) with the same areas' total value (bar), last 12 full months.
  - dubai_price_trends: median price per sqft for the top 4 segments (percentile_cont at the month and segment grain, shown as small multiples — facet by segment, 2 columns — after the single 4-line chart proved unreadable), and the monthly share of sales linked to a project — the off-plan proxy (line), last 60 full months.
- **Tables read (from the dashboard file):** dld.mart.dim_date (the full-month cutoff in every dataset), dld.mart.market_monthly, dld.mart.price_percentiles_dubai_monthly, dld.mart.sale, and dld.core.dim_area (area names for the top 10 charts).
- **Cutoff rule:** every dataset derives last_full_month from dim_date: the dates from the newest stamped date to the month end are generated, and if any weekday is still missing, the month is not full and the window ends the month before.
- **Measured (30 Nov, own query):** the last full month is 2026-07; the 12-month KPIs are 196,202 transactions and 613,314,407,748 AED; the top 4 segments by priced-sale count are Unit / Flat (557,739), Villa / Villa (65,031), Unit / Office (16,437), Unit / Hotel Apartment (11,853).
- **Masked columns avoided:** no dataset reads a masked column — p50_price in price_percentiles_monthly (reader mask, D9 Step 7) is not used.
- **Deviation from the mart-only rule:** the top 10 charts join dld.core.dim_area, outside the mart. Accepted, because the dashboard is a demonstration, and recorded as a known gap, not fixed.
- **Reader consequence (read from the grant list, not tested):** dld_reader can SELECT price_percentiles_monthly, price_percentiles_dubai_monthly and market_monthly only. dim_date, mart.sale and core.dim_area are not granted, so every widget's cutoff fails and the four widgets that read mart.sale or dim_area fail on top — the whole dashboard fails for the reader. A fix would need a mart areas object and grants for dim_date and mart.sale; not done at D9's end.
- **Not verified:** whether the dashboard is published, and how it renders.


