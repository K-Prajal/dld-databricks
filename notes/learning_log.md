# Learning log

## D1 Foundation

### 2026-10-15: Git folder connected to GitHub
**What I built:**
- A private GitHub repo `dld-databricks` with a Python .gitignore
- A Git folder in my Databricks workspace cloned from it
- The project folder skeleton (sql/ddl, etl, checks, tests, notebooks, notes)

**What broke:**
- Error: "The link to your GitHub account does not have access"
- Why: the Databricks GitHub app was linked, but not given access to this repo
- How I fixed it: on GitHub, Settings > Applications > Databricks > Configure, then added `dld-databricks` under "Only select repositories"

**What I learned :**
- A Git folder is a Databricks folder linked to a GitHub repo.
- .gitignore keeps secrets and data files out of Git.
- Git doesn't track empty folders, so each one needs a placeholder file.

**Next step:**
- Plan 001_schemas.sql and try to create catalog dld
> end

**What i build:**
- I created the catalog dld, 5 schemas raw, stg, core, meta, mart and 2 volumes landing and checkpoints in raw schema. and created a decision.md file in notes for writing my reasons for decision.
- nothing broke 
- commited the changes into github
> end

### 2026-10-16: Migration ledger
**What I built:**
- `004_meta.sql` creates `dld.meta.schema_migration` (managed Delta table) and I inserted the first two hashes.

### 2026-10-21: SQL and PySpark prep
**What I built:**
- INSERT and DELETE on the ledger, DataFrames with DDL-string and StructType schemas, `spark.sql` with named parameters, temp views, write modes with `saveAsTable`, and `DESCRIBE HISTORY`.

**What broke:**
- I ran a test INSERT (`abc123`) on the real ledger, and the fake row had to be deleted. A table name in SQL points at the real table whichever file runs it.
- I passed the column name instead of the file name as a parameter value, so the query returned nothing.
- I read `numOutputRows` as the table's size. It is the rows one commit wrote.

**What I learned:**
- DDL changes structure and DML changes rows. A DELETE needs a WHERE, and I preview it with a SELECT first.
- A SQL INSERT shows as `WRITE` (mode Append) in the history. A managed table's files go when I drop it, and an external table's files stay.

### 2026-10-21: hashlib, errors, pytest
**What I learned:**
- SHA-256 gives 64 hex characters, and a one-character change gives a different hash. It needs bytes, not text.
- An uncaught exception ends the program, so the job shows as failed. A test is a `test_` function with `assert`, or `pytest.raises` for an expected error.

### 2026-10-21: Built `etl/migrate.py`
**What I built:**
- `list_migrations`, `get_applied`, `file_sha256`, `check_migration`, `verify_applied`, `split_statements`, `apply_migration` and `main`, called from `notebooks/d1_foundation`.

**What broke:**
- In `verify_applied` I wrote `not in applied` instead of `in applied`, which skipped every check. I also used `return` inside a loop, which would stop after the first file.
- I named a variable `set`, which hides Python's built-in `set`.

**Proof:** a run on a temporary copy with an edited `004_meta.sql` raised `RuntimeError: Migration file '004_meta.sql' was edited after it ran.` The latest version stayed at 9, so nothing was changed.

**What I learned:**
- A verify phase must run before any apply, and a ledger rewrite (my TRUNCATE) shows in the history.

## 2026-10-22

**Done**
- Wrote and applied 006_fix_check_run.sql. Verified with DESCRIBE TABLE and the ledger.
- Designed run_all.py: constants (EXPECTED_SCHEMAS, EXPECTED_VOLUMES, EXPECTED_COLUMNS), check_schemas, and the check_volumes skeleton.

