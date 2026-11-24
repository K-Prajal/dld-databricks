CREATE TABLE IF NOT EXISTS dld.stg.transaction (
  transaction_id STRING,
  source STRING,
  _file_id STRING,
  instance_date DATE,
  procedure_area DECIMAL(18,2),
  actual_worth DECIMAL(18,2),
  meter_sale_price DECIMAL(18,2),
  rent_value DECIMAL(18,2),
  meter_rent_price DECIMAL(18,2),
  area_id BIGINT,
  property_type_id BIGINT,
  property_sub_type_id BIGINT,
  reg_type_id BIGINT,
  trans_group_id BIGINT,
  procedure_id BIGINT,
  trans_group_en STRING,
  procedure_name_en STRING,
  property_type_en STRING,
  property_sub_type_en STRING,
  property_usage_en STRING,
  reg_type_en STRING,
  area_name_en STRING,
  building_name_en STRING,
  project_name_en STRING,
  master_project_en STRING,
  rooms_en STRING,
  nearest_metro_en STRING,
  nearest_mall_en STRING,
  nearest_landmark_en STRING,
  has_parking STRING,
  no_of_parties_role_1 BIGINT,
  no_of_parties_role_2 BIGINT,
  no_of_parties_role_3 BIGINT,
  project_number STRING,
  _ingested_at TIMESTAMP,
  _conformed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dld.stg.transaction_quarantine (
  transaction_id STRING,
  source STRING,
  reason_code STRING,
  column_name STRING,
  bad_value STRING,
  original_row_json STRING,
  _quarantined_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dld.stg.term_map (
  term_type STRING,
  raw_value STRING,
  clean_value STRING
);