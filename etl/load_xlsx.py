import os
import re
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


# Runs one whole Excel pass, logs every outcome, returns the failures (the caller fails at the end)
def run_xlsx_load(spark, root, run_id, targets=XLSX_TARGETS):
    failures = []
    memo = {}

    def hash_of(p):
        if p not in memo:
            memo[p] = file_sha256(root + "/" + p)
        return memo[p]

    plan = plan_xlsx(list_xlsx_files(root), hash_of, get_registry(spark), targets)

    # skipped and refused go to the log at once (decision 26)
    to_load = []
    for p, (action, reason) in plan.items():
        table = targets.get(p, "unknown")
        if action == "skip":
            log_outcome(spark, run_id, p, table, "skipped", 0, reason)
        elif action == "refuse":
            log_outcome(spark, run_id, p, table, "refused", 0, reason)
            failures.append((p, reason))
        else:
            to_load.append(p)

    # one file at a time: load, count, register, then log
    for p in to_load:
        table = targets[p]
        try:
            n = load_xlsx_file(spark, root, p, table, hash_of(p))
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