-- 013 name bridges. Empty tables only, rows come from etl/build_bridges.py
-- n_keys is the number of keys a name maps to. More than 1 means the name is ambiguous

CREATE TABLE IF NOT EXISTS dld.core.name_area_bridge (
  name_key STRING NOT NULL,
  area_id BIGINT NOT NULL,
  n_keys INT NOT NULL,
  _built_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.core.name_project_bridge (
  name_key STRING NOT NULL,
  project_id BIGINT NOT NULL,
  area_id BIGINT NOT NULL,
  n_keys INT NOT NULL,
  _built_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS dld.core.developer_name_bridge (
  name_key STRING NOT NULL,
  developer_id BIGINT NOT NULL,
  n_keys INT NOT NULL,
  _built_at TIMESTAMP NOT NULL
);