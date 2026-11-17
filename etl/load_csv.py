import os
from etl.registry import (
    file_sha256, get_registry, decide, register_file, check_groups, EXPECTED_PARTS,
)
from etl.load_log import log_outcome

# Constants: relative path to three-part table name (decision 23)
CSV_TARGETS = {
    "extract-1/Buildings.csv": "dld.raw.buildings_v1",
    "extract-1/Developers.csv": "dld.raw.developers_v1",
    "extract-1/Projects.csv": "dld.raw.projects_v1",
    "extract-1/dld_transactions-open.csv": "dld.raw.transactions_v1",
    "extract-2/transactions_2026-08-21_18-30-31_0001.csv": "dld.raw.transactions_v2",
    "extract-2/transactions_2026-08-21_18-30-31_0002.csv": "dld.raw.transactions_v2",
    "landing/transactions-2026-08-24.csv": "dld.raw.transactions_daily",
}


# Lists every .csv under the root as relative paths
def list_csv_files(root):
    found = []
    for folder, _, names in os.walk(root):
        for n in names:
            if n.endswith(".csv"):
                found.append(os.path.relpath(os.path.join(folder, n), root))
    return sorted(found)


# Plans one action per file, hashing only files that pass the name checks
def plan_files(relative_paths, hash_of, registry, targets, expected_parts=EXPECTED_PARTS):
    plan = {}
    known = []
    for p in relative_paths:
        if p in targets:
            known.append(p)
        else:
            plan[p] = ("refuse", "file not in CSV_TARGETS")
    group_refused = check_groups(known, expected_parts)
    for p in known:
        if p in group_refused:
            plan[p] = ("refuse", group_refused[p])
        else:
            plan[p] = decide(p, hash_of(p), registry)
    return plan


# Builds the file-name filter: the exact name, or a brace list for several files
def build_glob(relative_paths):
    names = sorted(os.path.basename(p) for p in relative_paths)
    return names[0] if len(names) == 1 else "{" + ",".join(names) + "}"


# Appends the planned files of one table with lineage columns, returns {full path: row count}
def load_csv_file(spark, root, relative_paths, glob, checkpoint, table):
    from pyspark.sql import functions as F
    hashes = {}
    for rel in relative_paths:
        hashes[root + "/" + rel] = file_sha256(root + "/" + rel)

    orphans = spark.table(table).where(F.col("_file_id").isin(list(hashes.values()))).count()
    if orphans > 0:
        raise RuntimeError(f"orphan rows in {table}: {orphans}")

    folder = root + "/" + relative_paths[0].rsplit("/", 1)[0]

    def write_batch(batch_df, batch_id):
        id_map = F.create_map(*[x for p, h in hashes.items() for x in (F.lit(p), F.lit(h))])
        out = (batch_df
            .withColumn("_file_id", id_map[F.col("_src_path")])
            .withColumn("_row_num", F.monotonically_increasing_id())
            .withColumn("_ingested_at", F.current_timestamp())
            .drop("_rescued_data", "_src_path"))
        out.write.mode("append").saveAsTable(table)

    df = (spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("header", "true")
        .option("pathGlobFilter", glob)
        .option("cloudFiles.schemaLocation", checkpoint + "/schema")
        .load(folder)
        .select("*", F.col("_metadata.file_path").alias("_src_path")))

    q = (df.writeStream
        .foreachBatch(write_batch)
        .option("checkpointLocation", checkpoint + "/checkpoint")
        .trigger(availableNow=True)
        .start())
    q.awaitTermination()

    counts = {}
    for p, h in hashes.items():
        counts[p] = spark.table(table).where(F.col("_file_id") == h).count()
    return counts


# Runs one whole CSV pass, logs every outcome, returns the list of failures (the caller fails at the end)
def run_csv_load(spark, root, run_id, checkpoint_root, targets=CSV_TARGETS):
    failures = []
    memo = {}

    def hash_of(p):
        if p not in memo:
            memo[p] = file_sha256(root + "/" + p)
        return memo[p]

    plan = plan_files(list_csv_files(root), hash_of, get_registry(spark), targets)

    # skipped and refused go to the log at once (decision 26)
    to_load = {}
    for p, (action, reason) in plan.items():
        table = targets.get(p, "unknown")
        if action == "skip":
            log_outcome(spark, run_id, p, table, "skipped", 0, reason)
        elif action == "refuse":
            log_outcome(spark, run_id, p, table, "refused", 0, reason)
            failures.append((p, reason))
        else:
            to_load.setdefault(table, []).append(p)

    # one stream per table (decision 27)
    for table, paths in to_load.items():
        ckpt = checkpoint_root.rstrip("/") + "/" + table.split(".")[-1]
        try:
            counts = load_csv_file(spark, root, paths, build_glob(paths), ckpt, table)
        except Exception as e:
            for p in paths:
                log_outcome(spark, run_id, p, table, "refused", 0, "load failed: " + str(e)[:300])
                failures.append((p, str(e)[:300]))
            continue
        for p in paths:
            n = counts[root + "/" + p]
            if n == 0:
                reason = "0 rows after load"
                log_outcome(spark, run_id, p, table, "refused", 0, reason)
                failures.append((p, reason))
            else:
                register_file(spark, p, hash_of(p))
                log_outcome(spark, run_id, p, table, "loaded", n)
    return failures