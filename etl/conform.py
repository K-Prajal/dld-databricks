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