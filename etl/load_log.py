# Constants: real log table and the three allowed statuses
LOAD_LOG_TABLE = "dld.meta.load_log"
STATUSES = ("loaded", "skipped", "refused")


# Appends one row to the load log, rejects a bad status or a non-zero row count on a file that was not loaded
def log_outcome(spark, run_id, relative_path, target_table, status, rows_loaded, detail=None, table=LOAD_LOG_TABLE):
    if status not in STATUSES:
        raise ValueError("Bad status: " + str(status))
    if status != "loaded" and rows_loaded != 0:
        raise ValueError("rows_loaded must be 0 for " + status)
    spark.sql(
        f"INSERT INTO {table} "
        "(run_id, file_name, target_table, status, rows_loaded, logged_at, detail) "
        "VALUES (:r, :f, :t, :s, :n, current_timestamp(), :d)",
        args={"r": run_id, "f": relative_path, "t": target_table, "s": status, "n": rows_loaded, "d": detail},
    )