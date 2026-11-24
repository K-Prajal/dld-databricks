"""Resolve daily-file area names to area_id using a ladder of rungs. Rebuilt whole each run."""

# Rung 1 exact name, rung 2 normalised name, rung 3 master project in one area,
# rung 4 the row's own project in one area. Rung 5 (levenshtein) only suggests, never sets a key.
# Unresolved names get -1 so no row is lost.

DAILY = "dld.raw.transactions_daily"


def _norm(col):
    return f"lower(trim(regexp_replace(replace({col}, '&', 'and'), ' +', ' ')))"


def build_area_crosswalk(spark):
    # Candidate area per rung for every distinct daily area name
    spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW v_names AS
    SELECT DISTINCT trim(AREA_EN) AS raw_name, {_norm("AREA_EN")} AS k FROM {DAILY}
    WHERE nullif(trim(AREA_EN), '') IS NOT NULL
    """)
    spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW v_rung1 AS
    SELECT n.raw_name, a.area_id
    FROM v_names n JOIN dld.core.dim_area a ON a.name_en = n.raw_name AND a.area_id > 0
    """)
    spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW v_rung2 AS
    SELECT n.raw_name, a.area_id
    FROM v_names n JOIN dld.core.dim_area a
      ON {_norm("a.name_en")} = n.k AND a.area_id > 0
    """)
    spark.sql("""
    CREATE OR REPLACE TEMP VIEW v_rung3 AS
    SELECT n.raw_name, max(p.area_id) AS area_id
    FROM v_names n JOIN dld.core.dim_project p
      ON lower(trim(p.master_project_en)) = n.k AND p.project_id NOT IN (-1, -2) AND p.area_id > 0
    GROUP BY n.raw_name HAVING count(DISTINCT p.area_id) = 1
    """)
    # Rung 4 works per row, so a name resolves only if all its rows' projects point to one area
    spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW v_rung4 AS
    SELECT trim(d.AREA_EN) AS raw_name, max(p.area_id) AS area_id
    FROM {DAILY} d JOIN dld.core.dim_project p
      ON lower(trim(p.project_name_en)) = lower(trim(d.PROJECT_EN))
         AND p.project_id NOT IN (-1, -2) AND p.area_id > 0
    WHERE nullif(trim(d.AREA_EN), '') IS NOT NULL
    GROUP BY trim(d.AREA_EN) HAVING count(DISTINCT p.area_id) = 1
    """)
    # Rungs disagree when two rungs give different non-null areas for the same name
    spark.sql("""
    CREATE OR REPLACE TEMP VIEW v_all AS
    SELECT n.raw_name,
           r1.area_id AS a1, r2.area_id AS a2, r3.area_id AS a3, r4.area_id AS a4,
           coalesce(r1.area_id, r2.area_id, r3.area_id, r4.area_id) AS chosen,
           CASE WHEN r1.area_id IS NOT NULL THEN 1 WHEN r2.area_id IS NOT NULL THEN 2
                WHEN r3.area_id IS NOT NULL THEN 3 WHEN r4.area_id IS NOT NULL THEN 4 END AS rung
    FROM v_names n
    LEFT JOIN v_rung1 r1 ON r1.raw_name = n.raw_name
    LEFT JOIN v_rung2 r2 ON r2.raw_name = n.raw_name
    LEFT JOIN v_rung3 r3 ON r3.raw_name = n.raw_name
    LEFT JOIN v_rung4 r4 ON r4.raw_name = n.raw_name
    """)
    spark.sql("""
    INSERT OVERWRITE dld.core.area_crosswalk
    SELECT raw_name, coalesce(chosen, CAST(-1 AS BIGINT)), coalesce(rung, 0), current_timestamp()
    FROM v_all
    """)
    spark.sql("""
    INSERT OVERWRITE dld.meta.crosswalk_review
    SELECT raw_name, CAST(NULL AS BIGINT), CAST(NULL AS INT),
           'rungs disagree', current_timestamp()
    FROM v_all
    WHERE (a1 IS NOT NULL AND a2 IS NOT NULL AND a1 <> a2)
       OR (chosen IS NOT NULL AND ((a3 IS NOT NULL AND a3 <> chosen)
                                   OR (a4 IS NOT NULL AND a4 <> chosen)))
    UNION ALL
    SELECT v.raw_name, f.area_id, f.dist, 'fuzzy suggestion', current_timestamp()
    FROM (SELECT raw_name FROM v_all WHERE chosen IS NULL) v
    JOIN (
      SELECT raw_name, area_id, dist FROM (
        SELECT n.raw_name, a.area_id, levenshtein(n.k, lower(trim(a.name_en))) AS dist,
               row_number() OVER (PARTITION BY n.raw_name
                                  ORDER BY levenshtein(n.k, lower(trim(a.name_en))), a.area_id) AS rn
        FROM v_names n CROSS JOIN dld.core.dim_area a WHERE a.area_id > 0
      ) WHERE rn = 1 AND dist <= 5
    ) f ON f.raw_name = v.raw_name
    """)
    out = {}
    for r in spark.sql(
        "SELECT rung, count(*) AS n FROM dld.core.area_crosswalk GROUP BY rung ORDER BY rung"
    ).collect():
        out[f"rung_{r.rung}_names"] = r.n
    out["names_total"] = spark.table("dld.core.area_crosswalk").count()
    out["unassigned_names"] = spark.sql(
        "SELECT count(*) AS n FROM dld.core.area_crosswalk WHERE area_id = -1").first().n
    out["review_rows"] = spark.table("dld.meta.crosswalk_review").count()
    return out