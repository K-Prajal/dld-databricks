CREATE TABLE IF NOT EXISTS dld.mart.dim_date (
  the_date DATE NOT NULL,
  month_start DATE NOT NULL,
  year INT NOT NULL,
  month_number INT NOT NULL,
  quarter INT NOT NULL,
  is_weekend BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.mart.price_monthly (
  area_id BIGINT NOT NULL,
  month_start DATE NOT NULL,
  property_type_en STRING NOT NULL,
  mean_sqft_price DOUBLE NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.mart.price_percentiles_monthly (
  area_id BIGINT NOT NULL,
  month_start DATE NOT NULL,
  property_type_en STRING NOT NULL,
  p25_price DOUBLE NOT NULL,
  p50_price DOUBLE NOT NULL,
  p75_price DOUBLE NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.mart.market_monthly (
  area_id BIGINT NOT NULL,
  month_start DATE NOT NULL,
  property_type_en STRING NOT NULL,
  sales_count BIGINT NOT NULL,
  total_value DECIMAL(18,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.mart.refresh_log (
  run_id STRING NOT NULL,
  target_table STRING NOT NULL,
  rows_written BIGINT NOT NULL,
  refreshed_at TIMESTAMP NOT NULL
);

CREATE OR REPLACE VIEW dld.mart.sale AS
SELECT
  transaction_id,
  instance_date,
  area_id,
  property_type_en,
  property_sub_type_en,
  actual_worth,
  meter_sale_price / 10.7639 AS sqft_sale_price,
  project_id > 0 AS has_project
FROM dld.core.fact_transaction
WHERE trans_group_en = 'Sales';