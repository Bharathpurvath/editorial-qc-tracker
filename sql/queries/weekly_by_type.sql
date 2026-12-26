-- ============================================================================
-- WEEKLY ERROR RATE BY TYPE
--
-- Question: is each kind of error getting worse week by week, or is the team
-- just handling more pages?
--
-- Rate, not count: errors of this type that week / pages received that week * 100.
-- The pages come from the jobs table, so a big week does not look like a bad week.
--
-- CHANGE THIS: swap the week for the month by replacing
--   strftime('%Y-%W', ...)  with  substr(..., 1, 7)
-- ============================================================================
WITH filtered AS (
    SELECT * FROM job_facts
    WHERE date_received BETWEEN :start AND :end
      AND (:client = 'ALL' OR client_code = :client)
),
pages_per_week AS (
    SELECT strftime('%Y-%W', date_received) AS week, SUM(pages) AS pages
    FROM filtered
    GROUP BY week
),
errors_per_week AS (
    SELECT strftime('%Y-%W', j.date_received) AS week,
           e.error_type,
           COUNT(*)                           AS errors
    FROM errors e
    JOIN filtered j ON j.job_id = e.job_id
    GROUP BY week, e.error_type
)
SELECT
    e.week,
    e.error_type,
    e.errors,
    p.pages,
    ROUND(100.0 * e.errors / NULLIF(p.pages, 0), 2) AS errors_per_100_pages
FROM errors_per_week e
JOIN pages_per_week p ON p.week = e.week
ORDER BY e.week, e.errors DESC;
