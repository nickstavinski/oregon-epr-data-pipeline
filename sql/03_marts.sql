-- Top-level material classes per substream
CREATE OR REPLACE TABLE mart_or_classes AS
SELECT
    substream,
    substream_kind,
    top_class AS material_class,
    field_pct, field_lo, field_hi,
    corr_pct, corr_lo, corr_hi,
    clean_tons, tons_lo, tons_hi
FROM or_silver
WHERE parent IS NULL
  AND row_type IN ('group', 'leaf')
  AND top_class IS NOT NULL;


-- EPR scope rows: the workbook's own aggregate rows, with their
-- intervals
CREATE OR REPLACE TABLE mart_or_scope AS
SELECT
    substream,
    substream_kind,
    CASE material
        WHEN 'Total covered under RMA' THEN 'RMA-covered'
        WHEN 'Total not covered under RMA' THEN 'Not covered'
        WHEN 'Total packaging' THEN 'Packaging'
        WHEN 'Total products' THEN 'Products'
        WHEN 'Total non-manufactured' THEN 'Non-manufactured'
    END AS scope,
    substream_total_tons,
    field_pct, field_lo, field_hi,
    corr_pct, corr_lo, corr_hi,
    clean_tons, tons_lo, tons_hi
FROM or_silver
WHERE row_type = 'recombination'
  AND material IN (
      'Total covered under RMA',
      'Total not covered under RMA',
      'Total packaging',
      'Total products',
      'Total non-manufactured'
  );


-- Collection substreams vs statewide: does the interval around each
-- substream's share overlap the statewide interval?
CREATE OR REPLACE TABLE mart_or_substream_cmp AS
SELECT
    s.substream,
    s.substream_kind,
    s.scope,
    s.substream_total_tons,
    s.corr_pct, s.corr_lo, s.corr_hi,
    s.clean_tons,
    t.corr_pct AS state_pct,
    t.corr_lo AS state_lo,
    t.corr_hi AS state_hi,
    s.corr_lo <= t.corr_hi AND s.corr_hi >= t.corr_lo AS overlaps_state
FROM mart_or_scope AS s
JOIN mart_or_scope AS t
    ON t.scope = s.scope
   AND t.substream = 'All substreams'
WHERE s.substream <> 'All substreams';


-- Plastic detail: items and sub-groups under TOTAL PLASTIC
CREATE OR REPLACE TABLE mart_or_plastic AS
SELECT
    material, row_type, parent,
    rma_covered, category, recovery_exists,
    field_pct, field_lo, field_hi,
    corr_pct, corr_lo, corr_hi,
    clean_tons, tons_lo, tons_hi,
    n_present, n_samples
FROM or_silver
WHERE substream = 'All substreams'
  AND top_class = 'TOTAL PLASTIC'
  AND parent IS NOT NULL
  AND row_type IN ('group', 'leaf');


-- Oregon vs California disposal composition: Oregon field results
-- against California's measured 2021 shares, coarse classes only
CREATE OR REPLACE TABLE mart_or_vs_ca AS
WITH class_map AS (
    SELECT *
    FROM (VALUES
        ('Plastic', 'TOTAL PLASTIC'),
        ('Paper', 'TOTAL PAPER'),
        ('Glass', 'GLASS'),
        ('Metal', 'METAL'),
        ('Electronics', 'ELECTRONICS, SMALL APPLIANCES')
    ) AS m(material_class, or_class)
)
SELECT
    m.material_class,
    o.field_pct AS or_share,
    o.field_lo AS or_lo,
    o.field_hi AS or_hi,
    c.pct_of_disposed / 100.0 AS ca_share
FROM class_map AS m
JOIN mart_or_classes AS o
    ON o.material_class = m.or_class
   AND o.substream = 'All substreams'
JOIN stg_wcs_2021 AS c
    ON c.level = 'class'
   AND c.material = m.material_class;


-- Context only: Oregon's disposed packaging tons next to the realized
-- 2025 fees (cents/lb). Tons are never multiplied by fees.
CREATE OR REPLACE TABLE mart_or_fee_context AS
WITH packaging AS (
    SELECT
        CASE top_class
            WHEN 'TOTAL PLASTIC' THEN 'Plastic'
            WHEN 'TOTAL PAPER' THEN 'Paper and fiber'
            WHEN 'GLASS' THEN 'Glass'
            WHEN 'METAL' THEN 'Metal'
        END AS material_class,
        SUM(clean_tons) AS disposed_packaging_tons
    FROM or_silver
    WHERE substream = 'All substreams'
      AND row_type = 'leaf'
      AND category = 'Packaging'
    GROUP BY 1
),

fees AS (
    -- Plastic has several fee rates, so keep the range
    SELECT
        'Plastic' AS material_class,
        MIN(final_fee_cents_lb) AS fee_min,
        MAX(final_fee_cents_lb) AS fee_max
    FROM stg_oregon_fees
    WHERE material_class LIKE 'Plastic%'

    UNION ALL
    SELECT 'Paper and fiber', final_fee_cents_lb, final_fee_cents_lb
    FROM stg_oregon_fees
    WHERE material_class = 'Paper/Fiber'

    UNION ALL
    SELECT 'Glass', final_fee_cents_lb, final_fee_cents_lb
    FROM stg_oregon_fees
    WHERE material_class = 'Glass and Ceramics'

    UNION ALL
    SELECT 'Metal', final_fee_cents_lb, final_fee_cents_lb
    FROM stg_oregon_fees
    WHERE material_class = 'Metal'
)

SELECT
    packaging.material_class,
    packaging.disposed_packaging_tons,
    fees.fee_min,
    fees.fee_max
