INSERT OVERWRITE dld.mart.price_percentiles_monthly
SELECT
  area_id,
  {MONTH} AS month_start,
  property_type_en,
  {SUB_TYPE} AS property_sub_type_en,
  percentile_cont(0.25) WITHIN GROUP (ORDER BY actual_worth) AS p25_price,
  percentile_cont(0.50) WITHIN GROUP (ORDER BY actual_worth) AS p50_price,
  percentile_cont(0.75) WITHIN GROUP (ORDER BY actual_worth) AS p75_price
FROM dld.mart.sale
GROUP BY area_id, {MONTH}, property_type_en, {SUB_TYPE}