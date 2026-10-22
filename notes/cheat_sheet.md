# Patterns I reuse (D1)

Look things up here freely. Drilling them from memory is the goal, not guessing.

## SQL
**1. Insert one row (explicit column list)**
```sql
INSERT INTO dld.meta.schema_migration (file_name, file_hash, applied_at)
VALUES ('001_x.sql', 'abc', current_timestamp());
```
Remember: column list always, strings in single quotes.

**2. Delete safely: preview first, then delete with the same WHERE**
```sql
SELECT * FROM t WHERE col = 'x';
DELETE FROM t WHERE col = 'x';
```
Remember: no WHERE deletes every row.

**3. Create a table with rules**
```sql
CREATE TABLE IF NOT EXISTS dld.meta.schema_migration (
    file_name  STRING    NOT NULL,
    file_hash  STRING    NOT NULL,
    applied_at TIMESTAMP NOT NULL
);
```

**4. History and time travel**
```sql
DESCRIBE HISTORY t;        -- one row per version (times are UTC)
DESCRIBE EXTENDED t;       -- shows Type: MANAGED or EXTERNAL
SELECT * FROM t VERSION AS OF 3;
DROP TABLE t;              -- managed: files go too. External: files stay.
```

## PySpark
**5. Run SQL from Python**
```python
df = spark.sql("SELECT * FROM t")      # returns a DataFrame, lazy
df.show()                               # action: runs it
rows = df.collect()                     # list of Row objects (tiny tables only)
```

**6. Named parameters (values only, never table names)**
```python
spark.sql("SELECT * FROM t WHERE c = :name", args={"name": "004_meta.sql"})
```
Remember: the dictionary KEY is the placeholder name, the VALUE is the data.

**7. Build a small DataFrame**
```python
df = spark.createDataFrame([("a", "h1")], "file_name STRING, file_hash STRING")
```
```python
from pyspark.sql.types import StructType, StructField, StringType
schema = StructType([StructField("file_name", StringType(), False)])  # name, type, nullable
```

**8. Temp view and write**
```python
df.createOrReplaceTempView("tmp_name")
df.write.mode("append").saveAsTable("dld.raw.some_table")
```
Modes: errorifexists (default), append, overwrite, ignore.

## Python
**9. Hash a file's raw bytes**
```python
import hashlib
from pathlib import Path
digest = hashlib.sha256(Path(p).read_bytes()).hexdigest()   # 64 hex chars
```

**10. List files in order**
```python
sorted(Path(folder).glob("*.sql"))      # Path objects; .name is the file name
```

**11. Stop loudly**
```python
if a != b:
    raise RuntimeError("what went wrong")
```

**12. Comprehensions**
```python
names = {p.name for p in files}                                  # set
d = {row["file_name"]: row["file_hash"] for row in rows}         # dict
```

**13. Import my module from a notebook, and reload after editing**
```python
import sys; sys.path.append("/Workspace/Users/<me>/dld-databricks")
import importlib, etl.migrate; importlib.reload(etl.migrate)
from etl.migrate import main
```

## pytest
**14. A test file header and basic tests**
```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest
from etl.migrate import check_migration

def test_something_clear():
    assert result == expected

def test_error_is_raised():
    with pytest.raises(RuntimeError):
        function_that_should_fail()

def test_with_temp_folder(tmp_path):      # tmp_path = fresh empty folder
    f = tmp_path / "a.sql"
    f.write_text("CREATE SCHEMA a;")
```

## Files I create
`.gitattributes` contains: `*.sql text eol=lf`

## Mistakes I actually made (read these twice)
- Typed `not in` instead of `in`, which switched off every check.
- Put `return` inside a loop, which stopped after the first item.
- Wrote a path or a variable name inside quotes, so it was treated as text.
- Passed the column name instead of the value as a parameter.
- Forgot `.show()` on `spark.sql(...)`, so nothing ran.
- Named a variable `set`, which hides Python's built-in.
- Test had its own copy of the function, so it never tested the real code.
- Expected `;` in split results, but the splitter removes it.
- Ran test SQL on the real ledger table.

## Daily recall drill (10 minutes)
Pick patterns by number. Write each from memory, then check, then mark it.

| Day | Patterns | Result |
|---|---|---|
| 1 | 1, 2, 5 | |
| 2 | 6, 9, 11 | |
| 3 | 3, 12, 14 | |
| 4 | 1, 2, 5 (repeat) | |
| 5 | 7, 8, 10 | |
| 6 | 4, 13 | |
| 7 | 6, 9, 14 (repeat) | |
| 10 | Whatever I got wrong before | |

If I got one wrong, it goes back into the next day's list.