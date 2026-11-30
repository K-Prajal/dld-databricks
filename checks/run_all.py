import uuid
from datetime import datetime
from etl.migrate import list_migrations, get_applied, verify_applied
from etl.conform import STG_COLUMNS, QUARANTINE_COLUMNS
from checks.check_reconcile import check_reconcile

EXPECTED_SCHEMAS = ["raw", "stg", "core", "mart", "meta"]
EXPECTED_VOLUMES = ["landing", "checkpoints"]
EXPECTED_COLUMNS = {
    "run_id": "string", "checked_at": "timestamp", "check_name": "string",
    "target": "string", "passed": "boolean", "detail": "string",
}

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

REGISTRY_TABLE = "dld.meta.file_registry"
LOG_TABLE = "dld.meta.load_log"

DIM_KEYS = {
    "dld.core.dim_area": "area_id",
    "dld.core.dim_developer": "developer_id",
    "dld.core.dim_project": "project_id",
    "dld.core.dim_building": "property_id",
}
SENTINEL_KEYS = (-1, -2)
DANGLING_LINKS = [
    ("dld.core.dim_project", "area_id", "dld.core.dim_area", "area_id"),
    ("dld.core.dim_project", "developer_id", "dld.core.dim_developer", "developer_id"),
    ("dld.core.dim_building", "project_id", "dld.core.dim_project", "project_id"),
    ("dld.core.dim_building", "area_id", "dld.core.dim_area", "area_id"),
]
CROSSWALK_TABLE = "dld.core.area_crosswalk"
DAILY_TABLE = "dld.raw.transactions_daily"
DAILY_AREA_COLUMN = "AREA_EN"
ALLOWED_RUNGS = (0, 1, 2, 3, 4, 5)
BRIDGE_KEYS = {
    "dld.core.name_area_bridge": "area_id",
    "dld.core.name_project_bridge": "project_id",
    "dld.core.developer_name_bridge": "developer_id",
}

STG_TRANSACTION_TABLE = "dld.stg.transaction"
STG_QUARANTINE_TABLE = "dld.stg.transaction_quarantine"
STG_TERM_MAP_TABLE = "dld.stg.term_map"
RAW_V1_TABLE = "dld.raw.transactions_v1"
RAW_V2_TABLE = "dld.raw.transactions_v2"
TERM_MAP_COLUMNS = ["term_type", "raw_value", "clean_value"]
STG_COLUMN_RULES = {
    STG_TRANSACTION_TABLE: list(STG_COLUMNS),
    STG_QUARANTINE_TABLE: list(QUARANTINE_COLUMNS),
    STG_TERM_MAP_TABLE: TERM_MAP_COLUMNS,
}
ALLOWED_REASON_CODES = ("key_missing", "cast_failed", "column_mismatch")

FACT_TABLE = "dld.core.fact_transaction"
FACT_HISTORY_TABLE = "dld.core.fact_transaction_history"
DIM_PROJECT_TABLE = "dld.core.dim_project"
DAILY_SOURCE = "daily"

MART_SALE_TABLE = "dld.mart.sale"
MART_DIM_DATE_TABLE = "dld.mart.dim_date"
MART_PRICE_TABLE = "dld.mart.price_monthly"
MART_PCT_AREA_TABLE = "dld.mart.price_percentiles_monthly"
MART_PCT_DUBAI_TABLE = "dld.mart.price_percentiles_dubai_monthly"
MART_MARKET_TABLE = "dld.mart.market_monthly"
MART_REFRESH_LOG_TABLE = "dld.mart.refresh_log"

