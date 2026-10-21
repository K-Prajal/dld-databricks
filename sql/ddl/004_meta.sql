-- Create the schema_migration ledger table in dld.meta.
-- Every column is NOT NULL: a row missing its file name, hash, or timestamp is useless.
-- Safe to re-run: both statements use IF NOT EXISTS.

CREATE SCHEMA IF NOT EXISTS dld.meta;
CREATE TABLE IF NOT EXISTS dld.meta.schema_migration (
    file_name   STRING    NOT NULL,
    file_hash   STRING    NOT NULL,
    applied_at  TIMESTAMP NOT NULL
);