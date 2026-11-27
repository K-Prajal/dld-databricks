CREATE OR REPLACE VIEW dld.mart.sale AS
SELECT
  transaction_id,
  instance_date,
  area_id,
  property_type_en,
  property_sub_type_en,
  actual_worth,
  meter_sale_price / 10.7639 AS sqft_sale_price,
  project_id <> -2 AS has_project
FROM dld.core.fact_transaction
WHERE trans_group_en = 'Sales'