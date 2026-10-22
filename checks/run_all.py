import uuid
from datetime import datetime
from etl.migrate import list_migrations, get_applied, verify_applied

EXPECTED_SCHEMAS = ["raw", "stg", "core", "mart", "meta"]
EXPECTED_VOLUMES = ["landing", "checkpoints"]   # both live in dld.raw
EXPECTED_COLUMNS = {                            # DESCRIBE TABLE shows lowercase types
    "run_id": "string", "checked_at": "timestamp", "check_name": "string",
    "target": "string", "passed": "boolean", "detail": "string",
}

def check_schemas(spark):
    rows = spark.sql("SHOW SCHEMAS IN dld").collect()
    found = {r[0] for r in rows}
    missing = set(EXPECTED_SCHEMAS) - found
    return {
        "check_name": "schemas_exist",
        "target": "dld",
        "passed": not missing,                      
        "detail": None if not missing else f"missing: {sorted(missing)}",
    }

def check_volumes(spark):
    rows = spark.sql("SHOW VOLUMES IN dld.raw").collect()
    found = {r["volume_name"] for r in rows}         
    missing = set(EXPECTED_VOLUMES) - found
    return {
        "check_name": "volumes_exist",
        "target": "dld.raw",
        "passed": not missing,                   
        "detail": None if not missing else f"missing: {sorted(missing)}",
    }

def check_ledger(spark, sql_dir):
    try:
        verify_applied(list_migrations(sql_dir), get_applied(spark))
        passed, detail = True, None           #  the verdict if no error was raised
    except RuntimeError as e:            # which error class do the migrate functions raise?
        passed, detail = False, str(e)
    return {
        "check_name": "ledger_verified",
        "target": "dld.meta.schema_migration",
        "passed": passed,
        "detail": detail,
    }

def check_drift(spark):
    rows = spark.sql("DESCRIBE TABLE dld.meta.check_run").collect()
    real = {r["col_name"]: r["data_type"] for r in rows}
    missing = set(EXPECTED_COLUMNS) - set(real)
    extra = set(real) - set(EXPECTED_COLUMNS)
    wrong = {k for k in EXPECTED_COLUMNS if k in real and EXPECTED_COLUMNS[k] != real[k]}
    passed = not missing and not extra and not wrong
    detail = None if passed else f"missing: {sorted(missing)}\nextra: {sorted(extra)}\nwrong: {sorted(wrong)}"
    return {"check_name": "check_run_schema", "target": "dld.meta.check_run",
            "passed": passed, "detail": detail}
    
def main(spark, sql_dir):
    run_id = str(uuid.uuid4())                    
    now = datetime.now()                     #the current time, taken once
    results = [check_schemas(spark), check_volumes(spark),
               check_ledger(spark, sql_dir), check_drift(spark)]
    rows = [(run_id, now, r["check_name"], r["target"], r["passed"], r["detail"])
            for r in results]
    schema = "run_id string, checked_at timestamp, check_name string, target string, passed boolean, detail string"
    df = spark.createDataFrame(rows, schema)
    df.write.mode('append').saveAsTable("dld.meta.check_run")   
    failed = [r["check_name"] for r in results if not r["passed"]]    
    if failed:
        raise RuntimeError(f"Checks failed: {failed}")


















