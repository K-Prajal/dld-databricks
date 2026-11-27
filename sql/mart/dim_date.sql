INSERT OVERWRITE dld.mart.dim_date
WITH bounds AS (
  SELECT min(instance_date) AS lo, max(instance_date) AS hi
  FROM dld.mart.sale
),
days AS (
  SELECT explode(sequence(lo, hi, INTERVAL 1 DAY)) AS d
  FROM bounds
),
cal AS (
  SELECT
    d AS the_date,
    trunc(d, 'MM') AS month_start,
    year(d) AS year,
    month(d) AS month_number,
    quarter(d) AS quarter,
    dayofweek(d) IN (1, 7) AS is_weekend
  FROM days
)
SELECT the_date, month_start, year, month_number, quarter, is_weekend FROM cal