MART_GRAIN_KEYS = {
    MART_DIM_DATE_TABLE: "the_date",
    MART_PRICE_TABLE: "area_id, month_start, property_type_en, property_sub_type_en",
    MART_PCT_AREA_TABLE: "area_id, month_start, property_type_en, property_sub_type_en",
    MART_PCT_DUBAI_TABLE: "month_start, property_type_en, property_sub_type_en",
    MART_MARKET_TABLE: "area_id, month_start, property_type_en, property_sub_type_en",
}
MART_PRICE_COLUMNS = {
    MART_PRICE_TABLE: "mean_sqft_price",
    MART_PCT_AREA_TABLE: "p25_price",
    MART_PCT_DUBAI_TABLE: "p25_price",
}
MART_PERCENTILE_TABLES = [MART_PCT_AREA_TABLE, MART_PCT_DUBAI_TABLE]
MART_EXPECTED_LOG_TABLES = [
    "dld.mart.dim_date",
    "dld.mart.price_monthly",
    "dld.mart.price_percentiles_monthly",
    "dld.mart.price_percentiles_dubai_monthly",
    "dld.mart.market_monthly",
]

MART_READER_GROUP = "dld_reader"
MART_READER_OBJECTS = [
    "CATALOG dld",
    "SCHEMA dld.mart",
    f"TABLE {MART_PCT_AREA_TABLE}",
    f"TABLE {MART_PCT_DUBAI_TABLE}",
    f"TABLE {MART_MARKET_TABLE}",
]
MART_READER_GRANTS = {
    ("USE CATALOG", "CATALOG", "dld"),
    ("USE SCHEMA", "SCHEMA", "dld.mart"),
    ("SELECT", "TABLE", MART_PCT_AREA_TABLE),
    ("SELECT", "TABLE", MART_PCT_DUBAI_TABLE),
    ("SELECT", "TABLE", MART_MARKET_TABLE),
}
MART_EXPECTED_FILTER = ("dld.mart.reader_labelled_filter", "property_sub_type_en")
MART_EXPECTED_MASK = ("p50_price", "dld.mart.reader_p50_mask")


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

def check_sentinel_rows(spark, dims=DIM_KEYS):
    results = []
    keys = ", ".join(str(k) for k in SENTINEL_KEYS)
    for table, key in dims.items():
        try:
            found = spark.sql(
                f"SELECT count(DISTINCT {key}) AS n FROM {table} WHERE {key} IN ({keys})"
            ).first()["n"]
            ok = found == len(SENTINEL_KEYS)
            results.append({
                "check_name": "sentinel_rows",
                "target": table,
                "passed": ok,
                "detail": "ok" if ok else f"found {found} of {len(SENTINEL_KEYS)} sentinel keys",
            })
        except Exception as e:
            results.append(could_not_run("sentinel_rows", table, e))
    return results

def check_duplicate_keys(spark, dims=DIM_KEYS):
    results = []
    for table, key in dims.items():
        try:
            row = spark.sql(
                f"SELECT count(*) AS total, count(DISTINCT {key}) AS keys FROM {table}"
            ).first()
            extra = row["total"] - row["keys"]
            results.append({
                "check_name": "duplicate_keys",
                "target": table,
                "passed": extra == 0,
                "detail": "ok" if extra == 0 else f"{extra} extra rows: {row['total']} rows, {row['keys']} keys",
            })
        except Exception as e:
            results.append(could_not_run("duplicate_keys", table, e))
    return results

def check_dangling_keys(spark, links=DANGLING_LINKS, child_keys=DIM_KEYS):
    results = []
    for child, col, parent, parent_key in links:
        target = f"{child}.{col}"
        try:
            own_key = child_keys[child]
            n = spark.sql(
                f"SELECT count(*) AS n FROM {child} AS c "
                f"LEFT ANTI JOIN {parent} AS p ON c.{col} = p.{parent_key} "
                f"WHERE c.{col} NOT IN (-1, -2)"
            ).first()["n"]
            sent = spark.sql(
                f"SELECT count_if({col} = -1) AS unassigned, count_if({col} = -2) AS not_applicable "
                f"FROM {child} WHERE {own_key} NOT IN (-1, -2)"
            ).first()
            tail = f"real rows with -1: {sent['unassigned']}, real rows with -2: {sent['not_applicable']}"
            results.append({
                "check_name": "dangling_keys",
                "target": target,
                "passed": n == 0,
                "detail": f"{n} dangling; {tail}",
            })
        except Exception as e:
            results.append(could_not_run("dangling_keys", target, e))
    return results