**Learned**
- CREATE TABLE IF NOT EXISTS silently does nothing if the table exists, and the ledger still records success. A migration "applied" does not prove the object is correct. Check the real object.
- ALTER TABLE works on Databricks, but it cannot change these column types. The accurate statement is "rebuild the table", not "ALTER does not work".
- DESCRIBE TABLE shows names and types, not NOT NULL. For nullability use SHOW CREATE TABLE or information_schema.columns.
- DESCRIBE HISTORY shows operations and versions, not column types. A dropped and recreated table starts a new history.
- SHOW SCHEMAS IN dld and SHOW VOLUMES IN dld.raw list names. SHOW VOLUMES returns two columns: database and volume_name.
- Set subtraction (expected - found) gives all missing names in one line and feeds the detail text.
- A check's verdict must come from the data (passed = not missing), never a hardcoded True.
- A check returns check_name, target, passed, detail. The runner adds run_id and checked_at.
- Constants go at the top of a file: one place to change, easy to read.

**Mistakes to remember**
- Wrote the code before the reasoning in words (skipped the method once).
- Used an undefined name (Existing_schemas) instead of the variable I had just built (found).
- Hardcoded passed = True.
- Guessed `raw` as the volume column name. Look at the real columns with printSchema() before writing.

**Still open**
- check_volumes blanks, check_ledger (try/except), check_drift, main/runner, the Lakeflow Job, optional get_applied tests, the explain-back items, and ticking the skills checklist.
- Not yet used: the uploaded brief HTML saved without its content, so I need a PDF or pasted text if I want to reference it.
- Not ticked yet: skills checklist. Items 2 to 6 of the remaining D1 work are unfinished.

**Done today (additions)**
- run_all.py finished: check_schemas, check_volumes, check_ledger, check_drift, main.
- Happy-path run: 4 rows, all passed. Failure test with a fake schema: job-style error raised, 4 rows still written, 8 rows in total.

**Learned (additions)**
- A check that has never failed is unproven. Break it on purpose, then revert.
- verify_applied returns nothing or raises, so the verdict is reversed: no error means pass, an error means fail with str(e) as detail. try/except turns a raised error into data so the row is still recorded.
- Catch the specific error you expect (RuntimeError), not everything. `except raise X` is invalid, and the class name is case-sensitive (RuntimeError, not RunTimeError).
- A set holds only names. To catch a wrong type you need a dict {column: type}.
- Before indexing a dict with a key from elsewhere, ask whether the key could be missing (real[k] raised KeyError in `wrong`).
- `x is True or False` does not mean "x is True or False". If a value is already a boolean, test it with `if x` or `if not x`.
- `NameError: name 'x' is not defined` means a missing import or a typo.
- All rows of one run must share run_id and checked_at, so one run can be selected later.
- Write first, raise last, so a failing run still leaves its evidence.
- After editing a .py file, importlib.reload before calling it again.
- commit and push done.
**Mistakes to remember (additions)**
- Hardcoded passed = True. Used r[0] for the volume name, which was the database column.
- Wrote `except raise RunTimeError`. Forgot to import uuid and datetime.
- Used `is True or False` for the failed list.
- Left `real[k]` unguarded in drift.
- Skipped predictions before running code. Do it every time.

**Still open**
- Lakeflow Job (I need to study jobs first), optional get_applied tests, the explain-back items, the skills checklist tick.

**Done (job)**
- Created notebooks/d1_run_checks (one cell) and the job run_checks. First run Succeeded, a deliberate "bogus" run Failed, retries switched off, final run Succeeded.

**Learned (job)**
- A job is a saved, named run of one or more tasks on compute, with a run history. A task fails when the code raises, which is why main raises at the end.
- Job run ID identifies one run of the whole job. Task run ID identifies one task inside it. Repair run re-runs only the failed tasks.
- A green job proves little. Make it fail once on purpose and check that the status goes red.
- On serverless, auto-optimization can retry a failed job up to 3 times. Turn it off for deterministic checks.
- The job reads files from the workspace Git folder, so an uncommitted scratch edit (like "bogus") affects the next run. Revert it straight away.
- run_id groups rows: a grouped query on check_run showed 7 runs of 4 rows, and exposed the retry as two runs 24 seconds apart.
- checked_at is UTC. IST is 5.5 hours ahead.
- Ignore AI-suggested triggers unless I chose them.

**Mistakes to remember (job)**
- Passed the checks folder instead of sql/ddl as the migrations path.
- Missed that I had not read the Retries setting before running a failing test.

***D1 IS COMPLETED***


















































