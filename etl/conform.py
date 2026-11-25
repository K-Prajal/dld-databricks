from functools import reduce

from pyspark.sql import functions as F


KEY_COL = "transaction_id"

CAST_ORDER = [
    ("instance_date", "date"),
    ("procedure_area", "decimal(18,2)"),
    ("actual_worth", "decimal(18,2)"),
    ("meter_sale_price", "decimal(18,2)"),
    ("rent_value", "decimal(18,2)"),
    ("meter_rent_price", "decimal(18,2)"),
    ("area_id", "bigint"),
    ("property_type_id", "bigint"),
    ("property_sub_type_id", "bigint"),
    ("reg_type_id", "bigint"),
    ("trans_group_id", "bigint"),
    ("procedure_id", "bigint"),
    ("no_of_parties_role_1", "bigint"),
    ("no_of_parties_role_2", "bigint"),
    ("no_of_parties_role_3", "bigint"),
]

REASON_KEY = "key_missing"
REASON_CAST = "cast_failed"

TEXT_COLUMNS = [
    "trans_group_en",
    "procedure_name_en",
    "property_type_en",
    "property_sub_type_en",
    "property_usage_en",
    "reg_type_en",
    "area_name_en",
    "building_name_en",
    "project_name_en",
    "master_project_en",
    "nearest_metro_en",
    "nearest_mall_en",
    "nearest_landmark_en",
    "has_parking",
    "project_number",
]

NOT_STATED = "(not stated)"

REASON_MISMATCH = "column_mismatch"

DAILY_DATE_FORMAT = "yyyy-MM-dd HH:mm:ss"

TERM_MAP = [
    ("trans_group", "Mortgage", "Mortgages"),
    ("procedure", "Sale", "Sell"),
]

TERM_COLUMNS = {
    "trans_group": "trans_group_en",
    "procedure": "procedure_name_en",
}

DAILY_RENAMES = [
    ("TRANSACTION_NUMBER", "transaction_id"),
    ("INSTANCE_DATE", "instance_date"),
    ("PROCEDURE_AREA", "procedure_area"),
    ("TRANS_VALUE", "actual_worth"),
    ("GROUP_EN", "trans_group_en"),
    ("PROCEDURE_EN", "procedure_name_en"),
    ("PROP_TYPE_EN", "property_type_en"),
    ("PROP_SB_TYPE_EN", "property_sub_type_en"),
    ("USAGE_EN", "property_usage_en"),
    ("AREA_EN", "area_name_en"),
    ("PROJECT_EN", "project_name_en"),
    ("MASTER_PROJECT_EN", "master_project_en"),
    ("ROOMS_EN", "rooms_en"),
    ("NEAREST_METRO_EN", "nearest_metro_en"),
    ("NEAREST_MALL_EN", "nearest_mall_en"),
    ("NEAREST_LANDMARK_EN", "nearest_landmark_en"),
    ("PARKING", "has_parking"),
    ("_file_id", "_file_id"),
    ("_ingested_at", "_ingested_at"),
]

DAILY_NO_SOURCE = [
    "meter_sale_price",
    "rent_value",
    "meter_rent_price",
    "property_type_id",
    "property_sub_type_id",
    "reg_type_id",
    "trans_group_id",
    "procedure_id",
    "no_of_parties_role_1",
    "no_of_parties_role_2",
    "no_of_parties_role_3",
    "reg_type_en",
    "building_name_en",
    "project_number",
]

STG_COLUMNS = [
    "transaction_id", "source", "_file_id", "instance_date", "procedure_area",
    "actual_worth", "meter_sale_price", "rent_value", "meter_rent_price", "area_id",
    "property_type_id", "property_sub_type_id", "reg_type_id", "trans_group_id",
    "procedure_id", "trans_group_en", "procedure_name_en", "property_type_en",
    "property_sub_type_en", "property_usage_en", "reg_type_en", "area_name_en",
    "building_name_en", "project_name_en", "master_project_en", "rooms_en",
    "nearest_metro_en", "nearest_mall_en", "nearest_landmark_en", "has_parking",
    "no_of_parties_role_1", "no_of_parties_role_2", "no_of_parties_role_3",
    "project_number", "_ingested_at", "_conformed_at",
]

QUARANTINE_COLUMNS = [
    "transaction_id", "source", "reason_code", "column_name",
    "bad_value", "original_row_json", "_quarantined_at",
]


def clean_text(col_name):
    trimmed = F.trim(F.col(col_name))
    is_blank = trimmed == ""
    is_null_text = F.lower(trimmed) == "null"
    return F.when(is_blank | is_null_text, F.lit(None).cast("string")).otherwise(trimmed)