def check_crosswalk_no_null_area(spark, table=CROSSWALK_TABLE):
    try:
        n = spark.sql(f"SELECT count_if(area_id IS NULL) AS n FROM {table}").first()["n"]
        return {
            "check_name": "crosswalk_no_null_area",
            "target": table,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} rows with NULL area_id",
        }
    except Exception as e:
        return could_not_run("crosswalk_no_null_area", table, e)

def check_crosswalk_names_total(spark, table=CROSSWALK_TABLE, daily=DAILY_TABLE, column=DAILY_AREA_COLUMN):
    try:
        names = spark.sql(f"SELECT count(*) AS n FROM {table}").first()["n"]
        daily_names = spark.sql(f"SELECT count(DISTINCT {column}) AS n FROM {daily}").first()["n"]
        return {
            "check_name": "crosswalk_names_total",
            "target": table,
            "passed": names == daily_names,
            "detail": f"crosswalk names {names}, distinct daily names {daily_names}",
        }
    except Exception as e:
        return could_not_run("crosswalk_names_total", table, e)

def check_crosswalk_rungs(spark, table=CROSSWALK_TABLE):
    try:
        allowed = ", ".join(str(r) for r in ALLOWED_RUNGS)
        n = spark.sql(
            f"SELECT count_if(rung IS NULL OR rung NOT IN ({allowed}) "
            f"OR ((rung = 0) <> (area_id = -1))) AS n FROM {table}"
        ).first()["n"]
        return {
            "check_name": "crosswalk_rungs",
            "target": table,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} rows with a bad rung or rung 0 not matching area_id -1",
        }
    except Exception as e:
        return could_not_run("crosswalk_rungs", table, e)

def check_bridge_no_null_keys(spark, bridges=BRIDGE_KEYS):
    results = []
    for table, key in bridges.items():
        try:
            n = spark.sql(
                f"SELECT count_if(name_key IS NULL OR {key} IS NULL) AS n FROM {table}"
            ).first()["n"]
            results.append({
                "check_name": "bridge_no_null_keys",
                "target": table,
                "passed": n == 0,
                "detail": "ok" if n == 0 else f"{n} rows with NULL name_key or {key}",
            })
        except Exception as e:
            results.append(could_not_run("bridge_no_null_keys", table, e))
    return results

def check_bridge_n_keys(spark, bridges=BRIDGE_KEYS):
    results = []
    for table, key in bridges.items():
        try:
            n = spark.sql(
                f"SELECT count(*) AS n FROM ("
                f"SELECT name_key FROM {table} GROUP BY name_key "
                f"HAVING count(DISTINCT {key}) <> min(n_keys) "
                f"OR count(DISTINCT {key}) <> max(n_keys))"
            ).first()["n"]
            results.append({
                "check_name": "bridge_n_keys",
                "target": table,
                "passed": n == 0,
                "detail": "ok" if n == 0 else f"{n} names where n_keys differs from the real key count",
            })
        except Exception as e:
            results.append(could_not_run("bridge_n_keys", table, e))
    return results

def check_stg_columns(spark, rules=STG_COLUMN_RULES):
    results = []
    for table, expected in rules.items():
        try:
            actual = list(spark.table(table).columns)
            findings = []
            missing = [c for c in expected if c not in actual]
            extra = [c for c in actual if c not in expected]
            if missing:
                findings.append(f"missing: {missing}")
            if extra:
                findings.append(f"extra: {extra}")
            if not missing and not extra and actual != list(expected):
                findings.append("same columns but different order")
            results.append({
                "check_name": "stg_columns",
                "target": table,
                "passed": not findings,
                "detail": "ok" if not findings else "; ".join(findings),
            })
        except Exception as e:
            results.append(could_not_run("stg_columns", table, e))
    return results

