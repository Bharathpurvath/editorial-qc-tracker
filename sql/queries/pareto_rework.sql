-- ============================================================================
-- PARETO OF REWORK HOURS BY ERROR TYPE
--
-- Question: where does the expensive work actually go?
--
-- Rework hours, not error counts, because one rare error that takes four hours
-- to fix costs more than fifty spelling errors that take ten minutes each.
--
-- The last column is the running total: the first row is the biggest, and the
-- cumulative column tells you how many types it takes to cover 80% of the hours.
-- That is what a Pareto chart is for.
--
-- CHANGE THIS: replace SUM(rework_hours) with SUM(fix_hours) to see total cost
-- instead of rework cost. The short_label CASE above is only for the chart axis.
-- ============================================================================
WITH filtered AS (
    SELECT * FROM job_facts
    WHERE date_received BETWEEN :start AND :end
      AND (:client = 'ALL' OR client_code = :client)
),
per_type AS (
    SELECT e.error_type,
           COUNT(*)                      AS errors,
           ROUND(AVG(e.fix_hours), 2)    AS avg_fix_hours,
           SUM(e.rework_hours)           AS rework_hours,
           SUM(CASE WHEN e.rework_count > 0 THEN 1 ELSE 0 END) AS reworked_errors
    FROM errors e
    JOIN filtered j ON j.job_id = e.job_id
    GROUP BY e.error_type
)
SELECT
    error_type,
    -- A short name for the chart axis. Long labels do not fit on a phone.
    CASE error_type
        WHEN 'Reference / Citation'    THEN 'Reference'
        WHEN 'Broken cross-reference'  THEN 'X-ref'
        WHEN 'Spelling'                THEN 'Spelling'
        WHEN 'Grammar / Syntax'        THEN 'Grammar'
        WHEN 'Missing alt text'        THEN 'Alt text'
        WHEN 'Table / Layout overflow' THEN 'Layout'
        WHEN 'Figure numbering'        THEN 'Figures'
        WHEN 'Metadata / DOI'          THEN 'Metadata'
        WHEN 'Style guide deviation'   THEN 'Style guide'
        WHEN 'Duplicate content'       THEN 'Duplicate'
    END                                                                    AS short_label,
    errors,
    avg_fix_hours,
    reworked_errors,
    ROUND(rework_hours, 1)                                                AS rework_hours,
    ROUND(100.0 * rework_hours / SUM(rework_hours) OVER (), 1)            AS pct_of_total,
    ROUND(100.0 * SUM(rework_hours) OVER (ORDER BY rework_hours DESC
                                          ROWS UNBOUNDED PRECEDING)
          / SUM(rework_hours) OVER (), 1)                                 AS cumulative_pct
FROM per_type
ORDER BY rework_hours DESC;
