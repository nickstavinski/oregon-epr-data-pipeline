-- Oregon DEQ 2023 and 2016: one row per year x sheet x material.
-- The 2023 flags are joined in src/oregon.py.
CREATE OR REPLACE TABLE or_silver_all AS
SELECT
    year, sheet, substream, substream_kind, row_num, material, row_type,
    parent,
    COALESCE(top_class, CASE WHEN parent IS NULL THEN material END)
        AS top_class,
    field_pct, field_lo, field_hi,
    corr_pct, corr_lo, corr_hi,
    clean_tons, tons_lo, tons_hi,
    n_present, n_samples, substream_total_tons,
    rma_covered, category, recovery_exists
FROM or_bronze;

-- The 2023 study, which every 2023 mart reads
CREATE OR REPLACE VIEW or_silver AS
SELECT *
FROM or_silver_all
WHERE year = 2023;
