GRANT USE CATALOG ON CATALOG dld TO `dld_reader`;
GRANT USE SCHEMA ON SCHEMA dld.mart TO `dld_reader`;
GRANT SELECT ON TABLE dld.mart.price_percentiles_monthly TO `dld_reader`;
GRANT SELECT ON TABLE dld.mart.price_percentiles_dubai_monthly TO `dld_reader`;
GRANT SELECT ON TABLE dld.mart.market_monthly TO `dld_reader`;