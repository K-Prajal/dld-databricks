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
- check_volumes blanks, check_ledger (try/except), check_drift, main/runner, the Lakeflow Job — (closed the same day: run_all.py finished and the run_checks job created). The explain-back items — (closed 26 Nov: the D2 and D3 explain-backs). Ticking the skills checklist — (closed: done.)
- Not yet used: the uploaded brief HTML saved without its content, so I need a PDF or pasted text if I want to reference it. (closed: the brief's numbers were used in the D5 close-out.)
- Not ticked yet: skills checklist. Items 2 to 6 of the remaining D1 work are unfinished. (closed: the checklist was done and D1 completed.)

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
- Lakeflow Job (I need to study jobs first) — (closed the same day: the run_checks job). The explain-back items — (closed 26 Nov: the D2 and D3 explain-backs). The skills checklist tick — (closed: done.)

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

## 2026-11-05 — D2 Step 2 (feasibility checks A–D)

**Done**
- Gate re-verified: dld has only the two meta tables; both volumes empty; no leftovers.
- Check A: created workspace secret scope `dld` with `WorkspaceClient`; dummy round trip; deleted the dummy; saw the missing-secret error on purpose.
- Check D: COPY INTO FILEFORMAT = EXCEL works on serverless. Two practice tables in learn.raw (`d2_excel_test`, `d2_excel_test2`). Found `headerRows` (the real option), enabled the timestampNtz table feature, loaded 3 rows: names id/name/sale_date, id bigint, sale_date timestamp_ntz.
- Check B parked (SAS link broken in transit). Check C deferred (the copy in Step 5 is the test).

**Learned**
- FORMAT_OPTIONS are read rules for the source; COPY_OPTIONS are write rules for the target. mergeSchema belongs in COPY_OPTIONS.
- The Excel header option is `headerRows` (0/1), not `header`. Unknown options are silently ignored — no error, no effect. Dangerous.
- `headerRows=0` → all STRING columns named _c0… with the header row as data. `headerRows=1` → real names + types. The PDF wants both (real names + all text): open design question for Step 3.
- Newer types need a Delta table feature enabled: `ALTER TABLE … SET TBLPROPERTIES ('delta.feature.timestampNtz' = 'supported')`.
- Databricks redacts secret values in cell output ([REDACTED]). Display layer only — the kernel still holds the value, so a comparison (==) is the proof, never a print.
- Error messages often contain their own fix — three times today.
- A dbutils error arrives wrapped as Py4JJavaError — read the message, ignore the wrapper name.
- A file's printed size is not part of its name (I pasted " 5427" into a path).
- Spaces in volume file names work for COPY INTO (good for "projects_2026-07-06_16-25-21_0001 (1).xlsx").
- openpyxl is not on this serverless compute, so .xlsx parsing must happen inside the engine (COPY INTO), not in Python.
- Wrong predictions are the interesting ones: I predicted id would be string; it came back bigint, because headerRows=1 switches on type inference.

**Mistakes to remember**
- At the gate I guessed 10–20 tables and 7 volumes, and sent no prediction before running. The real answer was 2 tables and 2 volumes.
- Ran cells three times without sending the prediction first.
- Copied the size number into the file path.
- Guessed an option name (`header`) instead of checking the documented options list first.

**Still open**
- Fix the SAS link (before Step 5): full link on one line, browser test; ask sir for a fresh one if needed. (closed in D2 Step 4: the fresh link was browser-tested.)
- Step 3 design session (names vs types is the first question). (closed in D2 Step 3: settled by D2-007 and then D2-012.)
- Practice objects in learn.raw (d2_excel_test, d2_excel_test2, Practice set.xlsx): clean up at the end of D2. (closed after D2: the tables were dropped and Practice set.xlsx is gone — verified 30 Nov.)
- D1 leftovers: skills checklist unticked — (closed: done); patterns.md updates (try/except-to-data, set subtraction, one run_id per run, deliberate-failure test, read-the-error's-suggestion) — (closed: folded into the cheat sheet.)

## 2026-11-05 — D2 Step 3 (raw layer design)

**Done**
- First choice was Design 2 (all-string raw, the PDF rule). Tested it: headerRows=1 + inferSchema=false on learn.raw.d2_excel_test3.
- The option was silently ignored — typed schema again, 3 rows. My prediction's second branch was right.
- Asked my mentor: forcing all-string is not needed. Reversed the decision — raw keeps inferred types, single COPY INTO with headerRows=1 (D2-007). d2_excel_test3 is the proof it works.
- Chose Auto Loader for all CSVs, including the 722 MB transactions file (D2-008).
- Found the Blob container layout myself (extract-1 flat with 5 v1 files, extract-2 with 9 main-table files, landing feed for D6). Decided per-source subfolders in the landing volume (D2-009).

**Learned**
- The Excel reader ALWAYS infers. 'inferSchema' is not a real option — the second silently ignored option name today, after 'header'. A wrong option name gives no error and no effect.
- Error messages often contain their own fix — 4th time today (the timestampNtz ALTER on a fresh table).
- Auto Loader's CSV default is all-STRING, the mirror opposite of the Excel reader. The same "is raw text?" question has opposite defaults in the two readers.
- COPY INTO re-scans the whole source every run; Auto Loader is incremental through its checkpoint. The 722 MB file settles the choice.
- Auto Loader maps one directory to one table, so the landing layout is a design decision, not an accident.
- Blob layout: v1 = 5 files flat in extract-1/; extract-2 = main tables, transactions split into 2x 568 MB (the D3 split-file case); the container's landing/ is the D6 daily feed.

**Mistakes to remember**
- Locked D2-007 to the PDF's rule before asking my mentor. The discarded experiment still taught me inferSchema is ignored, so nothing was wasted — but asking earlier saves work.
- I let the assistant add cells without my approval (a listing cell I then deleted). New rule: no cell without an explanation and my yes first.

**Still open**
- Fix the SAS link (before Step 5): one line, browser test, fresh link from sir if needed. (closed in D2 Step 4.)
- Step 4: design the download from Blob into the 5 landing subfolders. (closed in D2 Step 4; the layout was later revised to the Blob mirror, D2-009.)
- Clean up learn practice objects at the end of D2: d2_excel_test, d2_excel_test2, d2_excel_test3, Practice set.xlsx. (closed after D2: dropped and gone — verified 30 Nov.)
- D1 leftovers: skills checklist — (closed: done); patterns.md updates (add: wrong option names are silently ignored) — (closed: folded into the cheat sheet.)

## 2026-11-15: D2 Step 4 (download Blob to landing)

**Done**
- Tested the fresh SAS link in the browser. The list request gave AuthorizationPermissionMismatch. I read the link flags myself (sp=r, sr=c, valid to 30 Nov). The signature is valid, but the List permission is missing.
- Decided on the Read-only fix (D2-010): no listing step. Download the 15 exact known paths, guarded by an assert.
- Stored the real SAS in the secret scope with a one-time cell, then deleted the pasted value from the cell.
- Fixed a bug by reading the error: `TypeError: 'StorageStreamDownloader' object does not support the context manager protocol`. In azure-storage-blob 12.22.0, the object from download_blob() cannot be used with `with`. Fix: assign it to a variable and keep `with` only for the file handle.
- First run: copied=15, skipped=0, 1.88 GB, a few minutes. Byte check: dld_transactions-open.csv = 722,684,422 bytes.
- Re-run: the first attempt hung for 16 minutes on a skip-only run that should take seconds. I cancelled it. File sizes were identical, so nothing was written. I restarted Python (`dbutils.library.restartPython()`) and the re-run took seconds: copied=0, skipped=15.

**Learned**
- SAS flags can be read: sr is the scope, sp the permissions, st and se the validity. Only sig is secret.
- AuthorizationPermissionMismatch means the signature is fine but this operation is not allowed. It is different from "Signature did not match".
- `with X as y` needs `__enter__` and `__exit__`. Not every object has them. The error names the object, and the fix is what it implies.
- A pinned `%pip install` can run again safely. "Requirement already satisfied" plus the restart note is normal.
- MiB and MB are different units. 689.2 MiB is 722 MB. Check units before calling a number wrong.
- A one-time cell must never be re-run. Re-running the SAS-store cell would overwrite the real secret with the placeholder. A generic tool warning like "re-run before trusting output" can be wrong for such a cell.
- Expected runtime is a prediction too. A skip-only run should take seconds. If it takes minutes, something is stuck, and a session restart clears it. Cancelling is safe when a byte-level check shows the files are untouched.

**Mistakes to remember**
- I waited 16 minutes before asking about the hung run. I should have asked after the first minute.
- I accepted code that assumed download_blob() is a context manager, without testing it. Do not assume what an API object supports. Let the error tell me.

**Still open (then)**
- patterns.md: wrong option names are silently ignored, not every object is a context manager, one-time cells are never re-run, MiB vs MB, expected runtime as a signal. (closed: folded into the cheat sheet.)
- Skills checklist. (closed: done.)

## 2026-11-15: D2 Step 5 (production extract notebook)

**Done**
- Agreed the design first: `notebooks/d2_extract` with 3 cells (profiling, pinned `%pip`, copy plus an enforced count of 15 files). No widgets.
- Ran it as the evidence run: copied=0, skipped=15, 15 files in landing, assert never fired. The production copy is a no-op by design, the same as the Step 4 re-run.
- I skipped the prediction for this run, because the same logic had already run twice in Step 4. This was my choice and it is against my own prediction rule, so I do not repeat it for anything that writes.

**Learned**
- `spark.conf.get(key, default)` does not return the default when the config is unavailable on serverless. It still raises CONFIG_NOT_AVAILABLE. A default argument is not error handling. try/except is.
- On serverless, the clusterUsageTags configs do not exist. For "who ran this", `SELECT current_user()` works.
- A pinned install can downgrade. The fresh session had 12.29.0, the pin installed 12.22.0, and pip warned about a dependency conflict (azure-storage-file-datalake wants 12.29.0 or newer). The import still worked. Read the warning and judge how much it affects me.
- The pip "you may need to restart" note is generic. The import worked without a restart. This is the second time a generic warning was wrong, after the one-time-cell case.

**Mistakes to remember**
- The profiling cell assumed clusterUsageTags exist, and it broke on the first serverless run. Same rule as the Step 4 bug: test an API assumption, do not carry it over from classic clusters.

**Still open (then)**
- patterns.md: conf.get default does not protect, a pinned install can downgrade. (closed: folded into the cheat sheet.)
- Skills checklist. (closed: done.)

## D2 Steps 6 to 11

**Done**
- Designed the load on paper first: rules for every case, then the tool and the hand-off.
- Built etl/registry.py, load_log.py, load_csv.py, load_xlsx.py with tests, and notebook d2_load with a job.
- Loaded 15 files into 14 raw tables: 3,581,451 rows. A re-run skipped 15 and loaded 0.
- Built the checks in run_all.py (drift, orphan, registered-has-loaded-row, loaded-rows-positive), broke each once, and got 34 of 34 passed on the job run.
- Cleaned the learn catalog: 39 tables and 13 volume items.

**Learned**
- The registry decides, and the log only records. Content (the hash) is the identity, the path is only where I saw it.
- ACID applies to one commit, not to the whole pipeline. That is why I need a crash table and checks for the gaps between write, register and log.
- Raw is text so that no value can fail a cast or turn into NULL. The cost is that typing moves to stg.
- Auto Loader needs the folder as the load path. pathGlobFilter limits it to one file. An exact file path failed.
- monotonically_increasing_id on a stream needs foreachBatch.
- Errors become data: each check catches its own errors, so one broken check cannot hide the others.
- missing = expected minus actual, extra = actual minus expected, type = compare only names in both.
- Expected columns are typed separately, not read from the table. Otherwise the check would compare the table with itself.
- Break a check by changing the input, and print counts before and after to prove it changed.
- LEFT ANTI JOIN finds rows with no partner.
- A job reads the workspace Git folder, so edit a job-read file through a _new file.
- A passing check that never failed has proven nothing.

**Mistakes to remember**
- Ledger prediction counted columns instead of rows.
- Pasted a generator script into a migration.
- Retyped a long cell and dropped a space. Typed /VOlumes.
- Chunked hash prediction was wrong.
- Said "delete" for the orphan without asking what else remembers the load.
- Thought "important" means "belongs in Git".
- Pasted the unfixed test file twice, and pasted the new test file below the old one.
- Asked "do I need to understand this?" instead of saying DN.
- Break-it test had a typo and removed nothing.
- Forgot the import cell after a restart, and forgot the sys.path line (ModuleNotFoundError).
- Made up table names in CSV_TARGETS. Typed lkp_transactions_group_v2 wrong.
- Used monotonically_increasing_id on a stream without checking.
- Left <you> in a sys.path line.
- Forgot two import lines in load_xlsx.py.
- Said "3 or more rows" cannot be checked, and "all the rows" is not a number.
- Confused skipped and refused.
- Put a constant below the function that uses it as a default.
- Mixed up reading files from landing with writing rows into dld.raw.
- Counted files (15) and tables (14) as the same number, twice.
- Listed "half-loaded rows" and "different value type" as drift rules, and missed nullability.
- Asked whether to edit run_all.py directly.
- Wrote the type rule backwards, and gave a wrong reason for the unfiltered table_name query.
- Counted 4 columns for lkp_areas_v2 by carrying a number over (real 5).
- Pasted a print line into a code file.
- Several predictions missing, after the run, or with a blank reason.
- Predicted 1 row for a job that adds 34 (counted runs, not rows).
- Wrote "14 new rows, 18 passed", which contradicts itself.
- Predicted 39 tables left after a cleanup that drops all (the answer was 0).
- Gave "because the task asked" as the reason raw is text. That is authority, not engineering.
- Mixed the load log and the split-file group check into the registry decision.
- Found that decisions.md still held D2-007 and D2-008, which contradict all-STRING.

**Still open**
- Skills checklist — (closed: done). Reword and commit d2_extract and the notes — (closed 19 Nov.)

**Explain-back (D2, closed 2026-11-26)**
- Registry decides, log records: the registry is state, a hash gate that stops the same content loading twice, because raw loads append. The log is evidence only and gates nothing. If the log decided, one lost log row would duplicate or skip a load. The same bytes under a new name give the same SHA-256, so the registry skips it: the path is where I saw the content, the hash is the content.
- Order of steps: table (migrations), then load, then register, then log, with a crash-table row around every attempt. "Registered" must always imply "loaded". The dangerous gap is loaded-but-crashed-before-registering, which would duplicate the load next run, and the crash table plus its checks catch it. ACID covers one commit, not the sequence.
- Collect-then-raise: every check returns rows, failures become data through their own try/except, all rows share one run_id, the batch is written first, and main raises last. A red run still leaves the full evidence in check_run.


## D3 Dimensions, crosswalk, bridges, checks (2026-11-24)

**Done**
- Built four dimensions in dld.core (dim_area, dim_developer, dim_project, dim_building) from the v2 tables, each with a -1 and a -2 sentinel row.
- Built the area crosswalk (ladder of 5 rungs) and three name bridges. Migrations 011, 012 and 013.
- Found that name_project_bridge was missing one project (2,944 keys instead of 2,945). The code was already correct. The table had been built before the patch. A rebuild fixed it.
- Added 21 checks to run_all.py, broke each once with a TEMP VIEW, and ran the job: 55 rows, 0 failed.
- Wrote D3-001 to D3-012 in decisions.md.

**Learned**
- A fixed function does not fix a table that was built earlier. Rebuild, then count again.
- A "real row" filter must be NOT IN (-1, -2). "> 0" dropped a real project with a negative id.
- Sentinel rows point at themselves, so a naive dangling-key count is 1 too high per link. Filter the child's own key.
- A check detail is read later by someone else, so its numbers must match the notes.
- n_keys must be compared with the real count(DISTINCT key), not with itself.
- inspect.signature, inspect.getsource and dir(module) show what a module really holds.
- In a diff, red is removed and green is added.
- One break-test cell can use several TEMP VIEWS, one per check.
- A break test must really break the check. Removing the -1 parent row would not have, because the check ignores -1 and -2 by design.

**Mistakes to remember**
- Predictions after the run, or with the output pasted, again.
- Predicted 21 rows for the job run (counted new checks, not all checks). Real: 55.
- Predicted every row would fail because the break tests ran. They used TEMP VIEWS in my session, so the job never saw them.
- Gave "because we fixed it" as a reason.
- Asked to skip predictions for the TEMP VIEW tests.

**Still open**
- 16,334 buildings name a project missing from projects_v2 (cause unknown).
- 1 developer id exists in neither v1 nor v2.
- Rung 5 untested. Arabic normalisation not verified. is_free_hold not profiled.
- Skills checklist — (closed: done); patterns.md additions — (closed: folded into the cheat sheet.)

**Explain-back (D3, closed 2026-11-26)**
- Stale table vs correct code: a table is the output of the last code that wrote it. Fixing build_bridges.py did not add the missing project to name_project_bridge until the table was rebuilt. Code correct is not data correct: rebuild, then count again.
- "> 0" filter: excluding sentinels with key > 0 also dropped a real project with a negative id. The real filter is NOT IN (-1, -2): exclude exactly the two designed sentinels, nothing else.
- Sentinel inflation: the -1 and -2 rows exist in every dimension and point at themselves, so a naive dangling-key count is 1 too high per link. The sentinel is a designed row, not a fault. Filter the child's own sentinel key before counting.
- TEMP VIEW break tests: the break views live only in my session, so the job that runs after sees the real tables. The break proves the check can fail; the job proves it passes on real data.
- n_keys: a column compared with itself can never fail. Recompute the truth with count(DISTINCT key) per name from the bridge rows and compare the stored value against that.


## D4 Staging (2026-11-25)

**Done**
- Migration 014 and etl/conform.py: typed stg.transaction (1,775,942 rows), transaction_quarantine (2 rows) and term_map (2 rows).
- Added 6 check functions to run_all.py (8 rows per run), broke each once with a TEMP VIEW, and ran the job: 63 rows, 0 failed.
- Wrote D4-001 to D4-018 in decisions.md.

**Learned**
- Quarantine first, then supersede or dedupe, so a bad row cannot take a good row's place.
- Rows in = rows out + quarantined + superseded proves the counts balance, not that the right row survived.
- A build that overwrites a whole table erases rows another build added, so the order of builds matters.
- A duplicate row breaks two checks in different ways: distinct ids (1 duplicate) and the rows balance (2,951,382 against 2,951,381).
- One check function can write several rows (stg_columns writes 3), so count rows, not functions.

**Mistakes to remember**
- Ran migration 014 by hand, so the tables existed before the ledger row.
- Sent predictions after the run, and gave reasons like "as we had already checked" instead of a rule.

**Still open**
- Cause of the 346 actual_worth differences — (part closed in D5-014: split into 335 v2-only and 11 v1-only; cause still unknown). Meaning of the daily id. Idempotency test for build_stg_daily.


## D5 Fact and history (2026-11-26)

**Done**
- Migration 015 and etl/merge_fact.py: core.fact_transaction (1,775,942 rows) and core.fact_transaction_history (1,775,942 rows, all current), both with liquid clustering.
- Added 7 check functions to run_all.py (70 rows per run), broke each once with a TEMP VIEW, and ran the job: 70 rows, 0 failed.
- Ran the change path on scratch copies in learn.core (1,000 rows, 3 ids with actual_worth + 1000). History ended with 1,003 rows (1,000 current, 3 closed) and the fact with 3 changed rows. I read the rows: the same 3 ids in both tables, new worth = old worth + 1000, valid_to = _last_changed_at.
- Gave merge_history and merge_fact table-name parameters with the real tables as defaults, so the test could not touch dld.
- Wrote D5-001 to D5-010 in decisions.md.

**Learned**
- A hash compares versions of one row. It is not a key: 1,689,744 distinct hashes for 1,775,942 rows.
- Columns that repeat an id (names, labels) stay out of the hash, so a rename does not restate thousands of rows.
- SCD2 in two statements: MERGE closes the current row when the hash differs, INSERT adds a current row for every id with no current row.
- An empty MERGE and an empty INSERT both write a commit to the table history.
- The bridge column n_keys counts a name across all areas, so the fact join groups by name and area instead.
- The ledger counts migration files, not tables.
- Liquid clustering: CLUSTER BY on the columns the main query filters by. Never mixed with PARTITIONED BY or ZORDER.
- A break test must plant a fault the check can see. history_flag_agrees passed its first break test because no closed rows existed to copy.
- Counts balancing does not prove the right rows changed. Read the rows.

**Mistakes to remember**
- Remembered 13 ledger rows as the "before" count (it was the count after).
- A prediction sent together with the output, with a reason about why I drop the tables and not about the result.

**Still open**
- Reconcile check against raw.sale_index_v2. (closed later in D5: check_reconcile.py, one run 73 rows, 0 failed.)
- Same deal under a daily id and a bulk id: detected, not fixed.
- 12,141 rows with a project name found only in another area get -1. (closed 30 Nov: re-measured with my own query — exactly 12,141 ids, the name exists in the bridge only under other areas, so the name+area join gives -1 by design, not an error.)
- Explain-back: SCD1 vs SCD2, names out of the hash, liquid clustering vs partitioning, averaging medians, hash vs key, empty MERGE commit. (closed in the D5 explain-back below.)

**Explain-back (D5)**
- SCD1 vs SCD2: SCD1 overwrites and the old value is gone. SCD2 closes the old row and adds a current one, so I can ask what a value was before a change. fact_transaction is SCD1-like (overwritten, with _last_changed_at) and fact_transaction_history is SCD2.
- Names out of the hash: names are display text and area_id is the fact. A hashed rename would close and reopen history rows for deals that did not change, and history does not even hold the names. The cost is that a change only in an unhashed column never reaches the fact.
- Hash vs key: 1,775,942 ids and 1,689,744 distinct hashes, so 86,198 rows share a hash with another row. They are different deals that look the same on the 19 hashed columns, not duplicates and not collisions. The id is the key, the hash only answers "did this id change".
- Clustering: fact by (instance_date, area_id) for the mart, history by (transaction_id) for the close step. The cost is that the fact MERGE on transaction_id skips files less well. CLUSTER BY is not mixed with PARTITIONED BY or ZORDER because the docs make them incompatible. Not verified: how well the tables are clustered on disk (OPTIMIZE comes later).
- Empty MERGE: it still writes a version, which shows only that a statement ran. Zero metrics look the same on a healthy no-change day and on an empty source. If stg were empty, nothing would be deleted (no NOT MATCHED BY SOURCE) and fact_rows_match_stg would fail. Reasoned from the code, not tested.

**Reconcile check (D5 continued)**

**Done**
- Built checks/check_reconcile.py: three median lines (flat, villa_a, villa_b) compared with raw.sale_index_v2, 159 months each. Mean absolute gaps 13.4%, 23.4% and 11.9%.
- Checked one month by an independent query (flat, 2018-09: 1,530 sales rows, median 715,000, index 1,084,357, gap -34.06%), and broke the check once with prices multiplied by 10 (flat mean gap 13.4% to 802.5%).
- Added the check to run_all.py through a _new file: 73 rows per run, 0 failed.
- Split the dates before 2000: 4 impossible years (all v2) and 5,759 old but plausible dates.

**Learned**
- An exact median can be cheap enough: 247 months in 1.9 seconds, so percentile_approx is not needed. Measure before choosing the approximate function.
- A median is never averaged. Compute it at the grain shown.
- A check can record a measurement and still pass. Then a fault only shows in the detail, so the break test has to read the detail, not passed.
- A break test for a gap formula: multiply the input by 10 and deduce the new gap by hand (a ratio of 0.66 becomes 6.6, a gap of +560%).
- A check that returns a list is added with extend. append would nest the list.
- A check module must not import run_all.py, otherwise run_all.py importing it makes a circle.
- Two counts that look like a mismatch can answer two questions: "before 2000" is not the same as "impossible years 1416 to 1422". Split the count before editing a note.
- An answer about our own tables describes our tables only. It cannot tell what DLD's index means.
 - A check reproduced by a different query is stronger evidence: the own-query check used a date range and a separate index read, so a shared filter mistake could not hide.

**Mistakes to remember**
- Predicted the healthy case for a break test that multiplied prices by 10 (said the mean gap would stay about the same).
- Gave "that is how we designed it" as the whole reason, without saying why passed does not depend on the gap.

**Still open**
- The 5,539 difference between 1,361,332 sales and the brief's 1,355,793: cause unknown. (closed in the D5 close-out: split by source — 5,541 v1-only and 18 daily, minus the 20 raw gap.)
- 5,759 dates from 1966 to 1999: kept, not investigated.
- Whether the index columns are a total price in AED: not verified.

## D5 close-out: count differences and documented limits
- **Built:** grouped the fact's Sales by source and compared raw v2 counts with the brief (D5-017). Recorded the dim_building limit (D5-018) and the profiling-cell deviation (D2-027).
- **What broke:** the fact held 5,539 more sales than the brief and I had no split. Raw v2 itself is 20 sales below the brief, and the brief's own reg_type pair sums 27 above its row count.
- **Why:** the fact is v2 plus v1-only plus daily rows. By source the extra sales are 5,541 (v1-only) and 18 (daily), 5,559 in total. 5,559 minus the 20 raw gap gives 5,539.
- **Learned:** a total can hide two separate differences, so split a difference by source and check that each part adds up. A limit I accept is written down with its reason and its next step.

## 2026-11-26–27 — D9 Steps 1–4: mart design and build
**Done**
- Migration 016 (mart objects), 017 (sale view with has_project), 018 (property_sub_type_en into the grain + price_percentiles_dubai_monthly).
- Built dim_date (18,864 rows, 1975-01-01 to 2026-08-24, one row per day), mart.sale (1,361,332 sales rows), price_monthly (50,956), price_percentiles_monthly (50,959), price_percentiles_dubai_monthly (2,736), market_monthly (50,959).

**Learned**
- The Dubai-wide percentiles are computed from the sale rows at the month x type x sub-type grain, never from the area medians. Rule 9 in practice again.
- instance_date is a processing stamp: Saturday almost never appears (1 stamp ever) and Sunday twice. Pre-2022 Fridays are sparse (10,729 against 160k–340k on other days — the old UAE Fri–Sat weekend), and Fridays from 2022 look like any weekday (124,130).
- price_monthly is 50,956 and the percentile tables 50,959: the 3 missing cells each have 1 sale and none priced: 459 (2019-04, Building/Building) and 482, 506 (both 2026-08, Building/Villa).
- coalesce(property_sub_type_en, '(not stated)') became part of the grain: 203,250 NULL sub-types, 31,115 '(not stated)' rows in price_monthly, 25 unpriced sales of 1,361,332.
- The GROUP BY repeats the expressions in both the scratch cell and the sql/mart file, with {MONTH} and {SUB_TYPE} Python constants substituted by str.replace. A live test showed GROUP BY on an alias resolves to the alias — the feared shadowing did not happen here.
- A totals check is strongest when both sides come from different tables: market_monthly's sum(sales_count) = 1,361,332 and sum(total_value) = 3,747,613,419,672.00, both re-verified live on 30 Nov.

## 2026-11-27 — D9 Step 5: build_mart
**Done**
- etl/build_mart.py: 5 INSERT OVERWRITE files in sql/mart/, fixed-order TABLES dict, two helpers, main(spark, repo); counts after each write; 5 refresh_log rows per run (10 rows after 2 runs).
- Seven mart checks added to run_all.py; run_checks last result 89 rows, 89 passed, 0 failed.

**Learned**
- A fully derived mart needs no MERGE: INSERT OVERWRITE cannot leave duplicates or a half-written table.
- refresh_log is append-only with one run_id per run — the mart equivalent of check_run.
- A break test must target each side of a check: the value side of mart_totals_match_sale is still unproven by its break test alone.

## 2026-11-27 — D9 Step 6: dashboard
**Done**
- Built dld_mart_dashboard by hand: 3 charts on price_percentiles_dubai_monthly and market_monthly only; widget 3 skipped.

**Learned**
- The percentile chart shows total AED price, not sqft price, because the sqft prices come only from the 1,361,307 priced sales and the thin groups make them noisy. 
- Unit / Flat is the safe percentile group, Villa / Villa thin, the rest too thin. Thin-cell counts, check level.

## 2026-11-29–30 — D9 Step 7: grants, mask, filter
**Done**
- Group dld_reader by hand (Consumer On, Databricks SQL On, Workspace Off, Admin Off), migrations 019–021, checks mart_reader_grants and mart_reader_controls, both broken once.
- The first row filter (019) hid nothing; 020 added the working one. Fix forward, second time after 006.

**Learned**
- information_schema.row_filters and column_masks list the controls attached to a table — that is how a check can pin them.
- The owner is NOT exempt from row filters and column masks. I saw the filtered view myself.
- SHOW GRANTS returns ActionType / ObjectType / ObjectKey — grants are provable without a second user, but only to that extent.
- A column mask opens with UNMASKED granted; price_percentiles_dubai_monthly has that grant, a known gap.
- Schema-level SELECT would have exposed mart.sale too, so grants went table by table.

## 2026-11-30 — D9 Step 8: OPTIMIZE, VACUUM, alert
**Done**
- Manual OPTIMIZE on core.fact_transaction: no-op (0 added, 0 removed, both files already in the 16–64 MB range, no commit written).
- VACUUM RETAIN 168 HOURS DRY RUN: 0 files on fact_transaction and market_monthly. No real VACUUM ever run.
- DESCRIBE DETAIL on core.fact_transaction: 2 files, 96,288,283 bytes (~96 MB).
- Built d9_freshness_alert: days_old > 7, FIRST_ROW, notify Once, no recipient, daily 08:00 IST.

**Learned**
- OPTIMIZE plans nothing when every file is already inside the target range — and a no-op writes no commit.
- DRY RUN is the safe form of VACUUM; all our files are under 168 hours old, so nothing qualifies.
- OPTIMIZE and VACUUM act on files, not table definitions, so they are not migrations. Predictive Optimization (metastore ENABLE) owns maintenance — it ran OPTIMIZE and COMPUTE STATS on fact_transaction on 26–27 Nov and skipped the mart tables.
- An alert's condition has sides to test too: the red state (98 > 7, "No notifications were sent") and the quiet state (threshold 120, OK).

## 2026-11-30 — D9 cleanup
**Done**
- Dropped learn.probe_d9 (CASCADE, with price_percentiles_probe), verified gone by SHOW SCHEMAS. learn.raw was already empty — the d2_excel practice tables were cleaned earlier.
- Kept learn.core (21 Topic 5/8 practice tables) and the learn.raw volumes: they are my certification study material.

**Learned**
- Inventory first, drop second: SHOW SCHEMAS / SHOW TABLES / information_schema.volumes before any DROP, and stop at anything unexpected.

## 2026-11-30 — D9: dashboard extended

**Done**
- Extended dld_mart_dashboard from 3 charts to 4 pages and 10 widgets: the percentiles line, sales and value bars, two KPI counters, a sales-mix stacked area, top 10 areas by count and by value, a median-sqft line (top 4 segments) and an off-plan share line.
- Every dataset takes its window from a full-month cutoff built on dim_date, and the notes now record the true table list (dim_date, market_monthly, price_percentiles_dubai_monthly, mart.sale, core.dim_area) in D9-011.
- Recorded the mart-only deviation (core.dim_area in the top 10 charts) and the reader consequence: the reader grants cover three tables only, so the whole dashboard fails for a reader — known gap, not fixed.
- Verified the widgets' numbers with my own query: last full month 2026-07; the 12-month KPIs are 196,202 transactions and 613,314,407,748 AED; the top 4 segments are Unit / Flat, Villa / Villa, Unit / Office, Unit / Hotel Apartment.

**Learned**
- A percent-stacked area shows share over time with no extra table: the mix chart needs only market_monthly.
- An off-plan proxy is a question answered by one column: has_project (migration 017) gives the share of sales linked to a project without a new fact.
- The full-month cutoff is a query in its own right: generate the dates from the newest stamp to the month end; if a weekday is missing, the month is not full yet.
- A median in a chart still follows the grain rule: the sqft chart computes percentile_cont at the month-and-segment grain, never an average of medians.
- Four lines on one chart were unreadable; small multiples (facet by segment) fixed it. The chart type is a readability decision, not only a style one.
- The new pages read no masked column: p50_price stays out of every dataset, so no chart needs the mask exception.
- The reader view of a dashboard is decided by the grants, not by the charts: the cutoff reads dim_date, so a reader with three table grants sees none of it.



**Still open (D9)**
- The alert's first scheduled 08:00 IST run — read the evaluation history on 1 Dec, then decide pause or delete.
- The carried not-verified list from decisions.md D9-008/D9-009/D9-010 — (part closed 30 Nov: the deletedFileRetentionDuration default is verified).
- Cheat sheet update — (closed 30 Nov).
- Optional README, mentor message, final post.