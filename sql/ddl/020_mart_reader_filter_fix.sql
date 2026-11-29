ALTER TABLE dld.mart.price_percentiles_monthly
DROP ROW FILTER;

CREATE OR REPLACE FUNCTION dld.mart.reader_labelled_filter(property_sub_type_en STRING)
RETURNS BOOLEAN
RETURN NOT is_account_group_member('dld_reader') OR property_sub_type_en <> '(not stated)';

ALTER TABLE dld.mart.price_percentiles_monthly
SET ROW FILTER dld.mart.reader_labelled_filter ON (property_sub_type_en);

DROP FUNCTION IF EXISTS dld.mart.reader_area_filter;