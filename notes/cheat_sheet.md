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