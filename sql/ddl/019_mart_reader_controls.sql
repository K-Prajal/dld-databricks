CREATE OR REPLACE FUNCTION dld.mart.reader_area_filter(area_id BIGINT)
RETURNS BOOLEAN
RETURN NOT is_account_group_member('dld_reader') OR area_id NOT IN (-1, -2);

CREATE OR REPLACE FUNCTION dld.mart.reader_p50_mask(p50_price DOUBLE)
RETURNS DOUBLE
RETURN CASE WHEN is_account_group_member('dld_reader') THEN NULL ELSE p50_price END;

ALTER TABLE dld.mart.price_percentiles_monthly
SET ROW FILTER dld.mart.reader_area_filter ON (area_id);

ALTER TABLE dld.mart.price_percentiles_monthly
ALTER COLUMN p50_price SET MASK dld.mart.reader_p50_mask;