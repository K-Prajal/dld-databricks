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