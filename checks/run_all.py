import uuid
from datetime import datetime
from etl.migrate import list_migrations, get_applied, verify_applied

# Expected objects and columns
EXPECTED_SCHEMAS = ["raw", "stg", "core", "mart", "meta"]
# Both live in dld.raw
EXPECTED_VOLUMES = ["landing", "checkpoints"]
# DESCRIBE TABLE shows lowercase types
EXPECTED_COLUMNS = {
    "run_id": "string", "checked_at": "timestamp", "check_name": "string",
    "target": "string", "passed": "boolean", "detail": "string",
}

# Constants for the raw drift check (decisions 52 to 54)
LINEAGE_TYPES = {"_file_id": "STRING", "_row_num": "LONG", "_ingested_at": "TIMESTAMP"}
NOT_NULL_COLUMNS = ["_file_id", "_ingested_at"]
RAW_DATA_COLUMNS = {
    "buildings_v1": ["property_id", "area_id", "zone_id", "area_name_ar", "area_name_en", "land_number", "land_sub_number", "building_number", "common_area", "actual_common_area", "floors", "rooms", "rooms_ar", "rooms_en", "car_parks", "built_up_area", "bld_levels", "shops", "flats", "offices", "swimming_pools", "elevators", "actual_area", "property_type_id", "property_type_ar", "property_type_en", "property_sub_type_id", "property_sub_type_ar", "property_sub_type_en", "parent_property_id", "creation_date", "parcel_id", "is_free_hold", "is_lease_hold", "is_registered", "pre_registration_number", "master_project_id", "master_project_en", "master_project_ar", "project_id", "project_name_ar", "project_name_en", "land_type_id", "land_type_ar", "land_type_en"],
    "developers_v1": ["participant_id", "developer_id", "developer_number", "developer_name_ar", "developer_name_en", "registration_date", "license_source_id", "license_source_ar", "license_source_en", "license_type_id", "license_type_ar", "license_type_en", "license_number", "license_issue_date", "license_expiry_date", "chamber_of_commerce_no", "legal_status", "legal_status_ar", "legal_status_en", "webpage", "phone", "fax"],
    "projects_v1": ["project_id", "project_number", "project_name", "developer_id", "developer_number", "developer_name", "master_developer_id", "master_developer_number", "master_developer_name", "project_start_date", "project_end_date", "project_type_id", "project_type_ar", "project_classification_id", "project_classification_ar", "escrow_agent_id", "escrow_agent_name", "project_status", "project_status_ar", "percent_completed", "completion_date", "cancellation_date", "project_description_ar", "project_description_en", "property_id", "area_id", "area_name_ar", "area_name_en", "master_project_ar", "master_project_en", "zoning_authority_id", "zoning_authority_ar", "zoning_authority_en", "no_of_lands", "no_of_buildings", "no_of_villas", "no_of_units"],
    "transactions_v1": ["transaction_id", "procedure_id", "trans_group_id", "trans_group_ar", "trans_group_en", "procedure_name_ar", "procedure_name_en", "instance_date", "property_type_id", "property_type_ar", "property_type_en", "property_sub_type_id", "property_sub_type_ar", "property_sub_type_en", "property_usage_ar", "property_usage_en", "reg_type_id", "reg_type_ar", "reg_type_en", "area_id", "area_name_ar", "area_name_en", "building_name_ar", "building_name_en", "project_number", "project_name_ar", "project_name_en", "master_project_en", "master_project_ar", "nearest_landmark_ar", "nearest_landmark_en", "nearest_metro_ar", "nearest_metro_en", "nearest_mall_ar", "nearest_mall_en", "rooms_ar", "rooms_en", "has_parking", "procedure_area", "actual_worth", "meter_sale_price", "rent_value", "meter_rent_price", "no_of_parties_role_1", "no_of_parties_role_2", "no_of_parties_role_3"],
    "transactions_v2": ["actual_worth", "area_id", "area_name_ar", "area_name_en", "building_name_ar", "building_name_en", "has_parking", "instance_date", "master_project_ar", "master_project_en", "meter_rent_price", "meter_sale_price", "nearest_landmark_ar", "nearest_landmark_en", "nearest_mall_ar", "nearest_mall_en", "nearest_metro_ar", "nearest_metro_en", "no_of_parties_role_1", "no_of_parties_role_2", "no_of_parties_role_3", "procedure_area", "procedure_id", "procedure_name_ar", "procedure_name_en", "project_name_ar", "project_name_en", "project_number", "property_sub_type_ar", "property_sub_type_en", "property_sub_type_id", "property_type_ar", "property_type_en", "property_type_id", "property_usage_ar", "property_usage_en", "reg_type_ar", "reg_type_en", "reg_type_id", "rent_value", "rooms_ar", "rooms_en", "transaction_id", "trans_group_ar", "trans_group_en", "trans_group_id", "load_timestamp"],
    "transactions_daily": ["TRANSACTION_NUMBER", "INSTANCE_DATE", "GROUP_EN", "PROCEDURE_EN", "IS_OFFPLAN_EN", "IS_FREE_HOLD_EN", "USAGE_EN", "AREA_EN", "PROP_TYPE_EN", "PROP_SB_TYPE_EN", "TRANS_VALUE", "PROCEDURE_AREA", "ACTUAL_AREA", "ROOMS_EN", "PARKING", "NEAREST_METRO_EN", "NEAREST_MALL_EN", "NEAREST_LANDMARK_EN", "TOTAL_BUYER", "TOTAL_SELLER", "MASTER_PROJECT_EN", "PROJECT_EN"],
    "buildings_v2": ["actual_area", "actual_common_area", "area_id", "area_name_ar", "area_name_en", "bld_levels", "building_number", "built_up_area", "car_parks", "common_area", "creation_date", "elevators", "flats", "floors", "is_free_hold", "is_lease_hold", "is_registered", "land_number", "land_sub_number", "land_type_ar", "land_type_en", "land_type_id", "master_project_ar", "master_project_en", "master_project_id", "offices", "parcel_id", "parent_property_id", "pre_registration_number", "project_id", "project_name_ar", "project_name_en", "property_id", "property_sub_type_ar", "property_sub_type_en", "property_sub_type_id", "property_type_ar", "property_type_en", "property_type_id", "rooms", "rooms_ar", "rooms_en", "shops", "swimming_pools", "zone_id", "load_timestamp"],
    "developers_v2": ["chamber_of_commerce_no", "developer_id", "developer_name_ar", "developer_name_en", "developer_number", "fax", "legal_status", "legal_status_ar", "legal_status_en", "license_expiry_date", "license_issue_date", "license_number", "license_source_ar", "license_source_en", "license_source_id", "license_type_ar", "license_type_en", "license_type_id", "participant_id", "phone", "registration_date", "webpage", "load_timestamp"],
    "lkp_areas_v2": ["area_id", "municipality_number", "name_ar", "name_en", "load_timestamp"],
    "lkp_transaction_groups_v2": ["group_id", "name_ar", "name_en", "load_timestamp"],
    "permits_v2": ["end_date", "exhibition_name_ar", "exhibition_name_en", "license_number", "location", "main_service_ar", "main_service_en", "parent_parmits_id", "parent_service_id", "paricipant_name_en", "participant_name_ar", "permit_number", "permits_id", "permit_status_ar", "permit_status_en", "permit_status_id", "service_ar", "service_en", "service_id", "start_date", "load_timestamp"],
    "projects_v2": ["area_id", "area_name_ar", "area_name_en", "cancellation_date", "completion_date", "developer_id", "developer_name", "developer_number", "escrow_agent_id", "escrow_agent_name", "master_developer_id", "master_developer_name", "master_developer_number", "master_project_ar", "master_project_en", "no_of_buildings", "no_of_lands", "no_of_units", "no_of_villas", "percent_completed", "project_classification_ar", "project_classification_id", "project_description_ar", "project_description_en", "project_end_date", "project_id", "project_name", "project_number", "project_start_date", "project_status", "project_status_ar", "project_type_ar", "project_type_id", "property_id", "zoning_authority_ar", "zoning_authority_en", "zoning_authority_id", "load_timestamp"],
    "sale_index_v1": ["first_date_of_month", "all_monthly_index", "all_quarterly_index", "all_yearly_index", "flat_monthly_index", "flat_quarterly_index", "flat_yearly_index", "villa_monthly_index", "villa_quarterly_index", "villa_yearly_index", "all_monthly_price_index", "all_quarterly_price_index", "all_yearly_price_index", "flat_monthly_price_index", "flat_quarterly_price_index", "flat_yearly_price_index", "villa_monthly_price_index", "villa_quarterly_price_index", "villa_yearly_price_index"],
    "sale_index_v2": ["all_monthly_index", "all_monthly_price_index", "all_quarterly_index", "all_quarterly_price_index", "all_yearly_index", "all_yearly_price_index", "first_date_of_month", "flat_monthly_index", "flat_monthly_price_index", "flat_quarterly_index", "flat_quarterly_price_index", "flat_yearly_index", "flat_yearly_price_index", "villa_monthly_index", "villa_monthly_price_index", "villa_quarterly_index", "villa_quarterly_price_index", "villa_yearly_index", "villa_yearly_price_index", "load_timestamp"],
}