def check_stg_key_unique(spark, table=STG_TRANSACTION_TABLE):
    try:
        row = spark.sql(
            f"SELECT count(*) AS total, count(DISTINCT transaction_id) AS keys, "
            f"count_if(transaction_id IS NULL) AS nulls FROM {table}"
        ).first()
        extra = row["total"] - row["keys"] - row["nulls"]
        passed = extra == 0 and row["nulls"] == 0
        return {
            "check_name": "stg_key_unique",
            "target": table,
            "passed": passed,
            "detail": f"rows {row['total']}, distinct ids {row['keys']}, duplicate rows {extra}, NULL ids {row['nulls']}",
        }
    except Exception as e:
        return could_not_run("stg_key_unique", table, e)

def check_stg_rows_balance(spark, stg=STG_TRANSACTION_TABLE, quarantine=STG_QUARANTINE_TABLE,
                           v1=RAW_V1_TABLE, v2=RAW_V2_TABLE, daily=DAILY_TABLE):
    try:
        raw_in = sum(
            spark.sql(f"SELECT count(*) AS n FROM {t}").first()["n"] for t in (v1, v2, daily)
        )
        stg_out = spark.sql(f"SELECT count(*) AS n FROM {stg}").first()["n"]
        quarantined = spark.sql(f"SELECT count(*) AS n FROM {quarantine}").first()["n"]
        superseded = spark.sql(
            f"SELECT count(*) AS n FROM {v1} AS a "
            f"LEFT SEMI JOIN (SELECT DISTINCT trim(transaction_id) AS id FROM {v2}) AS b "
            f"ON trim(a.transaction_id) = b.id"
        ).first()["n"]
        passed = raw_in == stg_out + quarantined + superseded
        return {
            "check_name": "stg_rows_balance",
            "target": stg,
            "passed": passed,
            "detail": f"in {raw_in}, out {stg_out}, quarantined {quarantined}, superseded {superseded}",
        }
    except Exception as e:
        return could_not_run("stg_rows_balance", stg, e)

def check_quarantine_reason_codes(spark, table=STG_QUARANTINE_TABLE, allowed=ALLOWED_REASON_CODES):
    try:
        codes = ", ".join(f"'{c}'" for c in allowed)
        n = spark.sql(
            f"SELECT count_if(reason_code IS NULL OR reason_code NOT IN ({codes})) AS n FROM {table}"
        ).first()["n"]
        return {
            "check_name": "quarantine_reason_codes",
            "target": table,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} rows with a NULL or unknown reason_code",
        }
    except Exception as e:
        return could_not_run("quarantine_reason_codes", table, e)

def check_stg_no_null_dates(spark, table=STG_TRANSACTION_TABLE):
    try:
        n = spark.sql(f"SELECT count_if(instance_date IS NULL) AS n FROM {table}").first()["n"]
        return {
            "check_name": "stg_no_null_dates",
            "target": table,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} rows with NULL instance_date",
        }
    except Exception as e:
        return could_not_run("stg_no_null_dates", table, e)

def check_stg_no_null_area(spark, table=STG_TRANSACTION_TABLE):
    try:
        n = spark.sql(f"SELECT count_if(area_id IS NULL) AS n FROM {table}").first()["n"]
        return {
            "check_name": "stg_no_null_area",
            "target": table,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} rows with NULL area_id",
        }
    except Exception as e:
        return could_not_run("stg_no_null_area", table, e)

