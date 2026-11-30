# Cheat sheet

Part A: what a command does. Part B: where to look when stuck. Part C: shortcuts.

## Part A: what each command does

### SQL
| Goal | Command |
|---|---|
| Insert one row | `INSERT INTO t (a, b) VALUES ('x', 'y');` |
| Delete safely | `SELECT * FROM t WHERE c = 'x';` then `DELETE FROM t WHERE c = 'x';` (no WHERE deletes all) |
| Create a table | `CREATE TABLE IF NOT EXISTS t (a STRING NOT NULL, b TIMESTAMP);` (does nothing if it exists) |
| Versions of a table | `DESCRIBE HISTORY t;` (UTC times) |
| Old data | `SELECT * FROM t VERSION AS OF 3;` |
| Managed or external | `DESCRIBE EXTENDED t;` (Type row) |
| Drop | `DROP TABLE t;` (managed: files go too. External: files stay) |
| Column names, types, nullability | `SELECT column_name, data_type, is_nullable FROM dld.information_schema.columns WHERE table_schema = 'raw' AND table_name = 'x';` |
| Rows with no partner | `SELECT ... FROM a LEFT ANTI JOIN b ON a.k = b.k` |
| List schemas, volumes | `SHOW SCHEMAS IN dld;` and `SHOW VOLUMES IN dld.raw;` |
| Count with a condition | `SELECT count_if(col = -1) FROM t;` |
| Two date formats | `coalesce(try_cast(c AS DATE), try_to_date(c, 'dd-MM-yyyy'))` |
| Column names per table in one row | `SELECT table_name, collect_list(column_name) FROM dld.information_schema.columns WHERE table_schema = 'core' GROUP BY table_name;` |
| Real rows only (not sentinels) | `WHERE key NOT IN (-1, -2)` |
| Dangling keys | `FROM child c LEFT ANTI JOIN parent p ON c.k = p.k WHERE c.k NOT IN (-1, -2)` |
| Row hash | `sha2(concat_ws('\|', coalesce(cast(c AS STRING), '<NULL>'), ...), 256)` |
| Liquid clustering | `CREATE TABLE t (...) CLUSTER BY (col1, col2);` (never with PARTITIONED BY or ZORDER) |
| Close old row (SCD2) | `MERGE INTO h USING s ON h.id = s.id AND h.is_current = true WHEN MATCHED AND h.hash <> s.hash THEN UPDATE SET valid_to = :ts, is_current = false` |
| Exact median | `percentile_cont(0.5) WITHIN GROUP (ORDER BY col)` (exact, never average medians) |
| Calendar month of a date | `trunc(date_col, 'MM')` |
| Value from the row with the largest other value | `max_by(month, abs(gap_pct))` |
| Text to number, bad text becomes NULL | `try_cast(col AS DOUBLE)` |
| Compact small files | `OPTIMIZE t;` (no-op when every file is already in the target range: 0 added, 0 removed, no commit written) |
| See what VACUUM would delete, delete nothing | `VACUUM t RETAIN 168 HOURS DRY RUN;` (168 hours = 7 days, the default; never RETAIN 0) |
| Delete files no version references | `VACUUM t RETAIN 168 HOURS;` (we never ran one) |
| File count and byte size of a table | `DESCRIBE DETAIL t;` (numFiles, sizeInBytes) |
| Who maintained a table | `DESCRIBE HISTORY t;` (look for OPTIMIZE / COMPUTE STATS versions; UTC times) |


### PySpark
| Goal | Command |
|---|---|
| Run SQL | `spark.sql("...")` returns a lazy DataFrame, `.show()` runs it |
| Small result to Python | `.collect()` (tiny tables only, never a whole table) |
| Value parameters | `spark.sql("... WHERE c = :name", args={"name": v})` (values only, never table names) |
| Small DataFrame | `spark.createDataFrame(rows, "a STRING, b INT")` |
| Temp view (session only) | `df.createOrReplaceTempView("v")` |
| Write | `df.write.mode("append").saveAsTable("c.s.t")` |
| Count rows | `spark.table("c.s.t").count()` |
| Join, anti | `a.join(b, "k", "left_anti")` |
| File of a row | `_metadata.file_path` |
| Unique number per row | `monotonically_increasing_id()` (inside foreachBatch on a stream) |

