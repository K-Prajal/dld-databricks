"""Build the four core dimensions from dld.raw tables. Each run rebuilds whole."""

# All raw columns are STRING, so every key is trimmed and try_cast to BIGINT.
# Blank or non-numeric child key -> -2 Not Applicable. Key present but not in master -> -1 Unassigned.


def _key(col):
    return f"try_cast(trim({col}) AS BIGINT)"


def _txt(col):
    return f"nullif(trim({col}), '')"


def _stats(spark, table, key_expr):
    r = spark.sql(
        f"SELECT count(*) AS t, count({key_expr}) AS v, "
        f"count(DISTINCT {key_expr}) AS d FROM {table}"
    ).first()
    return {"source_rows": r.t, "bad_key_rows": r.t - r.v, "duplicate_rows": r.v - r.d}


def _fk(child, master):
    # child = the typed key from the source row, master = the key found in the dimension
    return (f"CASE WHEN {child} IS NULL THEN CAST(-2 AS BIGINT) "
            f"WHEN {master} IS NULL THEN CAST(-1 AS BIGINT) ELSE {master} END")


def build_dim_area(spark):
    src = "dld.raw.lkp_areas_v2"
    out = _stats(spark, src, _key("area_id"))
    spark.sql(f"""
    INSERT OVERWRITE dld.core.dim_area
    SELECT area_id, name_en, name_ar, municipality_number, current_timestamp()
    FROM (
      SELECT {_key("area_id")} AS area_id, {_txt("name_en")} AS name_en,
             {_txt("name_ar")} AS name_ar,
             {_key("municipality_number")} AS municipality_number,
             row_number() OVER (PARTITION BY {_key("area_id")}
                                ORDER BY load_timestamp DESC, _row_num DESC) AS rn
      FROM {src}
      WHERE {_key("area_id")} IS NOT NULL
    ) WHERE rn = 1
    UNION ALL
    SELECT CAST(-1 AS BIGINT), 'Unassigned', 'Unassigned', CAST(NULL AS BIGINT), current_timestamp()
    UNION ALL
    SELECT CAST(-2 AS BIGINT), 'Not Applicable', 'Not Applicable', CAST(NULL AS BIGINT), current_timestamp()
    """)
    out["dim_rows"] = spark.table("dld.core.dim_area").count()
    return out


def build_dim_developer(spark):
    src = "dld.raw.developers_v2"
    out = _stats(spark, src, _key("developer_id"))
    # v2 rows win. v1 rows are added only for ids that v2 does not have (v1 has no load_timestamp).
    spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW v_dev_all AS
    SELECT developer_id, developer_name_en, developer_name_ar, license_number,
           license_type_en, license_expiry_text, src FROM (
      SELECT *, row_number() OVER (PARTITION BY developer_id
                                   ORDER BY pri ASC, lt DESC, rn0 DESC) AS rn
      FROM (
        SELECT {_key("developer_id")} AS developer_id,
               {_txt("developer_name_en")} AS developer_name_en,
               {_txt("developer_name_ar")} AS developer_name_ar,
               {_txt("license_number")} AS license_number,
               {_txt("license_type_en")} AS license_type_en,
               {_txt("license_expiry_date")} AS license_expiry_text,
               'v2' AS src, 1 AS pri, load_timestamp AS lt, _row_num AS rn0
        FROM dld.raw.developers_v2
        UNION ALL
        SELECT {_key("developer_id")}, {_txt("developer_name_en")}, {_txt("developer_name_ar")},
               {_txt("license_number")}, {_txt("license_type_en")}, {_txt("license_expiry_date")},
               'v1', 2, CAST(NULL AS STRING), _row_num
        FROM dld.raw.developers_v1
      ) WHERE developer_id IS NOT NULL
    ) WHERE rn = 1
    """)
    out["v1_only_added"] = spark.sql("SELECT count(*) AS n FROM v_dev_all WHERE src = 'v1'").first().n
    out["expiry_nonblank_in_source"] = spark.sql(
        "SELECT count(license_expiry_text) AS n FROM v_dev_all").first().n
    spark.sql("""
    INSERT OVERWRITE dld.core.dim_developer
    SELECT developer_id, developer_name_en, developer_name_ar, license_number, license_type_en,
           coalesce(try_cast(license_expiry_text AS DATE), try_to_date(license_expiry_text, 'dd-MM-yyyy')), current_timestamp()
    FROM v_dev_all
    UNION ALL
    SELECT CAST(-1 AS BIGINT), 'Unassigned', 'Unassigned', NULL, NULL, CAST(NULL AS DATE), current_timestamp()
    UNION ALL
    SELECT CAST(-2 AS BIGINT), 'Not Applicable', 'Not Applicable', NULL, NULL, CAST(NULL AS DATE), current_timestamp()
    """)
    out["dim_rows"] = spark.table("dld.core.dim_developer").count()
    out["expiry_parsed_in_dim"] = spark.sql(
        "SELECT count(license_expiry_date) AS n FROM dld.core.dim_developer").first().n
    return out


def build_dim_project(spark):
    src = "dld.raw.projects_v2"
    out = _stats(spark, src, _key("project_id"))
    # English name comes from buildings_v2 (projects_v2.project_name is Arabic).
    # Most frequent name wins, ties by alphabetical order.
    spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW v_proj_names AS
    SELECT project_id, project_name_en FROM (
      SELECT project_id, project_name_en,
             row_number() OVER (PARTITION BY project_id ORDER BY c DESC, project_name_en ASC) AS rn
      FROM (
        SELECT {_key("project_id")} AS project_id, {_txt("project_name_en")} AS project_name_en,
               count(*) AS c
        FROM dld.raw.buildings_v2
        GROUP BY 1, 2
      ) WHERE project_id IS NOT NULL AND project_name_en IS NOT NULL
    ) WHERE rn = 1
    """)
    out["projects_with_conflicting_names"] = spark.sql(f"""
        SELECT count(*) AS n FROM (
          SELECT {_key("project_id")} AS project_id
          FROM dld.raw.buildings_v2
          WHERE {_key("project_id")} IS NOT NULL AND {_txt("project_name_en")} IS NOT NULL
          GROUP BY 1 HAVING count(DISTINCT lower({_txt("project_name_en")})) > 1)
    """).first().n
    spark.sql(f"""
    INSERT OVERWRITE dld.core.dim_project
    SELECT p.project_id, n.project_name_en, p.project_name_ar, p.master_project_en,
           {_fk("p.area_id", "a.area_id")} AS area_id,
           {_fk("p.developer_id", "d.developer_id")} AS developer_id,
           p.project_status, current_timestamp()
    FROM (
      SELECT {_key("project_id")} AS project_id, {_txt("project_name")} AS project_name_ar,
             {_txt("master_project_en")} AS master_project_en,
             {_key("area_id")} AS area_id, {_key("developer_id")} AS developer_id,
             {_txt("project_status")} AS project_status,
             row_number() OVER (PARTITION BY {_key("project_id")}
                                ORDER BY load_timestamp DESC, _row_num DESC) AS rn
      FROM {src}
      WHERE {_key("project_id")} IS NOT NULL
    ) p
    LEFT JOIN v_proj_names n ON n.project_id = p.project_id
    LEFT JOIN dld.core.dim_area a ON a.area_id = p.area_id
    LEFT JOIN dld.core.dim_developer d ON d.developer_id = p.developer_id
    WHERE p.rn = 1
    UNION ALL
    SELECT CAST(-1 AS BIGINT), 'Unassigned', 'Unassigned', NULL, CAST(-1 AS BIGINT), CAST(-1 AS BIGINT), NULL, current_timestamp()
    UNION ALL
    SELECT CAST(-2 AS BIGINT), 'Not Applicable', 'Not Applicable', NULL, CAST(-2 AS BIGINT), CAST(-2 AS BIGINT), NULL, current_timestamp()
    """)
    out["dim_rows"] = spark.table("dld.core.dim_project").count()
    for col in ("area_id", "developer_id"):
        for code, label in ((-1, "unassigned"), (-2, "not_applicable")):
            out[f"projects_{col}_{label}"] = spark.sql(
                f"SELECT count(*) AS n FROM dld.core.dim_project "
                f"WHERE project_id NOT IN (-1, -2) AND {col} = {code}").first().n
    return out