def check_fact_key_unique(spark, table=FACT_TABLE):
    try:
        row = spark.sql(
            f"SELECT count(*) AS total, count(DISTINCT transaction_id) AS keys, "
            f"count_if(transaction_id IS NULL) AS nulls FROM {table}"
        ).first()
        extra = row["total"] - row["keys"] - row["nulls"]
        passed = extra == 0 and row["nulls"] == 0
        return {
            "check_name": "fact_key_unique",
            "target": table,
            "passed": passed,
            "detail": f"rows {row['total']}, distinct ids {row['keys']}, duplicate rows {extra}, NULL ids {row['nulls']}",
        }
    except Exception as e:
        return could_not_run("fact_key_unique", table, e)

def check_history_one_current(spark, table=FACT_HISTORY_TABLE):
    try:
        n = spark.sql(
            f"SELECT count(*) AS n FROM ("
            f"SELECT transaction_id FROM {table} GROUP BY transaction_id "
            f"HAVING count_if(is_current) <> 1)"
        ).first()["n"]
        return {
            "check_name": "history_one_current",
            "target": table,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} ids without exactly one current row",
        }
    except Exception as e:
        return could_not_run("history_one_current", table, e)

def check_history_flag_agrees(spark, table=FACT_HISTORY_TABLE):
    try:
        n = spark.sql(
            f"SELECT count_if((is_current AND valid_to IS NOT NULL) "
            f"OR (NOT is_current AND valid_to IS NULL)) AS n FROM {table}"
        ).first()["n"]
        return {
            "check_name": "history_flag_agrees",
            "target": table,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} rows where is_current and valid_to disagree",
        }
    except Exception as e:
        return could_not_run("history_flag_agrees", table, e)

def check_fact_history_hash_agree(spark, fact=FACT_TABLE, history=FACT_HISTORY_TABLE):
    try:
        n = spark.sql(
            f"SELECT count(*) AS n FROM {fact} AS f "
            f"LEFT ANTI JOIN {history} AS h "
            f"ON f.transaction_id = h.transaction_id AND h.is_current = true "
            f"AND f.record_hash = h.record_hash"
        ).first()["n"]
        return {
            "check_name": "fact_history_hash_agree",
            "target": fact,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} fact rows with no current history row of the same hash",
        }
    except Exception as e:
        return could_not_run("fact_history_hash_agree", fact, e)

def check_fact_project_sentinels(spark, fact=FACT_TABLE, dim=DIM_PROJECT_TABLE):
    try:
        row = spark.sql(
            f"SELECT count_if(f.project_id IS NULL) AS nulls, "
            f"count_if(f.project_id IS NOT NULL AND d.project_id IS NULL) AS dangling "
            f"FROM {fact} AS f LEFT JOIN {dim} AS d ON f.project_id = d.project_id"
        ).first()
        passed = row["nulls"] == 0 and row["dangling"] == 0
        return {
            "check_name": "fact_project_sentinels",
            "target": fact,
            "passed": passed,
            "detail": f"NULL project_id {row['nulls']}, project_id not in dim_project {row['dangling']}",
        }
    except Exception as e:
        return could_not_run("fact_project_sentinels", fact, e)

def check_fact_rows_match_stg(spark, fact=FACT_TABLE, stg=STG_TRANSACTION_TABLE):
    try:
        fact_rows = spark.sql(f"SELECT count(*) AS n FROM {fact}").first()["n"]
        stg_rows = spark.sql(f"SELECT count(*) AS n FROM {stg}").first()["n"]
        return {
            "check_name": "fact_rows_match_stg",
            "target": fact,
            "passed": fact_rows == stg_rows,
            "detail": f"fact rows {fact_rows}, stg rows {stg_rows}",
        }
    except Exception as e:
        return could_not_run("fact_rows_match_stg", fact, e)

