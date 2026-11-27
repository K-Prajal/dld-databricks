INSERT OVERWRITE dld.mart.market_monthly
SELECT
  area_id,
  {MONTH} AS month_start,
  property_type_en,
  {SUB_TYPE} AS property_sub_type_en,
  count(*) AS sales_count,
  CAST(sum(actual_worth) AS DECIMAL(18,2)) AS total_value
FROM dld.mart.sale
GROUP BY area_id, {MONTH}, property_type_en, {SUB_TYPE}