### Auto Loader (CSV)
| Piece | What it does |
|---|---|
| `spark.readStream.format("cloudFiles")` | start the stream |
| `cloudFiles.format = csv` | the file type |
| `cloudFiles.schemaLocation` | where Auto Loader keeps the schema |
| `.load(folder)` | the FOLDER, never an exact file path |
| `pathGlobFilter` | limits the folder to one file name |
| `checkpointLocation` | where it remembers processed files |
| `trigger(availableNow=True)` | process what is there, then stop |
| `foreachBatch(fn)` | run batch-only code on each micro-batch |

### COPY INTO (Excel)
| Piece | What it does |
|---|---|
| `FILEFORMAT = EXCEL` | the file type, works on serverless |
| `FORMAT_OPTIONS` | read rules for the source (`headerRows`) |
| `COPY_OPTIONS` | write rules for the target (`mergeSchema`) |
| Wrong option name | fails silently, so check the option list first |

### Table maintenance
| Piece | What it does |
|---|---|
| Predictive Optimization | runs OPTIMIZE, VACUUM and ANALYZE on Unity Catalog managed tables by itself (docs), on serverless compute billed separately |
| Where it is set | account / catalog / schema / table level; managed tables inherit the account value (docs) |
| Its VACUUM retention | `delta.deletedFileRetentionDuration`, default 7 days; not set on our tables (SHOW TBLPROPERTIES, 30 Nov), so the default applies |
| Ours | ENABLE at metastore level; it ran OPTIMIZE and COMPUTE STATS on fact_transaction on 26–27 Nov and skipped the mart tables |
| Its schedule and limits on Free Edition | not verified (docs say Premium plan or above, but ours ran on Free Edition) |

### SQL alerts
| Piece | What it does |
|---|---|
| Query | one SELECT returning one row; the watched value is a column of that row (`days_old = datediff(current_date(), max(instance_date))`) |
| Condition | that column against a static threshold (`days_old > 7`), on FIRST_ROW |
| Notify Once | notification on status change (OK to TRIGGERED and back), not every triggered run (docs, legacy alerts; ours not verified); a manual refresh does not notify |
| No recipient | possible; a run shows Triggered and "No notifications were sent" |
| Schedule | ours: daily 08:00 IST |
| Evaluation history | one row per run — manual runs confirmed, the first scheduled run is checked on 1 Dec; `system.alert.alert_evaluation_history` holds them (docs, not tried on Free Edition) |
| Test both sides | red (threshold below the real value) and quiet (threshold above it) |

### Python
| Goal | Command |
|---|---|
| Hash a file in chunks | `h = hashlib.sha256()`, loop `f.read(n)`, `h.update(chunk)`, `h.hexdigest()` |
| List files in order | `sorted(Path(folder).glob("*.sql"))` |
| Stop loudly | `raise RuntimeError("what went wrong")` |
| Set and dict comprehension | `{p.name for p in files}` and `{r["k"]: r["v"] for r in rows}` |
| Part number from a name | `re.compile(r"^(.*)_(\d{4})\.[^./]+$")` |
| Import my module | `sys.path.append("/Workspace/Users/<you>/dld-databricks")`, then import |
| Reload after editing | `importlib.reload(module)` |
| Function arguments | `inspect.signature(module.function)` |
| Source the module really holds | `inspect.getsource(module.function)` |
| Names in a module | `dir(module)` |

### pytest
```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest

def test_name(tmp_path):
    assert result == expected

def test_error():
    with pytest.raises(RuntimeError):
        function_that_fails()
```

### Check pattern (four-key dict)
```python
def check_x(spark):
    try:
        passed = not missing
        return {"check_name": "x", "target": "t", "passed": passed, "detail": None}
    except Exception as e:
        return {"check_name": "x", "target": "t", "passed": False, "detail": "could not run: " + str(e)}
```

## Part B: where to look when stuck

