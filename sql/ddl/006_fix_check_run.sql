-- Fix for 005: the table dld.meta.check_run was first created by hand from an early draft
-- with the wrong column types, so 005 found it already there and changed nothing.
-- The table was empty when this ran, so dropping it loses no data.
DROP TABLE IF EXISTS dld.meta.check_run;

CREATE TABLE dld.meta.check_run (
    run_id      STRING     NOT NULL,
    checked_at  TIMESTAMP  NOT NULL,
    check_name  STRING     NOT NULL,
    target      STRING     NOT NULL,
    passed      BOOLEAN    NOT NULL,
    detail      STRING
);