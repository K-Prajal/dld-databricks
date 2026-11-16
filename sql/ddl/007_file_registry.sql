-- Create the file_registry table in dld.meta.
-- One row per landed source file, with its SHA-256 hash.
-- Safe to re-run: both statements use IF NOT EXISTS.

CREATE SCHEMA IF NOT EXISTS dld.meta;
CREATE TABLE IF NOT EXISTS dld.meta.file_registry (
    file_name     STRING    NOT NULL,
    file_hash     STRING    NOT NULL,
    registered_at TIMESTAMP NOT NULL
);