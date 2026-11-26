from etl.build_bridges import _norm

HASH_COLUMNS = [
    "instance_date", "procedure_area", "actual_worth", "meter_sale_price",
    "rent_value", "meter_rent_price", "area_id", "property_type_id",
    "property_sub_type_id", "reg_type_id", "trans_group_id", "procedure_id",
    "rooms_en", "property_usage_en", "has_parking", "project_number",
    "no_of_parties_role_1", "no_of_parties_role_2", "no_of_parties_role_3",
]

SOURCE_COLUMNS = [
    "transaction_id", "source", "_file_id", "instance_date", "procedure_area",
    "actual_worth", "meter_sale_price", "rent_value", "meter_rent_price",
    "area_id", "property_type_id", "property_sub_type_id", "reg_type_id",
    "trans_group_id", "procedure_id", "trans_group_en", "procedure_name_en",
    "property_type_en", "property_sub_type_en", "property_usage_en",
    "reg_type_en", "building_name_en", "master_project_en", "rooms_en",
    "nearest_metro_en", "nearest_mall_en", "nearest_landmark_en", "has_parking",
    "no_of_parties_role_1", "no_of_parties_role_2", "no_of_parties_role_3",
    "project_number", "project_id", "record_hash", "_ingested_at", "_conformed_at",
]

NULL_MARKER = "<NULL>"
SEPARATOR = "|"
HISTORY_TABLE = "dld.core.fact_transaction_history"
FACT_TABLE = "dld.core.fact_transaction"


def _hash_expr(alias="t"):
    parts = ", ".join(
        f"coalesce(cast({alias}.{c} AS STRING), '{NULL_MARKER}')" for c in HASH_COLUMNS
    )
    return f"sha2(concat_ws('{SEPARATOR}', {parts}), 256)"


def build_source(spark):
    cols = ", ".join(SOURCE_COLUMNS)
    return spark.sql(f"""
    SELECT {cols} FROM (
      SELECT
        t.transaction_id, t.source, t._file_id, t.instance_date, t.procedure_area,
        t.actual_worth, t.meter_sale_price, t.rent_value, t.meter_rent_price,
        t.area_id, t.property_type_id, t.property_sub_type_id, t.reg_type_id,
        t.trans_group_id, t.procedure_id, t.trans_group_en, t.procedure_name_en,
        t.property_type_en, t.property_sub_type_en, t.property_usage_en,
        t.reg_type_en, t.building_name_en, t.master_project_en, t.rooms_en,
        t.nearest_metro_en, t.nearest_mall_en, t.nearest_landmark_en, t.has_parking,
        t.no_of_parties_role_1, t.no_of_parties_role_2, t.no_of_parties_role_3,
        t.project_number,
        CASE
          WHEN nullif(trim(t.project_name_en), '') IS NULL THEN -2
          WHEN pb.n_ids = 1 THEN pb.project_id
          ELSE -1
        END AS project_id,
        {_hash_expr("t")} AS record_hash,
        t._ingested_at, t._conformed_at,
        row_number() OVER (
          PARTITION BY t.transaction_id
          ORDER BY t._conformed_at DESC, t.source DESC
        ) AS rn
      FROM dld.stg.transaction t
      LEFT JOIN (
        SELECT name_key, area_id,
               count(DISTINCT project_id) AS n_ids,
               min(project_id) AS project_id
        FROM dld.core.name_project_bridge
        GROUP BY name_key, area_id
      ) pb
        ON {_norm("t.project_name_en")} = pb.name_key
       AND t.area_id = pb.area_id
    )
    WHERE rn = 1
    """)


def merge_history(spark, run_ts, source_view="fact_source", history=HISTORY_TABLE):
    spark.sql(f"""
    MERGE INTO {history} h
    USING {source_view} s
      ON h.transaction_id = s.transaction_id AND h.is_current = true
    WHEN MATCHED AND h.record_hash <> s.record_hash THEN
      UPDATE SET h.valid_to = :ts, h.is_current = false
    """, args={"ts": run_ts})
    cols = ", ".join(["transaction_id", "record_hash"] + HASH_COLUMNS)
    s_cols = ", ".join(f"s.{c}" for c in ["transaction_id", "record_hash"] + HASH_COLUMNS)
    spark.sql(f"""
    INSERT INTO {history} ({cols}, valid_from, valid_to, is_current)
    SELECT {s_cols}, :ts, NULL, true
    FROM {source_view} s
    WHERE NOT EXISTS (
      SELECT 1 FROM {history} h
      WHERE h.transaction_id = s.transaction_id AND h.is_current = true
    )
    """, args={"ts": run_ts})
    r = spark.sql(f"""
    SELECT count(*) AS total_rows,
           sum(CASE WHEN is_current THEN 1 ELSE 0 END) AS current_rows
    FROM {history}
    """).first()
    return {"total_rows": r.total_rows, "current_rows": r.current_rows}


def merge_fact(spark, run_ts, source_view="fact_source", fact=FACT_TABLE):
    set_cols = ", ".join(f"f.{c} = s.{c}" for c in SOURCE_COLUMNS if c != "transaction_id")
    insert_cols = ", ".join(SOURCE_COLUMNS + ["_first_loaded_at", "_last_changed_at"])
    insert_vals = ", ".join([f"s.{c}" for c in SOURCE_COLUMNS] + [":ts", ":ts"])
    spark.sql(f"""
    MERGE INTO {fact} f
    USING {source_view} s
      ON f.transaction_id = s.transaction_id
    WHEN MATCHED AND f.record_hash <> s.record_hash THEN
      UPDATE SET {set_cols}, f._last_changed_at = :ts
    WHEN NOT MATCHED THEN
      INSERT ({insert_cols}) VALUES ({insert_vals})
    """, args={"ts": run_ts})
    r = spark.sql(f"""
    SELECT count(*) AS total_rows,
           count(DISTINCT transaction_id) AS distinct_ids,
           sum(CASE WHEN _last_changed_at = _first_loaded_at THEN 1 ELSE 0 END) AS never_changed
    FROM {fact}
    """).first()
    return {"total_rows": r.total_rows, "distinct_ids": r.distinct_ids,
            "never_changed": r.never_changed}