| Problem | Look here |
|---|---|
| "Applied" but object looks wrong | `DESCRIBE TABLE`, `information_schema.columns`, `SHOW CREATE TABLE` (DESCRIBE does not show NOT NULL) |
| Need the type or nullability of a column | `information_schema.columns` (bigint shows as LONG) |
| What changed in a table and when | `DESCRIBE HISTORY` |
| Job failed or retried | Jobs run history. Check "Launched: By retry scheduler" |
| What did the checks say | `dld.meta.check_run`, filter by run_id |
| Which file loaded, skipped or refused | `dld.meta.load_log` |
| Which files are known | `dld.meta.file_registry` |
| Which migrations ran | `dld.meta.schema_migration` |
| Rows I cannot trace to a file | orphan check, LEFT ANTI JOIN on `_file_id` |
| ModuleNotFoundError in scratch | the sys.path line after a restart |
| Edited module not used | `importlib.reload` |
| Option has no effect | wrong option name (silently ignored) |
| Secret check | compare with `==`, never print |
| Error message | read it in full, it often contains the fix |
| Unsure about Databricks behaviour | search the docs, or write "not verified" |
| Download or skip run takes minutes | expected runtime is a prediction, restart the session |
| SAS problem | read the link flags: `sp` permissions, `sr` scope, `st` and `se` validity |
| Code is correct but the table is wrong | the table was built before the patch: rebuild it, then re-measure |
| A check detail count is 1 higher than my measured number | sentinel rows point at themselves: filter the child's own key with NOT IN (-1, -2) |
| A real row is missing from a table | a "> 0" filter dropped a negative real id |
| A check passes but I do not trust it | break it once with a TEMP VIEW and confirm it fails |
| Rows in does not equal rows out | add quarantined and superseded rows, then look for a duplicate: `count(*) - count(DISTINCT key)` |
| Daily rows vanished from stg | the bulk build overwrites the table, so run bulk first and daily second |
| Did an empty MERGE write anything | `DESCRIBE HISTORY t` (an empty MERGE and an empty INSERT still add a version) |
| A break test passes when it should fail | the planted fault is invisible to the check: build it from rows the check looks at |
| Two counts look like a mismatch | check whether they answer different questions, then split the count (for example by year band) before editing a note |
| A check passes but a fault is planted | the check records a measure and does not fail on it: read its detail text |
| A check returns a list and main breaks | use results.extend, not results.append |
| Table slow or file count unknown | `DESCRIBE DETAIL t` (numFiles, sizeInBytes) |
| OPTIMIZE or VACUUM ran by itself | `DESCRIBE HISTORY t` (OPTIMIZE / COMPUTE STATS versions: Predictive Optimization owns maintenance) |
| Alert red or quiet | the alert's evaluation history |


## Part C: shortcuts and rules that save time

- Work backwards from the final table, list every case as a rule, name the tool and the hand-off, then code.
- Prediction with a reason before anything that writes.
- Break every new check once. Change the input, not a real table, and print counts before and after.
- Run all checks, record everything, then fail.
- Collect all problems, then raise once.
- Errors become data inside a check, so one failure cannot hide the others.
- One dict per object (a list), so a bad table cannot hide the others.
- Edit a job-read file through a `_new` file, test by import, then copy.
- Take object names for a cleanup from a listing, with a guard assert. Do not retype them.
- A temp view passed through a function default makes a safe fake input.
- Constants go above the functions that use them as defaults.
- Expected values are typed separately, never read from the thing they check.
- Never edit an applied migration. Fix forward.
- Never touch rows in `meta` tables.
- Three-part names in anything unattended.
- Never `collect()` or `toPandas()` a whole table.
- Never print or store the SAS. Use the secret scope.
- Only code goes to Git. Check the changed-files list before every commit.
- UTC is 5.5 hours behind IST.
- After patching a build function, rebuild the table, then count again before writing any number in notes.
- Sentinel rows (-1 unassigned, -2 not applicable) exist in every dimension. Exclude them when counting real rows.
- "Real row" means NOT IN (-1, -2), never "> 0".
- Compare a stored n_keys with the real count(DISTINCT key), not with itself.
- Several break tests can run in one cell if each uses its own TEMP VIEW.
- A check that compares with a live table fails when that table changes, which is the point.
- Quarantine before dedupe or supersede, so a bad row cannot take a good row's place.
- Counts cannot prove the right survivor won: read the surviving rows too.
- Test a merge on scratch copies by passing the table name as a parameter with the real table as the default.
- A hash is for "did it change", not for identity. The key stays transaction_id.
- A fact change path needs a test on real rows, not only end-state checks.
- A median is computed at the grain shown. Never average medians.
- A check can record a gap without failing. Read the detail, and break-test it by reading the detail.
- A check module does not import run_all.py (circular import).
- Check one month of a measure with a separate query that uses different filters.
- DRY RUN first for anything that deletes files, and never RETAIN 0.
- OPTIMIZE and VACUUM act on files, not table definitions, so they are not migrations.
- An alert's condition has two sides: test the red state and the quiet state.