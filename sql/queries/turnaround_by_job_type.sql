-- ============================================================================
-- TURNAROUND BY JOB TYPE
--
-- Question: which kind of work is slow, and which misses its promise?
--
-- Median, not average: one job that sat for three weeks should not move the
-- number that describes a normal job.
--
-- CHANGE THIS: add GROUP BY client_code to the CTEs and the final SELECT to see
-- the same table split by client.
-- ============================================================================
WITH filtered AS (
    SELECT * FROM job_facts
    WHERE date_received BETWEEN :start AND :end
      AND (:client = 'ALL' OR client_code = :client)
),
ranked AS (
    SELECT job_type, turnaround_days AS d,
           ROW_NUMBER() OVER (PARTITION BY job_type ORDER BY turnaround_days) AS rn,
           COUNT(*)     OVER (PARTITION BY job_type)                          AS n
    FROM filtered
    WHERE turnaround_days IS NOT NULL
),
medians AS (
    SELECT job_type,
           AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN d END) AS median_days
    FROM ranked
    GROUP BY job_type
),
totals AS (
    SELECT job_type,
           COUNT(*)                                          AS jobs,
           SUM(pages)                                        AS pages,
           ROUND(AVG(turnaround_days), 1)                    AS avg_days,
           ROUND(100.0 * AVG(is_late), 1)                    AS pct_late
    FROM filtered
    GROUP BY job_type
)
SELECT t.job_type, t.jobs, t.pages, t.avg_days,
       ROUND(m.median_days, 1) AS median_days, t.pct_late
FROM totals t
JOIN medians m ON m.job_type = t.job_type
ORDER BY m.median_days DESC;
