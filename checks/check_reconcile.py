FACT_TABLE = "dld.core.fact_transaction"
INDEX_TABLE = "dld.raw.sale_index_v2"
SALES_GROUP = "Sales"
RECONCILE_LINES = [
    ("flat", "property_type_en = 'Unit' AND property_sub_type_en = 'Flat'", "flat_monthly_price_index"),
    ("villa_a", "property_type_en = 'Villa'", "villa_monthly_price_index"),
    ("villa_b", "property_type_en = 'Villa' AND property_sub_type_en = 'Villa'", "villa_monthly_price_index"),
]


def check_reconcile(spark, fact=FACT_TABLE, index=INDEX_TABLE, lines=RECONCILE_LINES):
    results = []
    for name, condition, index_col in lines:
        target = f"{fact} vs {index}: {name}"
        try:
            row = spark.sql(f"""
            WITH med AS (
              SELECT trunc(instance_date, 'MM') AS month,
                     percentile_cont(0.5) WITHIN GROUP (ORDER BY actual_worth) AS median_worth
              FROM {fact}
              WHERE trans_group_en = '{SALES_GROUP}' AND {condition}
              GROUP BY trunc(instance_date, 'MM')
            ), idx AS (
              SELECT to_date(first_date_of_month) AS month,
                     try_cast({index_col} AS DOUBLE) AS index_value
              FROM {index}
            ), gap AS (
              SELECT m.month, 100 * (m.median_worth / i.index_value - 1) AS gap_pct
              FROM med m JOIN idx i ON m.month = i.month
              WHERE i.index_value IS NOT NULL AND i.index_value > 0
            )
            SELECT count(*) AS months, avg(abs(gap_pct)) AS mean_abs_gap,
                   max(abs(gap_pct)) AS max_abs_gap, max_by(month, abs(gap_pct)) AS worst_month,
                   min(month) AS first_month, max(month) AS last_month
            FROM gap
            """).first()
            if row["months"] == 0:
                detail = "no months in common"
            else:
                detail = (f"months compared {row['months']} ({row['first_month']} to {row['last_month']}), "
                          f"mean abs gap {row['mean_abs_gap']:.1f}%, "
                          f"max abs gap {row['max_abs_gap']:.1f}% in {row['worst_month']}")
            results.append({
                "check_name": "reconcile_median",
                "target": target,
                "passed": row["months"] > 0,
                "detail": detail,
            })
        except Exception as e:
            results.append({
                "check_name": "reconcile_median",
                "target": target,
                "passed": False,
                "detail": f"check could not run: {type(e).__name__}: {e}",
            })
    return results