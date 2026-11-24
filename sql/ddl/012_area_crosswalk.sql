-- 012 area crosswalk and review queue. Empty tables only, rows come from etl/resolve_area.py
-- One crosswalk row per distinct raw area name. Unresolved names are stored with area_id -1

CREATE TABLE IF NOT EXISTS dld.core.area_crosswalk (
  raw_name STRING NOT NULL,
  area_id BIGINT NOT NULL,
  rung INT NOT NULL,
  _built_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.meta.crosswalk_review (
  raw_name STRING NOT NULL,
  suggested_area_id BIGINT,
  distance INT,
  reason STRING NOT NULL,
  _built_at TIMESTAMP NOT NULL
);