# Constants for the ledger-side checks (registry and load log)
REGISTRY_TABLE = "dld.meta.file_registry"
LOG_TABLE = "dld.meta.load_log"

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

def check_raw_drift(spark):
    # One four-key dict per raw table. Only records findings, never raises.
    results = []
    for table, data_cols in RAW_DATA_COLUMNS.items():
        target = f"dld.raw.{table}"
        try:
            expected = {c: "STRING" for c in data_cols}
            expected.update(LINEAGE_TYPES)
            rows = spark.sql(
                "SELECT column_name, data_type, is_nullable "
                "FROM dld.information_schema.columns "
                f"WHERE table_schema = 'raw' AND table_name = '{table}'"
            ).collect()
            actual = {r["column_name"]: (r["data_type"], r["is_nullable"]) for r in rows}
            findings = []
            if not actual:
                findings.append("table missing")
            else:
                missing = sorted(set(expected) - set(actual))
                extra = sorted(set(actual) - set(expected))
                bad_type = sorted(n for n in expected if n in actual and expected[n] != actual[n][0])
                bad_null = sorted(n for n in NOT_NULL_COLUMNS if n in actual and actual[n][1] != "NO")
                if missing:
                    findings.append(f"missing: {missing}")
                if extra:
                    findings.append(f"extra: {extra}")
                if bad_type:
                    findings.append(f"wrong type: {bad_type}")
                if bad_null:
                    findings.append(f"not NOT NULL: {bad_null}")
            results.append({
                "check_name": "raw_drift",
                "target": target,
                "passed": len(findings) == 0,
                "detail": "ok" if not findings else "; ".join(findings),
            })
        except Exception as e:
            results.append(could_not_run("raw_drift", target, e))
    return results

