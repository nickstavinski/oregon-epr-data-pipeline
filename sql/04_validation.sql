-- Thirteen checks; the build fails if any check fails.
-- Each check returns a name, pass/fail and a detail value.
CREATE OR REPLACE TABLE qa_checks AS

WITH
-- Largest gap from 1 between the item sums of each sheet
leaf_gap_2023 AS (
    SELECT MAX(ABS(leaf_sum - 1)) AS gap
    FROM (
        SELECT SUM(corr_pct) AS leaf_sum
        FROM or_silver
        WHERE row_type = 'leaf'
        GROUP BY sheet
    )
),

leaf_gap_2016 AS (
    SELECT MAX(ABS(leaf_sum - 1)) AS gap
    FROM (
        SELECT SUM(corr_pct) AS leaf_sum
        FROM or_silver_all
        WHERE year = 2016
          AND row_type = 'leaf'
        GROUP BY sheet
    )
),

-- Substream tons as a ratio of statewide tons (rounded, so the detail
-- does not change with summation order)
substream_tons AS (
    SELECT DISTINCT year, substream, substream_kind, substream_total_tons
    FROM or_silver_all
),

tons_ratio AS (
    SELECT
        s.year,
        s.substream_kind,
        ROUND(SUM(s.substream_total_tons) / MAX(t.substream_total_tons), 6)
            AS ratio
    FROM substream_tons AS s
    JOIN substream_tons AS t
        ON t.year = s.year
       AND t.substream_kind = 'total'
    WHERE s.substream_kind IN ('collection', 'season')
    GROUP BY s.year, s.substream_kind
),

-- Statewide scope shares
statewide_scope AS (
    SELECT scope, corr_pct, clean_tons
    FROM mart_or_scope
    WHERE substream = 'All substreams'
),

-- Estimates inside their published 90% intervals (published to
-- 0.01 pt, so allow 0.006 pt)
inside_interval AS (
    SELECT
        AVG(CAST(corr_pct BETWEEN corr_lo - 6e-5 AND corr_hi + 6e-5 AS INT))
            AS share
    FROM or_silver
    WHERE corr_lo IS NOT NULL
      AND corr_hi IS NOT NULL
),

-- California plastic detail minus the plastic class total
ca_plastic_gap AS (
    SELECT
        (SELECT SUM(est_tons) FROM stg_wcs_2021 WHERE level = 'plastic')
        - (SELECT est_tons FROM stg_wcs_2021 WHERE material = 'Plastic')
            AS gap
),

-- Every source id cited in the data tables
cited_sources AS (
    SELECT UNNEST(string_split(source_id, ';')) AS source_id
    FROM stg_wcs_2021
    UNION ALL
    SELECT UNNEST(string_split(source_id, ';'))
    FROM stg_oregon_fees
)

SELECT
    'OR leaves sum to 1 in every sheet (corrected)' AS check_name,
    gap < 1e-6 AS passed,
    CAST(gap AS VARCHAR) AS detail
FROM leaf_gap_2023

UNION ALL
SELECT
    'OR top-level classes sum to 1 (statewide)',
    ABS(SUM(corr_pct) - 1) < 1e-6,
    CAST(SUM(corr_pct) AS VARCHAR)
FROM mart_or_classes
WHERE substream = 'All substreams'

UNION ALL
SELECT
    'OR collection substreams add to statewide tons (+/-0.1%)',
    ABS(ratio - 1) < 1e-3,
    CAST(ratio AS VARCHAR)
FROM tons_ratio
WHERE year = 2023
  AND substream_kind = 'collection'

UNION ALL
SELECT
    'OR cold + warm tons add to statewide tons (+/-0.1%)',
    ABS(ratio - 1) < 1e-3,
    CAST(ratio AS VARCHAR)
FROM tons_ratio
WHERE year = 2023
  AND substream_kind = 'season'

UNION ALL
SELECT
    'OR RMA-covered + not covered = packaging + products '
    || '+ non-manufactured (+/-0.1 pt)',
    ABS(
        SUM(corr_pct) FILTER (WHERE scope IN ('RMA-covered', 'Not covered'))
        - SUM(corr_pct) FILTER (
            WHERE scope IN ('Packaging', 'Products', 'Non-manufactured')
        )
    ) < 1e-3,
    'RMA + not = ' || CAST(
        SUM(corr_pct) FILTER (WHERE scope IN ('RMA-covered', 'Not covered'))
        AS VARCHAR
    )
FROM statewide_scope

UNION ALL
SELECT
    'OR estimates inside their 90% intervals '
    || '(published to 0.01 pt; >=99.5%)',
    share >= 0.995,
    CAST(share AS VARCHAR)
FROM inside_interval

UNION ALL
SELECT
    'OR statewide covered tons match published figure (566,088 +/-1)',
    ABS(clean_tons - 566088) <= 1,
    CAST(clean_tons AS VARCHAR)
FROM statewide_scope
WHERE scope = 'RMA-covered'

UNION ALL
SELECT
    'OR 2016 leaves sum to 1 in every sheet (corrected)',
    gap < 1e-6,
    CAST(gap AS VARCHAR)
FROM leaf_gap_2016

UNION ALL
SELECT
    'OR 2016 collection substreams add to statewide tons (+/-0.1%)',
    ABS(ratio - 1) < 1e-3,
    CAST(ratio AS VARCHAR)
FROM tons_ratio
WHERE year = 2016
  AND substream_kind = 'collection'

UNION ALL
SELECT
    'OR 2016 and 2023 mapped classes: all 10 present, each year sums to 1',
    COUNT(*) = 10
        AND ABS(SUM(pct_2016) - 1) < 1e-6
        AND ABS(SUM(pct_2023) - 1) < 1e-6,
    COUNT(*) || ' classes; '
    || '2016 sum ' || CAST(ROUND(SUM(pct_2016), 6) AS VARCHAR) || ', '
    || '2023 sum ' || CAST(ROUND(SUM(pct_2023), 6) AS VARCHAR)
FROM mart_or_trend_classes

UNION ALL
SELECT
    'CA 2021 class tons add to the published statewide total, '
    || '39,878,983 (+/-10 tons)',
    ABS(SUM(est_tons) - 39878983) <= 10,
    CAST(SUM(est_tons) AS VARCHAR)
FROM stg_wcs_2021
WHERE level = 'class'

UNION ALL
SELECT
    'CA 2021 plastic detail tons add to the plastic class (+/-10 tons)',
    ABS(gap) <= 10,
    CAST(gap AS VARCHAR)
FROM ca_plastic_gap

UNION ALL
SELECT
    'every source_id in the data tables exists in sources.csv',
    NOT EXISTS (
        SELECT 1
        FROM cited_sources
        WHERE source_id NOT IN (SELECT source_id FROM stg_sources)
    ),
    'all ids resolved';