def cast_columns(df, date_format=None):
    out = df.withColumn(KEY_COL, clean_text(KEY_COL))
    for name, dtype in CAST_ORDER:
        cleaned = clean_text(name)
        if dtype == "date" and date_format is not None:
            casted = F.try_to_date(cleaned, F.lit(date_format))
        else:
            casted = cleaned.try_cast(dtype)
        out = out.withColumn(name + "_clean", cleaned)
        out = out.withColumn(name + "_cast", casted)
        out = out.withColumn(name + "_bad", cleaned.isNotNull() & casted.isNull())
    return out


def split_good_bad(df, source):
    key_missing = F.col(KEY_COL).isNull()
    any_cast_bad = reduce(lambda a, b: a | b, [F.col(n + "_bad") for n, _ in CAST_ORDER])
    is_bad = key_missing | any_cast_bad

    first_bad_column = F.coalesce(*[F.when(F.col(n + "_bad"), F.lit(n)) for n, _ in CAST_ORDER])
    first_bad_value = F.coalesce(*[F.when(F.col(n + "_bad"), F.col(n)) for n, _ in CAST_ORDER])

    original_columns = [c for c in df.columns if not c.endswith(("_clean", "_cast", "_bad"))]

    bad = df.filter(is_bad).select(
        F.col(KEY_COL),
        F.lit(source).alias("source"),
        F.when(key_missing, F.lit(REASON_KEY)).otherwise(F.lit(REASON_CAST)).alias("reason_code"),
        F.when(key_missing, F.lit(KEY_COL)).otherwise(first_bad_column).alias("column_name"),
        F.when(key_missing, F.lit(None).cast("string")).otherwise(first_bad_value).alias("bad_value"),
        F.to_json(F.struct(*original_columns)).alias("original_row_json"),
        F.current_timestamp().alias("_quarantined_at"),
    )
    good = df.filter(~is_bad)
    return good, bad


def conform_bulk(spark, raw_table, source, date_format):
    raw = spark.table(raw_table)
    good, bad = split_good_bad(cast_columns(raw, date_format), source)

    typed = [F.col(n + "_cast").alias(n) for n, _ in CAST_ORDER]
    texts = [clean_text(c).alias(c) for c in TEXT_COLUMNS]
    rooms = F.coalesce(clean_text("rooms_en"), F.lit(NOT_STATED)).alias("rooms_en")

    shaped = good.select(
        F.col(KEY_COL),
        F.lit(source).alias("source"),
        F.col("_file_id"),
        *typed,
        *texts,
        rooms,
        F.col("_ingested_at").try_cast("timestamp").alias("_ingested_at"),
        F.current_timestamp().alias("_conformed_at"),
    )
    return shaped, bad


def _apply_terms(expr, term_type):
    out = expr
    for t, raw_value, clean_value in reversed(TERM_MAP):
        if t == term_type:
            out = F.when(expr == raw_value, F.lit(clean_value)).otherwise(out)
    return out


def align_daily(spark, raw_table="dld.raw.transactions_daily",
                crosswalk_table="dld.core.area_crosswalk"):
    raw = spark.table(raw_table)
    xw = spark.table(crosswalk_table).select(
        F.upper(F.trim(F.col("raw_name"))).alias("_xw_name"),
        F.col("area_id").alias("_xw_area_id"),
    )
    joined = raw.join(xw, F.upper(F.trim(F.col("AREA_EN"))) == F.col("_xw_name"), "left")
    renamed = [F.col(old).alias(new) for old, new in DAILY_RENAMES]
    filler = [F.lit(None).cast("string").alias(c) for c in DAILY_NO_SOURCE]
    area = F.coalesce(F.col("_xw_area_id"), F.lit(-1)).cast("string").alias("area_id")
    return joined.select(*renamed, *filler, area)


def conform_daily(spark, raw_table="dld.raw.transactions_daily",
                  crosswalk_table="dld.core.area_crosswalk"):
    aligned = align_daily(spark, raw_table, crosswalk_table)
    good, bad = split_good_bad(cast_columns(aligned, DAILY_DATE_FORMAT), "daily")

    sub = clean_text("property_sub_type_en")
    usage = clean_text("property_usage_en")
    mismatch = F.coalesce(F.lower(sub) == F.lower(usage), F.lit(False))

    original_columns = [c for c in good.columns if not c.endswith(("_clean", "_cast", "_bad"))]
    bad_mismatch = good.filter(mismatch).select(
        F.col(KEY_COL),
        F.lit("daily").alias("source"),
        F.lit(REASON_MISMATCH).alias("reason_code"),
        F.lit("property_sub_type_en").alias("column_name"),
        sub.alias("bad_value"),
        F.to_json(F.struct(*original_columns)).alias("original_row_json"),
        F.current_timestamp().alias("_quarantined_at"),
    )
    good_ok = good.filter(~mismatch)

    typed = [F.col(n + "_cast").alias(n) for n, _ in CAST_ORDER]
    texts = []
    for c in TEXT_COLUMNS:
        expr = clean_text(c)
        for term_type, column in TERM_COLUMNS.items():
            if column == c:
                expr = _apply_terms(expr, term_type)
        texts.append(expr.alias(c))
    rooms = F.coalesce(clean_text("rooms_en"), F.lit(NOT_STATED)).alias("rooms_en")

    shaped = good_ok.select(
        F.col(KEY_COL),
        F.lit("daily").alias("source"),
        F.col("_file_id"),
        *typed,
        *texts,
        rooms,
        F.col("_ingested_at").try_cast("timestamp").alias("_ingested_at"),
        F.current_timestamp().alias("_conformed_at"),
    )
    return shaped, bad.unionByName(bad_mismatch)


