-- Creating a catalog dld with 5 schemas, and the volumes landing and checkpoints.
CREATE CATALOG IF NOT EXISTS dld;
CREATE SCHEMA IF NOT EXISTS dld.raw;
CREATE SCHEMA IF NOT EXISTS dld.stg;
CREATE SCHEMA IF NOT EXISTS dld.core;
CREATE SCHEMA IF NOT EXISTS dld.mart;
CREATE SCHEMA IF NOT EXISTS dld.meta;

CREATE VOLUME IF NOT EXISTS dld.raw.landing;
-- 'Original files exactly as received';

CREATE VOLUME IF NOT EXISTS dld.raw.checkpoints;
-- 'Auto Loader progress files';