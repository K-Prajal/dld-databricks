import os
import re
import zipfile
import xml.etree.ElementTree as ET
from etl.registry import file_sha256, get_registry, decide, register_file
from etl.load_log import log_outcome

# Constants: relative path to table name (decision 3, the Strict file is not here on purpose)
XLSX_TARGETS = {
    "extract-2/buildings_2026-08-21_17-25-37_0001.xlsx": "dld.raw.buildings_v2",
    "extract-2/developers_2026-08-19_17-33-00_0001.xlsx": "dld.raw.developers_v2",
    "extract-2/lkp_areas_2026-08-19_17-33-07_0001.xlsx": "dld.raw.lkp_areas_v2",
    "extract-2/lkp_transaction_groups_2026-08-19_17-33-07_0001.xlsx": "dld.raw.lkp_transaction_groups_v2",
    "extract-2/projects_2026-07-06_16-25-21_0001 (1).xlsx": "dld.raw.projects_v2",
    "extract-2/real_estate_permits_2026-08-21_17-25-23_0001.xlsx": "dld.raw.permits_v2",
    "extract-2/residential_sale_index_2026-08-01_17-26-06_0001.xlsx": "dld.raw.sale_index_v2",
}

# Constant: the Strict file, loaded by a different loader (path to table)
STRICT_TARGETS = {
    "extract-1/dld_residential_sale_index-open.xlsx": "dld.raw.sale_index_v1",
}


# Lists every .xlsx under the root as relative paths
def list_xlsx_files(root):
    found = []
    for folder, _, names in os.walk(root):
        for n in names:
            if n.endswith(".xlsx"):
                found.append(os.path.relpath(os.path.join(folder, n), root))
    return sorted(found)


# Plans one action per file, hashing only files that are in the target list
def plan_xlsx(relative_paths, hash_of, registry, targets):
    plan = {}
    for p in relative_paths:
        if p in targets:
            plan[p] = decide(p, hash_of(p), registry)
        else:
            plan[p] = ("refuse", "file not in XLSX_TARGETS")
    return plan


# Loads one Excel file into its table with lineage columns, returns the row count after the header delete
def load_xlsx_file(spark, root, rel, table, file_hash):
    from pyspark.sql import functions as F
    full = root + "/" + rel
    h = file_hash

    orphans = spark.table(table).where(F.col("_file_id") == h).count()
    if orphans > 0:
        raise RuntimeError(f"orphan rows in {table}: {orphans}")

    # header names come from the file itself and must match the table columns
    first = spark.read.format("excel").load(full).limit(1).collect()[0]
    names = [str(v).strip() for v in first]
    table_cols = [c for c in spark.table(table).columns if not c.startswith("_")]
    if sorted(names) != sorted(table_cols):
        raise RuntimeError(f"header mismatch. file only: {set(names) - set(table_cols)}, table only: {set(table_cols) - set(names)}")
    if not all(re.fullmatch(r"\w+", n) for n in names):
        raise RuntimeError("unsafe column name")

    folder, name = full.rsplit("/", 1)
    select_list = ", ".join(f"_c{i} AS {n}" for i, n in enumerate(names))
    spark.sql(f"""
        COPY INTO {table}
        FROM (SELECT {select_list},
                     '{h}' AS _file_id,
                     monotonically_increasing_id() AS _row_num,
                     current_timestamp() AS _ingested_at
              FROM '{folder}')
        FILEFORMAT = EXCEL
        FILES = ('{name}')
    """)

    # the header row came in as data, remove it by its values
    cond = " AND ".join(f"{n} <=> '{n}'" for n in names)
    spark.sql(f"DELETE FROM {table} WHERE _file_id = '{h}' AND {cond}")

    return spark.table(table).where(F.col("_file_id") == h).count()


