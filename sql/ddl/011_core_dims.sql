-- 011 core dimensions. Empty tables only. Rows (incl -1 and -2) are loaded by etl/build_dims.py
-- Keys are BIGINT after trim and try_cast from the all-STRING raw tables

CREATE TABLE IF NOT EXISTS dld.core.dim_area (
  area_id BIGINT NOT NULL,
  name_en STRING,
  name_ar STRING,
  municipality_number BIGINT,
  _built_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.core.dim_developer (
  developer_id BIGINT NOT NULL,
  developer_name_en STRING,
  developer_name_ar STRING,
  license_number STRING,
  license_type_en STRING,
  license_expiry_date DATE,
  _built_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.core.dim_project (
  project_id BIGINT NOT NULL,
  project_name_en STRING,
  project_name_ar STRING,
  master_project_en STRING,
  area_id BIGINT NOT NULL,
  developer_id BIGINT NOT NULL,
  project_status STRING,
  _built_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.core.dim_building (
  property_id BIGINT NOT NULL,
  project_id BIGINT NOT NULL,
  area_id BIGINT NOT NULL,
  project_name_en STRING,
  master_project_en STRING,
  is_free_hold STRING,
  is_lease_hold STRING,
  property_type_en STRING,
  property_sub_type_en STRING,
  rooms_en STRING,
  _built_at TIMESTAMP NOT NULL
);