def check_orphans(spark, registry=REGISTRY_TABLE):
    # One dict per raw table: rows whose _file_id is not a registered file_hash.
    results = []
    for table in RAW_DATA_COLUMNS:
        target = f"dld.raw.{table}"
        try:
            n = spark.sql(
                f"SELECT count(*) AS n FROM {target} AS t "
                f"LEFT ANTI JOIN {registry} AS r ON t._file_id = r.file_hash"
            ).first()["n"]
            results.append({
                "check_name": "orphan_rows",
                "target": target,
                "passed": n == 0,
                "detail": "ok" if n == 0 else f"{n} rows with _file_id not in registry",
            })
        except Exception as e:
            results.append(could_not_run("orphan_rows", target, e))
    return results

def check_registered_has_loaded_row(spark, registry=REGISTRY_TABLE, log=LOG_TABLE):
    # A registered file must have at least one load_log row with status loaded.
    try:
        rows = spark.sql(
            f"SELECT r.file_name FROM {registry} AS r "
            f"LEFT ANTI JOIN (SELECT DISTINCT file_name FROM {log} WHERE status = 'loaded') AS l "
            "ON r.file_name = l.file_name"
        ).collect()
        names = sorted(r["file_name"] for r in rows)
        return {
            "check_name": "registered_has_loaded_row",
            "target": registry,
            "passed": not names,
            "detail": "ok" if not names else f"registered but no loaded row: {names}",
        }
    except Exception as e:
        return could_not_run("registered_has_loaded_row", registry, e)

def check_loaded_rows_positive(spark, log=LOG_TABLE):
    # A loaded row with rows_loaded 0 or NULL is a finding (decision 29).
    try:
        rows = spark.sql(
            f"SELECT file_name FROM {log} "
            "WHERE status = 'loaded' AND (rows_loaded IS NULL OR rows_loaded <= 0)"
        ).collect()
        names = sorted(r["file_name"] for r in rows)
        return {
            "check_name": "loaded_rows_positive",
            "target": log,
            "passed": not names,
            "detail": "ok" if not names else f"loaded with 0 or NULL rows: {names}",
        }
    except Exception as e:
        return could_not_run("loaded_rows_positive", log, e)

# Run all checks, record everything, then fail (Rule 4)
def main(spark, sql_dir):
    run_id = str(uuid.uuid4())
    now = datetime.now()
    results = [check_schemas(spark), check_volumes(spark),
               check_ledger(spark, sql_dir), check_drift(spark)]
    results.extend(check_raw_drift(spark))
    results.extend(check_orphans(spark))
    results.append(check_registered_has_loaded_row(spark))
    results.append(check_loaded_rows_positive(spark))
    rows = [(run_id, now, r["check_name"], r["target"], r["passed"], r["detail"])
            for r in results]
    schema = "run_id string, checked_at timestamp, check_name string, target string, passed boolean, detail string"
    df = spark.createDataFrame(rows, schema)
    df.write.mode("append").saveAsTable("dld.meta.check_run")
    failed = [r["check_name"] for r in results if not r["passed"]]
    if failed:
        raise RuntimeError(f"Checks failed: {failed}")