# Runs one whole Excel pass over both target maps, logs every outcome, returns the failures
def run_xlsx_load(spark, root, run_id, targets=XLSX_TARGETS, strict_targets=STRICT_TARGETS):
    failures = []
    memo = {}
    all_targets = {**targets, **strict_targets}

    def hash_of(p):
        if p not in memo:
            memo[p] = file_sha256(root + "/" + p)
        return memo[p]

    # the loader is chosen by the path, one place only
    def load_one(p, table):
        if p in strict_targets:
            return load_strict_file(spark, root + "/" + p, table, hash_of(p))
        return load_xlsx_file(spark, root, p, table, hash_of(p))

    plan = plan_xlsx(list_xlsx_files(root), hash_of, get_registry(spark), all_targets)

    # skipped and refused go to the log at once (decision 26)
    to_load = []
    for p, (action, reason) in plan.items():
        table = all_targets.get(p, "unknown")
        if action == "skip":
            log_outcome(spark, run_id, p, table, "skipped", 0, reason)
        elif action == "refuse":
            log_outcome(spark, run_id, p, table, "refused", 0, reason)
            failures.append((p, reason))
        else:
            to_load.append(p)

    # one file at a time: load, count, register, then log
    for p in to_load:
        table = all_targets[p]
        try:
            n = load_one(p, table)
        except Exception as e:
            log_outcome(spark, run_id, p, table, "refused", 0, "load failed: " + str(e)[:300])
            failures.append((p, str(e)[:300]))
            continue
        if n == 0:
            log_outcome(spark, run_id, p, table, "refused", 0, "0 rows after load")
            failures.append((p, "0 rows after load"))
        else:
            register_file(spark, p, hash_of(p))
            log_outcome(spark, run_id, p, table, "loaded", n)
    return failures


# Constants: Strict OOXML namespace and the one sheet we read
STRICT_NS = "{http://purl.oclc.org/ooxml/spreadsheetml/main}"
STRICT_SHEET = "xl/worksheets/sheet1.xml"


# Reads the Strict file with zipfile and XML, returns (header names, data rows) as the file's own text
def read_strict_sheet(full_path):
    z = zipfile.ZipFile(full_path)
    ss = ET.fromstring(z.read("xl/sharedStrings.xml"))
    strings = ["".join(t.text or "" for t in si.iter(STRICT_NS + "t")) for si in ss.findall(STRICT_NS + "si")]
    sheet = ET.fromstring(z.read(STRICT_SHEET))
    rows = sheet.find(STRICT_NS + "sheetData").findall(STRICT_NS + "row")

    def cell_text(c):
        v = c.find(STRICT_NS + "v")
        if v is None:
            return None
        return strings[int(v.text)] if c.get("t") == "s" else v.text

    grid = []
    letters = None
    for r in rows:
        cells = r.findall(STRICT_NS + "c")
        row_letters = [re.match(r"[A-Z]+", c.get("r")).group() for c in cells]
        if letters is None:
            letters = row_letters
        if row_letters != letters:
            raise RuntimeError("cell columns differ in row " + r.get("r"))
        grid.append([cell_text(c) for c in cells])
    return grid[0], grid[1:]


# Loads the Strict file into its table, returns the row count
def load_strict_file(spark, full_path, table, file_hash):
    from pyspark.sql import functions as F
    orphans = spark.table(table).where(F.col("_file_id") == file_hash).count()
    if orphans > 0:
        raise RuntimeError(f"orphan rows in {table}: {orphans}")
    names, data = read_strict_sheet(full_path)
    table_cols = [c for c in spark.table(table).columns if not c.startswith("_")]
    if names != table_cols:
        raise RuntimeError(f"header mismatch: {set(names) ^ set(table_cols)}")
    df = spark.createDataFrame(data, ",".join(f"{n} STRING" for n in names))
    df = (df.withColumn("_file_id", F.lit(file_hash))
            .withColumn("_row_num", F.monotonically_increasing_id())
            .withColumn("_ingested_at", F.current_timestamp()))
    df.write.mode("append").saveAsTable(table)
    return spark.table(table).where(F.col("_file_id") == file_hash).count()