def check_daily_bulk_duplicate(spark, fact=FACT_TABLE, daily_source=DAILY_SOURCE):
    try:
        n = spark.sql(
            f"SELECT count(*) AS n FROM "
            f"(SELECT area_id, procedure_area, actual_worth, instance_date FROM {fact} "
            f"WHERE source = '{daily_source}') AS d "
            f"LEFT SEMI JOIN "
            f"(SELECT area_id, procedure_area, actual_worth, instance_date FROM {fact} "
            f"WHERE source <> '{daily_source}') AS b "
            f"ON d.area_id = b.area_id AND d.procedure_area = b.procedure_area "
            f"AND d.actual_worth = b.actual_worth AND d.instance_date = b.instance_date"
        ).first()["n"]
        return {
            "check_name": "daily_bulk_duplicate",
            "target": fact,
            "passed": n == 0,
            "detail": "ok" if n == 0 else f"{n} daily rows match a bulk row on area, size, worth and date",
        }
    except Exception as e:
        return could_not_run("daily_bulk_duplicate", fact, e)

def check_mart_grain_unique(spark, tables=MART_GRAIN_KEYS):
    results = []
    for table, key in tables.items():
        try:
            row = spark.sql(
                f"SELECT count(*) AS total, count(DISTINCT {key}) AS keys FROM {table}"
            ).first()
            extra = row["total"] - row["keys"]
            results.append({
                "check_name": "mart_grain_unique",
                "target": table,
                "passed": extra == 0,
                "detail": f"rows {row['total']}, distinct keys {row['keys']}, extra rows {extra}",
            })
        except Exception as e:
            results.append(could_not_run("mart_grain_unique", table, e))
    return results


def check_mart_totals_match_sale(spark, market=MART_MARKET_TABLE, sale=MART_SALE_TABLE):
    try:
        m = spark.sql(
            f"SELECT sum(sales_count) AS n, sum(total_value) AS v FROM {market}"
        ).first()
        s = spark.sql(
            f"SELECT count(*) AS n, sum(actual_worth) AS v FROM {sale}"
        ).first()
        passed = m["n"] == s["n"] and m["v"] == s["v"]
        return {
            "check_name": "mart_totals_match_sale",
            "target": market,
            "passed": passed,
            "detail": f"market sales {m['n']}, sale rows {s['n']}, market value {m['v']}, sale value {s['v']}",
        }
    except Exception as e:
        return could_not_run("mart_totals_match_sale", market, e)


def check_mart_prices_valid(spark, columns=MART_PRICE_COLUMNS):
    results = []
    for table, col in columns.items():
        try:
            n = spark.sql(
                f"SELECT count_if({col} IS NULL OR {col} <= 0) AS n FROM {table}"
            ).first()["n"]
            results.append({
                "check_name": "mart_prices_valid",
                "target": table,
                "passed": n == 0,
                "detail": "ok" if n == 0 else f"{n} rows where {col} is NULL or not above 0",
            })
        except Exception as e:
            results.append(could_not_run("mart_prices_valid", table, e))
    return results


def check_mart_percentile_order(spark, tables=MART_PERCENTILE_TABLES):
    results = []
    for table in tables:
        try:
            n = spark.sql(
                f"SELECT count_if(p25_price > p50_price OR p50_price > p75_price "
                f"OR p25_price IS NULL OR p50_price IS NULL OR p75_price IS NULL) AS n FROM {table}"
            ).first()["n"]
            results.append({
                "check_name": "mart_percentile_order",
                "target": table,
                "passed": n == 0,
                "detail": "ok" if n == 0 else f"{n} rows where p25, p50, p75 are out of order or NULL",
            })
        except Exception as e:
            results.append(could_not_run("mart_percentile_order", table, e))
    return results


