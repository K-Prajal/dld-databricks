-- Create the load_log table in dld.meta.
-- Append-only log with one row per file per run.
-- status is loaded, skipped or refused.
-- rows_loaded is 0 for skipped and refused rows.
-- detail holds the reason for a refusal and is empty for a normal load.
CREATE TABLE IF NOT EXISTS dld.meta.load_log(
    run_id          STRING    NOT NULL,
    file_name       STRING    NOT NULL,
    target_table    STRING    NOT NULL,
    status          STRING    NOT NULL,
    rows_loaded     BIGINT    NOT NULL,
    logged_at       TIMESTAMP NOT NULL,
    detail          STRING    
);
