"""Build the three name bridges from the core dimensions. Rebuilt whole each run, never edited by hand."""

# name_key uses the same normalisation as the area ladder: lower, trim, & to and, collapse spaces.
# n_keys counts the keys one name maps to. Ambiguous names (n_keys > 1) are kept, not dropped.


def _norm(col):
    return f"lower(trim(regexp_replace(replace({col}, '&', 'and'), ' +', ' ')))"


def _stats(spark, table, key_col):
    r = spark.sql(f"""
        SELECT count(*) AS bridge_rows, count(DISTINCT name_key) AS names,
               count(DISTINCT CASE WHEN n_keys > 1 THEN name_key END) AS ambiguous_names,
               count(DISTINCT {key_col}) AS keys
        FROM {table}""").first()
    return {"bridge_rows": r.bridge_rows, "names": r.names,
            "ambiguous_names": r.ambiguous_names, "keys": r.keys}


def build_name_area_bridge(spark):
    spark.sql(f"""
    INSERT OVERWRITE dld.core.name_area_bridge
    SELECT name_key, area_id, count(*) OVER (PARTITION BY name_key), current_timestamp()
    FROM (
      SELECT DISTINCT {_norm("name_en")} AS name_key, area_id FROM dld.core.dim_area
      WHERE area_id > 0 AND nullif(trim(name_en), '') IS NOT NULL
      UNION
      SELECT DISTINCT {_norm("name_ar")}, area_id FROM dld.core.dim_area
      WHERE area_id > 0 AND nullif(trim(name_ar), '') IS NOT NULL
    )
    """)
    return _stats(spark, "dld.core.name_area_bridge", "area_id")


def build_name_project_bridge(spark):
    spark.sql(f"""
    INSERT OVERWRITE dld.core.name_project_bridge
    SELECT name_key, project_id, area_id, count(*) OVER (PARTITION BY name_key), current_timestamp()
    FROM (
      SELECT DISTINCT {_norm("project_name_en")} AS name_key, project_id, area_id
      FROM dld.core.dim_project
      WHERE project_id NOT IN (-1, -2) AND nullif(trim(project_name_en), '') IS NOT NULL  
        )
    """)
    return _stats(spark, "dld.core.name_project_bridge", "project_id")


def build_developer_name_bridge(spark):
    spark.sql(f"""
    INSERT OVERWRITE dld.core.developer_name_bridge
    SELECT name_key, developer_id, count(*) OVER (PARTITION BY name_key), current_timestamp()
    FROM (
      SELECT DISTINCT {_norm("developer_name_en")} AS name_key, developer_id
      FROM dld.core.dim_developer
      WHERE developer_id > 0 AND nullif(trim(developer_name_en), '') IS NOT NULL
    )
    """)
    return _stats(spark, "dld.core.developer_name_bridge", "developer_id")


def build_all_bridges(spark):
    return {
        "name_area_bridge": build_name_area_bridge(spark),
        "name_project_bridge": build_name_project_bridge(spark),
        "developer_name_bridge": build_developer_name_bridge(spark),
    }