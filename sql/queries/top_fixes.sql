-- ============================================================================
-- THE TOP THREE THINGS TO FIX
--
-- This is the query that makes the page an analysis instead of a chart.
--
-- Ranked by REWORK HOURS, not by how often the error happens. Frequency tells you
-- what is annoying. Hours tell you what is expensive. A type with 40 errors that
-- each cost an hour of rework is a bigger problem than a type with 300 errors
-- that never come back.
--
-- Hours saved is an assumption, and it is stated out loud on the page:
-- if we halve this type's rework, we get back half its rework hours.
--   hours saved per month = rework hours / months in window * 0.5
--
-- CHANGE THIS: change 0.5 to 0.7 to model a more ambitious fix, or add
--   HAVING COUNT(*) > 20
-- to the per_type CTE to leave out the rare types.
-- ============================================================================
WITH filtered AS (
    SELECT * FROM job_facts
    WHERE date_received BETWEEN :start AND :end
      AND (:client = 'ALL' OR client_code = :client)
),
per_type AS (
    SELECT e.error_type,
           COUNT(*)                                            AS errors,
           SUM(CASE WHEN e.severity IN ('Critical', 'Major') THEN 1 ELSE 0 END) AS serious_errors,
           ROUND(AVG(e.fix_hours), 2)                          AS avg_fix_hours,
           SUM(e.rework_hours)                                 AS rework_hours,
           SUM(CASE WHEN e.rework_count > 0 THEN 1 ELSE 0 END)  AS reworked_errors
    FROM errors e
    JOIN filtered j ON j.job_id = e.job_id
    GROUP BY e.error_type
)
SELECT
    error_type,
    errors,
    serious_errors,
    ROUND(100.0 * serious_errors / errors, 0)        AS serious_pct,
    avg_fix_hours,
    reworked_errors,
    ROUND(rework_hours, 1)                           AS rework_hours,
    ROUND(rework_hours / :months * 0.5, 1)           AS hours_saved_per_month
FROM per_type
ORDER BY rework_hours DESC
LIMIT 3;
