CREATE TABLE IF NOT EXISTS dld.meta.check_run (
    run_id      String        NOT NULL,
    checked_at  TIMESTAMP     NOT NULL,
    check_name  String        NOT NULL,
    target      String        NOT NULL,
    passed      BOOLEAN       NOT NULL,
    detail      String        
);