def check_mart_dubai_keys_agree(spark, area=MART_PCT_AREA_TABLE, dubai=MART_PCT_DUBAI_TABLE):
    try:
        cols = "month_start, property_type_en, property_sub_type_en"
        missing_in_dubai = spark.sql(
            f"SELECT count(*) AS n FROM (SELECT DISTINCT {cols} FROM {area}) AS a "
            f"LEFT ANTI JOIN {dubai} AS d "
            f"ON a.month_start = d.month_start AND a.property_type_en = d.property_type_en "
            f"AND a.property_sub_type_en = d.property_sub_type_en"
        ).first()["n"]
        missing_in_area = spark.sql(
            f"SELECT count(*) AS n FROM {dubai} AS d "
            f"LEFT ANTI JOIN (SELECT DISTINCT {cols} FROM {area}) AS a "
            f"ON a.month_start = d.month_start AND a.property_type_en = d.property_type_en "
            f"AND a.property_sub_type_en = d.property_sub_type_en"
        ).first()["n"]
        passed = missing_in_dubai == 0 and missing_in_area == 0
        return {
            "check_name": "mart_dubai_keys_agree",
            "target": dubai,
            "passed": passed,
            "detail": f"area keys missing in Dubai {missing_in_dubai}, Dubai keys missing in area {missing_in_area}",
        }
    except Exception as e:
        return could_not_run("mart_dubai_keys_agree", dubai, e)


def check_mart_dim_date_complete(spark, dim=MART_DIM_DATE_TABLE, sale=MART_SALE_TABLE):
    try:
        d = spark.sql(
            f"SELECT count(*) AS n, min(the_date) AS lo, max(the_date) AS hi FROM {dim}"
        ).first()
        s = spark.sql(
            f"SELECT min(instance_date) AS lo, max(instance_date) AS hi FROM {sale}"
        ).first()
        expected = (s["hi"] - s["lo"]).days + 1
        passed = d["n"] == expected and d["lo"] == s["lo"] and d["hi"] == s["hi"]
        return {
            "check_name": "mart_dim_date_complete",
            "target": dim,
            "passed": passed,
            "detail": f"rows {d['n']}, expected {expected}, calendar {d['lo']} to {d['hi']}, sales {s['lo']} to {s['hi']}",
        }
    except Exception as e:
        return could_not_run("mart_dim_date_complete", dim, e)


def check_mart_refresh_log_latest(spark, log=MART_REFRESH_LOG_TABLE, expected=MART_EXPECTED_LOG_TABLES):
    try:
        run_id = spark.sql(
            f"SELECT run_id FROM {log} ORDER BY refreshed_at DESC LIMIT 1"
        ).first()["run_id"]
        rows = spark.sql(
            f"SELECT target_table, rows_written FROM {log} WHERE run_id = '{run_id}'"
        ).collect()
        logged = {r["target_table"]: r["rows_written"] for r in rows}
        findings = []
        if len(rows) != len(expected) or set(logged) != set(expected):
            findings.append(f"run has {len(rows)} rows, tables {sorted(logged)}")
        for table in expected:
            if table in logged:
                now_rows = spark.sql(f"SELECT count(*) AS n FROM {table}").first()["n"]
                if now_rows != logged[table]:
                    findings.append(f"{table}: logged {logged[table]}, now {now_rows}")
        return {
            "check_name": "mart_refresh_log_latest",
            "target": log,
            "passed": not findings,
            "detail": "ok" if not findings else "; ".join(findings),
        }
    except Exception as e:
        return could_not_run("mart_refresh_log_latest", log, e)


def check_mart_reader_grants(spark, group=MART_READER_GROUP, objects=MART_READER_OBJECTS,
                             expected=MART_READER_GRANTS):
    target = f"group {group}"
    try:
        found = set()
        for obj in objects:
            for r in spark.sql(f"SHOW GRANTS `{group}` ON {obj}").collect():
                found.add((r["ActionType"], r["ObjectType"], r["ObjectKey"]))
        missing = sorted(expected - found)
        extra = sorted(found - expected)
        findings = []
        if missing:
            findings.append(f"missing: {missing}")
        if extra:
            findings.append(f"extra: {extra}")
        return {
            "check_name": "mart_reader_grants",
            "target": target,
            "passed": not findings,
            "detail": "ok" if not findings else "; ".join(findings),
        }
    except Exception as e:
        return could_not_run("mart_reader_grants", target, e)