def v2_key_set(spark):
    return (
        spark.table("dld.raw.transactions_v2")
        .select(clean_text(KEY_COL).alias(KEY_COL))
        .where(F.col(KEY_COL).isNotNull())
        .distinct()
    )


def drop_superseded(v1_good, v2_keys):
    return v1_good.join(v2_keys, on=KEY_COL, how="left_anti")


def _source_counts(spark, table):
    rows = spark.sql(f"SELECT source, count(*) AS n FROM {table} GROUP BY source").collect()
    return {r.source: r.n for r in rows}


def build_stg_transaction(spark):
    v2_good, v2_bad = conform_bulk(spark, "dld.raw.transactions_v2", "v2", "yyyy-MM-dd")
    v1_good, v1_bad = conform_bulk(spark, "dld.raw.transactions_v1", "v1", "dd-MM-yyyy")
    v1_kept = drop_superseded(v1_good, v2_key_set(spark))

    v2_good.unionByName(v1_kept).createOrReplaceTempView("v_stg_good")
    v2_bad.unionByName(v1_bad).createOrReplaceTempView("v_stg_bad")

    spark.sql(
        f"INSERT OVERWRITE dld.stg.transaction "
        f"SELECT {', '.join(STG_COLUMNS)} FROM v_stg_good"
    )
    spark.sql(
        f"INSERT OVERWRITE dld.stg.transaction_quarantine "
        f"SELECT {', '.join(QUARANTINE_COLUMNS)} FROM v_stg_bad"
    )

    good = _source_counts(spark, "dld.stg.transaction")
    bad = _source_counts(spark, "dld.stg.transaction_quarantine")
    out = {}
    for src, table in (("v2", "dld.raw.transactions_v2"), ("v1", "dld.raw.transactions_v1")):
        out[f"{src}_in"] = spark.table(table).count()
        out[f"{src}_out"] = good.get(src, 0)
        out[f"{src}_quarantined"] = bad.get(src, 0)
    out["v1_superseded_by_v2"] = out["v1_in"] - out["v1_out"] - out["v1_quarantined"]
    out["stg_rows"] = spark.table("dld.stg.transaction").count()
    return out


def build_stg_daily(spark):
    shaped, bad = conform_daily(spark)
    shaped.createOrReplaceTempView("v_daily_good")
    bad.createOrReplaceTempView("v_daily_bad")
    spark.createDataFrame(
        TERM_MAP, "term_type string, raw_value string, clean_value string"
    ).createOrReplaceTempView("v_term_map")

    spark.sql("DELETE FROM dld.stg.transaction WHERE source = 'daily'")
    spark.sql(
        f"INSERT INTO dld.stg.transaction "
        f"SELECT {', '.join(STG_COLUMNS)} FROM v_daily_good"
    )
    spark.sql("DELETE FROM dld.stg.transaction_quarantine WHERE source = 'daily'")
    spark.sql(
        f"INSERT INTO dld.stg.transaction_quarantine "
        f"SELECT {', '.join(QUARANTINE_COLUMNS)} FROM v_daily_bad"
    )
    spark.sql(
        "INSERT OVERWRITE dld.stg.term_map "
        "SELECT term_type, raw_value, clean_value FROM v_term_map"
    )

    good = _source_counts(spark, "dld.stg.transaction")
    bad = _source_counts(spark, "dld.stg.transaction_quarantine")
    return {
        "daily_in": spark.table("dld.raw.transactions_daily").count(),
        "daily_out": good.get("daily", 0),
        "daily_quarantined": bad.get("daily", 0),
        "term_map_rows": spark.table("dld.stg.term_map").count(),
        "stg_rows": spark.table("dld.stg.transaction").count(),
    }


def build_stg_all(spark):
    return {
        "bulk": build_stg_transaction(spark),
        "daily": build_stg_daily(spark),
    }