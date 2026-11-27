DROP TABLE IF EXISTS dld.mart.price_monthly;

DROP TABLE IF EXISTS dld.mart.price_percentiles_monthly;

DROP TABLE IF EXISTS dld.mart.market_monthly;

CREATE TABLE dld.mart.price_monthly (
  area_id BIGINT NOT NULL,
  month_start DATE NOT NULL,
  property_type_en STRING NOT NULL,
  property_sub_type_en STRING NOT NULL,
  mean_sqft_price DOUBLE NOT NULL
);

CREATE TABLE dld.mart.price_percentiles_monthly (
  area_id BIGINT NOT NULL,
  month_start DATE NOT NULL,
  property_type_en STRING NOT NULL,
  property_sub_type_en STRING NOT NULL,
  p25_price DOUBLE NOT NULL,
  p50_price DOUBLE NOT NULL,
  p75_price DOUBLE NOT NULL
);

CREATE TABLE dld.mart.market_monthly (
  area_id BIGINT NOT NULL,
  month_start DATE NOT NULL,
  property_type_en STRING NOT NULL,
  property_sub_type_en STRING NOT NULL,
  sales_count BIGINT NOT NULL,
  total_value DECIMAL(18,2) NOT NULL
);

CREATE TABLE dld.mart.price_percentiles_dubai_monthly (
  month_start DATE NOT NULL,
  property_type_en STRING NOT NULL,
  property_sub_type_en STRING NOT NULL,
  p25_price DOUBLE NOT NULL,
  p50_price DOUBLE NOT NULL,
  p75_price DOUBLE NOT NULL
);