def build_dim_building(spark):
    src = "dld.raw.buildings_v2"
    out = _stats(spark, src, _key("property_id"))
    spark.sql(f"""
    INSERT OVERWRITE dld.core.dim_building
    SELECT b.property_id,
           {_fk("b.project_id", "p.project_id")} AS project_id,
           {_fk("b.area_id", "a.area_id")} AS area_id,
           b.project_name_en, b.master_project_en, b.is_free_hold, b.is_lease_hold,
           b.property_type_en, b.property_sub_type_en, b.rooms_en, current_timestamp()
    FROM (
      SELECT {_key("property_id")} AS property_id, {_key("project_id")} AS project_id,
             {_key("area_id")} AS area_id, {_txt("project_name_en")} AS project_name_en,
             {_txt("master_project_en")} AS master_project_en,
             {_txt("is_free_hold")} AS is_free_hold, {_txt("is_lease_hold")} AS is_lease_hold,
             {_txt("property_type_en")} AS property_type_en,
             {_txt("property_sub_type_en")} AS property_sub_type_en,
             {_txt("rooms_en")} AS rooms_en,
             row_number() OVER (PARTITION BY {_key("property_id")}
                                ORDER BY load_timestamp DESC, _row_num DESC) AS rn
      FROM {src}
      WHERE {_key("property_id")} IS NOT NULL
    ) b
    LEFT JOIN dld.core.dim_project p ON p.project_id = b.project_id
    LEFT JOIN dld.core.dim_area a ON a.area_id = b.area_id
    WHERE b.rn = 1
    UNION ALL
    SELECT CAST(-1 AS BIGINT), CAST(-1 AS BIGINT), CAST(-1 AS BIGINT), 'Unassigned', NULL, NULL, NULL, NULL, NULL, NULL, current_timestamp()
    UNION ALL
    SELECT CAST(-2 AS BIGINT), CAST(-2 AS BIGINT), CAST(-2 AS BIGINT), 'Not Applicable', NULL, NULL, NULL, NULL, NULL, NULL, current_timestamp()
    """)
    out["dim_rows"] = spark.table("dld.core.dim_building").count()
    for col in ("project_id", "area_id"):
        for code, label in ((-1, "unassigned"), (-2, "not_applicable")):
            out[f"buildings_{col}_{label}"] = spark.sql(
                f"SELECT count(*) AS n FROM dld.core.dim_building "
                f"WHERE property_id NOT IN (-1, -2) AND {col} = {code}").first().n
    return out


def build_all(spark):
    # order matters: project needs area and developer, building needs project and area
    return {
        "dim_area": build_dim_area(spark),
        "dim_developer": build_dim_developer(spark),
        "dim_project": build_dim_project(spark),
        "dim_building": build_dim_building(spark),
    }