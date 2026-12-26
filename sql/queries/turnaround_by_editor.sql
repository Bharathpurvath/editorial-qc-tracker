-- ============================================================================
-- TURNAROUND BY EDITOR, WITH JOB COUNTS
--
-- Question: who is late, and how much work do they carry?
--
-- The job count sits next to the number on purpose. An editor with 40 jobs and
-- 20% late is a different problem from one with 300 jobs and 20% late.
--
-- CHANGE THIS: change the ORDER BY to pct_late DESC to rank by lateness instead
-- of by speed.
-- ============================================================================
WITH filtered AS (
    SELECT * FROM job_facts
    WHERE date_received BETWEEN :start AND :end
      AND (:client = 'ALL' OR client_code = :client)
),
ranked AS (
    SELECT editor, turnaround_days AS d,
           ROW_NUMBER() OVER (PARTITION BY editor ORDER BY turnaround_days) AS rn,
           COUNT(*)     OVER (PARTITION BY editor)                          AS n
    FROM filtered
    WHERE turnaround_days IS NOT NULL
),
medians AS (
    SELECT editor,
           AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN d END) AS median_days
    FROM ranked
    GROUP BY editor
),
totals AS (
    SELECT editor,
           COUNT(*)                            AS jobs,
           SUM(pages)                          AS pages,
           SUM(error_count)                    AS errors,
           ROUND(100.0 * AVG(is_late), 1)      AS pct_late
    FROM filtered
    GROUP BY editor
)
SELECT t.editor, t.jobs, t.pages, t.errors,
       ROUND(100.0 * t.errors / NULLIF(t.pages, 0), 2) AS errors_per_100_pages,
       ROUND(m.median_days, 1) AS median_days,
       t.pct_late
FROM totals t
JOIN medians m ON m.editor = t.editor
ORDER BY t.pct_late DESC;