def check_mart_reader_controls(spark, table=MART_PCT_AREA_TABLE, expected_filter=MART_EXPECTED_FILTER,
                               expected_mask=MART_EXPECTED_MASK):
    try:
        schema_name = table.split(".")[1]
        table_name = table.split(".")[2]
        filters = spark.sql(
            "SELECT filter_name, target_columns FROM dld.information_schema.row_filters "
            f"WHERE table_schema = '{schema_name}' AND table_name = '{table_name}'"
        ).collect()
        masks = spark.sql(
            "SELECT column_name, mask_name FROM dld.information_schema.column_masks "
            f"WHERE table_schema = '{schema_name}' AND table_name = '{table_name}'"
        ).collect()
        found_filters = {(r["filter_name"], r["target_columns"]) for r in filters}
        found_masks = {(r["column_name"], r["mask_name"]) for r in masks}
        findings = []
        if found_filters != {expected_filter}:
            findings.append(f"row filters: {sorted(found_filters)}, expected {[expected_filter]}")
        if found_masks != {expected_mask}:
            findings.append(f"column masks: {sorted(found_masks)}, expected {[expected_mask]}")
        return {
            "check_name": "mart_reader_controls",
            "target": table,
            "passed": not findings,
            "detail": "ok" if not findings else "; ".join(findings),
        }
    except Exception as e:
        return could_not_run("mart_reader_controls", table, e)


def main(spark, sql_dir):
    run_id = str(uuid.uuid4())
    now = datetime.now()
    results = [check_schemas(spark), check_volumes(spark),
               check_ledger(spark, sql_dir), check_drift(spark)]
    results.extend(check_raw_drift(spark))
    results.extend(check_orphans(spark))
    results.append(check_registered_has_loaded_row(spark))
    results.append(check_loaded_rows_positive(spark))
    results.extend(check_sentinel_rows(spark))
    results.extend(check_duplicate_keys(spark))
    results.extend(check_dangling_keys(spark))
    results.append(check_crosswalk_no_null_area(spark))
    results.append(check_crosswalk_names_total(spark))
    results.append(check_crosswalk_rungs(spark))
    results.extend(check_bridge_no_null_keys(spark))
    results.extend(check_bridge_n_keys(spark))
    results.extend(check_stg_columns(spark))
    results.append(check_stg_key_unique(spark))
    results.append(check_stg_rows_balance(spark))
    results.append(check_quarantine_reason_codes(spark))
    results.append(check_stg_no_null_dates(spark))
    results.append(check_stg_no_null_area(spark))
    results.append(check_fact_key_unique(spark))
    results.append(check_history_one_current(spark))
    results.append(check_history_flag_agrees(spark))
    results.append(check_fact_history_hash_agree(spark))
    results.append(check_fact_project_sentinels(spark))
    results.append(check_fact_rows_match_stg(spark))
    results.append(check_daily_bulk_duplicate(spark))
    results.extend(check_mart_grain_unique(spark))
    results.append(check_mart_totals_match_sale(spark))
    results.extend(check_mart_prices_valid(spark))
    results.extend(check_mart_percentile_order(spark))
    results.append(check_mart_dubai_keys_agree(spark))
    results.append(check_mart_dim_date_complete(spark))
    results.append(check_mart_refresh_log_latest(spark))
    results.append(check_mart_reader_grants(spark))
    results.append(check_mart_reader_controls(spark))
    results.extend(check_reconcile(spark))
    rows = [(run_id, now, r["check_name"], r["target"], r["passed"], r["detail"])
            for r in results]
    schema = "run_id string, checked_at timestamp, check_name string, target string, passed boolean, detail string"
    df = spark.createDataFrame(rows, schema)
    df.write.mode("append").saveAsTable("dld.meta.check_run")
    failed = [r["check_name"] for r in results if not r["passed"]]
    if failed:
        raise RuntimeError(f"Checks failed: {failed}")