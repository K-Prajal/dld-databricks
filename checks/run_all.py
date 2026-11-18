import uuid
from datetime import datetime
from etl.migrate import list_migrations, get_applied, verify_applied

# Expected objects and columns
EXPECTED_SCHEMAS = ["raw", "stg", "core", "mart", "meta"]
EXPECTED_VOLUMES = ["landing", "checkpoints"]
EXPECTED_COLUMNS = {
    "run_id": "string", "checked_at": "timestamp", "check_name": "string",
    "target": "string", "passed": "boolean", "detail": "string",
}

# Shared helper: a check that cannot run becomes a failed result
def could_not_run(check_name, target, error):
    return {
        "check_name": check_name,
        "target": target,
        "passed": False,
        "detail": f"check could not run: {type(error).__name__}: {error}",
    }

def check_schemas(spark):
    try:
        rows = spark.sql("SHOW SCHEMAS IN dld").collect()
        found = {r[0] for r in rows}
        missing = set(EXPECTED_SCHEMAS) - found
        return {
            "check_name": "schemas_exist",
            "target": "dld",
            "passed": not missing,
            "detail": None if not missing else f"missing: {sorted(missing)}",
        }
    except Exception as e:
        return could_not_run("schemas_exist", "dld", e)

def check_volumes(spark):
    try:
        rows = spark.sql("SHOW VOLUMES IN dld.raw").collect()
        found = {r["volume_name"] for r in rows}
        missing = set(EXPECTED_VOLUMES) - found
        return {
            "check_name": "volumes_exist",
            "target": "dld.raw",
            "passed": not missing,
            "detail": None if not missing else f"missing: {sorted(missing)}",
        }
    except Exception as e:
        return could_not_run("volumes_exist", "dld.raw", e)

def check_ledger(spark, sql_dir):
    target = "dld.meta.schema_migration"
    try:
        verify_applied(list_migrations(sql_dir), get_applied(spark))
        return {"check_name": "ledger_verified", "target": target,
                "passed": True, "detail": None}
    except RuntimeError as e:
        return {"check_name": "ledger_verified", "target": target,
                "passed": False, "detail": str(e)}
    except Exception as e:
        return could_not_run("ledger_verified", target, e)

def check_drift(spark):
    try:
        rows = spark.sql("DESCRIBE TABLE dld.meta.check_run").collect()
        real = {r["col_name"]: r["data_type"] for r in rows}
        missing = set(EXPECTED_COLUMNS) - set(real)
        extra = set(real) - set(EXPECTED_COLUMNS)
        wrong = {k for k in EXPECTED_COLUMNS if k in real and EXPECTED_COLUMNS[k] != real[k]}
        passed = not missing and not extra and not wrong
        detail = None if passed else f"missing: {sorted(missing)}\nextra: {sorted(extra)}\nwrong: {sorted(wrong)}"
        return {"check_name": "check_run_schema", "target": "dld.meta.check_run",
                "passed": passed, "detail": detail}
    except Exception as e:
        return could_not_run("check_run_schema", "dld.meta.check_run", e)

# Run all checks, record everything, then fail (Rule 4)
def main(spark, sql_dir):
    run_id = str(uuid.uuid4())
    now = datetime.now()
    results = [check_schemas(spark), check_volumes(spark),
               check_ledger(spark, sql_dir), check_drift(spark)]
    rows = [(run_id, now, r["check_name"], r["target"], r["passed"], r["detail"])
            for r in results]
    schema = "run_id string, checked_at timestamp, check_name string, target string, passed boolean, detail string"
    df = spark.createDataFrame(rows, schema)
    df.write.mode("append").saveAsTable("dld.meta.check_run")
    failed = [r["check_name"] for r in results if not r["passed"]]
    if failed:
        raise RuntimeError(f"Checks failed: {failed}")