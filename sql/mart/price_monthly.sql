INSERT OVERWRITE dld.mart.price_monthly
SELECT
  area_id,
  {MONTH} AS month_start,
  property_type_en,
  {SUB_TYPE} AS property_sub_type_en,
  avg(sqft_sale_price) AS mean_sqft_price
FROM dld.mart.sale
WHERE sqft_sale_price > 0
GROUP BY area_id, {MONTH}, property_type_en, {SUB_TYPE}