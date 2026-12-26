-- ============================================================================
-- KPI STRIP: the five numbers at the top of the page, for the chosen window.
--
-- Every number here is a formula you should be able to say out loud:
--
--   errors per 100 pages = errors / pages * 100
--       Per 100 pages, not raw counts, because a raw count punishes whoever
--       handles the most work.
--   first-pass yield     = % of jobs that passed quality check with no error
--   rework rate          = % of jobs that needed at least one fix redone
--   median turnaround    = the middle job's days, received to delivered
--   90th percentile      = the job that only 1 in 10 is slower than
--   % late               = % of jobs due in the window that missed their date
--
-- CHANGE THIS: to add a new KPI, add a line to the last SELECT, for example
--   ROUND(AVG(agg.jobs), 0)  -- or any other SUM / AVG over the filtered rows.
-- ============================================================================
WITH filtered AS (
    SELECT *
    FROM job_facts
    WHERE date_received BETWEEN :start AND :end
      AND (:client = 'ALL' OR client_code = :client)
),
-- SQLite has no median() function, so rank the rows and pick the middle one.
ranked AS (
    SELECT turnaround_days AS d,
           ROW_NUMBER() OVER (ORDER BY turnaround_days) AS rn,
           COUNT(*)     OVER ()                         AS n
    FROM filtered
    WHERE turnaround_days IS NOT NULL
),
agg AS (
    SELECT
        COUNT(*)                                                      AS jobs,
        SUM(pages)                                                    AS pages,
        SUM(error_count)                                              AS errors,
        SUM(CASE WHEN rework_hours > 0 THEN 1 ELSE 0 END)             AS reworked_jobs,
        SUM(rework_hours)                                             AS rework_hours,
        AVG(first_pass) * 100.0                                       AS fpy,
        SUM(CASE WHEN is_late = 1
                   OR (date_fixed IS NULL AND date_due < :as_of)
                 THEN 1 ELSE 0 END)                                   AS late_jobs,
        SUM(CASE WHEN date_due <= :as_of THEN 1 ELSE 0 END)           AS due_jobs
    FROM filtered
)
SELECT
    agg.jobs,
    agg.pages,
    agg.errors,
    ROUND(100.0 * agg.errors / NULLIF(agg.pages, 0), 2)               AS errors_per_100_pages,
    ROUND(agg.fpy, 1)                                                 AS first_pass_yield_pct,
    ROUND(100.0 * agg.reworked_jobs / NULLIF(agg.jobs, 0), 1)         AS rework_rate_pct,
    ROUND(agg.rework_hours, 0)                                        AS rework_hours,
    ROUND((SELECT AVG(d) FROM ranked
           WHERE rn IN ((n + 1) / 2, (n + 2) / 2)), 1)                AS median_turnaround_days,
    (SELECT MAX(CASE WHEN rn = CAST(0.9 * n + 0.999 AS INTEGER) THEN d END)
       FROM ranked)                                                   AS p90_turnaround_days,
    ROUND(100.0 * agg.late_jobs / NULLIF(agg.due_jobs, 0), 1)         AS pct_late
FROM agg;