FROM packaging
JOIN fees USING (material_class)
ORDER BY packaging.disposed_packaging_tons DESC;


-- Top-level class names in both studies, mapped to common names
CREATE OR REPLACE TABLE or_class_xw AS
SELECT *
FROM (VALUES
    ('TOTAL PAPER', 'Paper'),
    ('TOTAL PLASTIC', 'Plastic'),
    ('OTHER ORGANICS', 'Other organics'),
    ('OTHER ORGANICS (containing carbon)', 'Other organics'),
    ('GLASS', 'Glass'),
    ('METAL', 'Metal'),
    ('ELECTRONICS, SMALL APPLIANCES', 'Electronics, small appliances'),
    ('Computers, brown goods, small apl.', 'Electronics, small appliances'),
    ('OTHER INORGANICS', 'Other inorganics'),
    ('"MEDICAL WASTES"', 'Medical waste'),
    ('TOTAL MEDICAL WASTE', 'Medical waste'),
    ('HAZARDOUS MATERIALS', 'Hazardous materials'),
    ('Water and Residue (Contamination)', 'Water and residue')
) AS t(material, material_class);


-- 2016 vs 2023, statewide, contamination-corrected (same DEQ method
-- both years). 2016 files computers, electronics and small appliances
-- under METAL; they are moved to their own class to match 2023, so
-- 2016 Metal has no published interval.
CREATE OR REPLACE TABLE mart_or_trend_classes AS
WITH base AS (
    SELECT
        s.year,
        x.material_class,
        s.corr_pct, s.corr_lo, s.corr_hi,
        s.clean_tons, s.tons_lo, s.tons_hi,
        s.substream_total_tons
    FROM or_silver_all AS s
    JOIN or_class_xw AS x
        ON x.material = s.material
    WHERE s.substream = 'All substreams'
      AND s.row_type IN ('group', 'leaf')
      AND (
          s.parent IS NULL
          OR (s.year = 2016
              AND s.material = 'Computers, brown goods, small apl.')
      )
),

electronics_2016 AS (
    SELECT corr_pct, clean_tons
    FROM base
    WHERE year = 2016
      AND material_class = 'Electronics, small appliances'
),

adjusted AS (
    -- Take electronics out of 2016 Metal
    SELECT
        b.year,
        b.material_class,
        CASE WHEN b.year = 2016 AND b.material_class = 'Metal'
             THEN b.corr_pct - e.corr_pct
             ELSE b.corr_pct END AS pct,
        CASE WHEN b.year = 2016 AND b.material_class = 'Metal'
             THEN NULL
             ELSE b.corr_lo END AS lo,
        CASE WHEN b.year = 2016 AND b.material_class = 'Metal'
             THEN NULL
             ELSE b.corr_hi END AS hi,
        CASE WHEN b.year = 2016 AND b.material_class = 'Metal'
             THEN b.clean_tons - e.clean_tons
             ELSE b.clean_tons END AS tons,
        b.substream_total_tons
    FROM base AS b
    CROSS JOIN electronics_2016 AS e
)

SELECT
    a.material_class,
    a.pct AS pct_2016,
    a.lo AS lo_2016,
    a.hi AS hi_2016,
    a.tons AS tons_2016,
    b.pct AS pct_2023,
    b.lo AS lo_2023,
    b.hi AS hi_2023,
    b.tons AS tons_2023,
    b.pct - a.pct AS change_pts,
    CASE WHEN a.lo IS NULL OR b.lo IS NULL THEN NULL
         ELSE a.lo <= b.hi AND a.hi >= b.lo END AS intervals_overlap
FROM adjusted AS a
JOIN adjusted AS b
    ON a.material_class = b.material_class
   AND a.year = 2016
   AND b.year = 2023;


-- Totals and the packaging share in both years. Product and
-- non-manufactured definitions changed between the studies
-- (non-manufactured is 28% of 2016 and 5% of 2023), so only packaging
-- is compared.
CREATE OR REPLACE TABLE mart_or_trend_scope AS
SELECT
    year,
    CASE material WHEN 'Total packaging' THEN 'Packaging' END AS scope,
    substream_total_tons,
    corr_pct, corr_lo, corr_hi,
    clean_tons, tons_lo, tons_hi
FROM or_silver_all
WHERE substream = 'All substreams'
  AND row_type = 'recombination'
  AND material = 'Total packaging';


-- Audit of the class mapping: statewide items matched across years on
-- normalized names. Unmatched items were renamed or re-split; "moved"
-- means a matched item sits in a different class.
CREATE OR REPLACE TABLE mart_or_item_match AS
WITH items AS (
    SELECT
        s.year,
        s.material,
        s.corr_pct,
        x.material_class,
        TRIM(REGEXP_REPLACE(LOWER(s.material), '[^a-z0-9]+', ' ', 'g'))
            AS name_key
    FROM or_silver_all AS s
    LEFT JOIN or_class_xw AS x
        ON x.material = s.top_class
    WHERE s.substream = 'All substreams'
      AND s.row_type = 'leaf'
),

items_2016 AS (SELECT * FROM items WHERE year = 2016),
items_2023 AS (SELECT * FROM items WHERE year = 2023)

SELECT
    a.material AS material_2016,
    b.material AS material_2023,
    a.material_class AS class_2016,
    b.material_class AS class_2023,
    a.corr_pct AS pct_2016,
    b.corr_pct AS pct_2023,
    CASE
        WHEN a.name_key IS NULL THEN '2023 only'
        WHEN b.name_key IS NULL THEN '2016 only'
        WHEN a.material_class = b.material_class THEN 'same class'
        ELSE 'moved'
    END AS status
FROM items_2016 AS a
FULL JOIN items_2023 AS b
    ON a.name_key = b.name_key;
