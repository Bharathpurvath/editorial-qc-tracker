-- ============================================================================
-- WHICH ERROR TYPES ARE RISING
--
-- Question: of everything going wrong, what is getting worse?
--
-- The window is split in half. Each type's count in the second half is compared
-- with its count in the first half. :mid is the date in the middle, worked out in
-- app.py and passed in, so this query stays readable.
--
-- HAVING COUNT(*) >= 150 is the important line. A type with 60 errors can
-- "double" on noise alone, and a list of noisy risers is worse than no list.
-- 150 is roughly 5% of the errors in a 90-day window. Lower it if you filter to
-- one small client and the table comes back empty.
--
-- CHANGE THIS: raise 150 to 300 to be stricter, or change the ORDER BY to
-- change_pct ASC to find what is improving.
-- ============================================================================
WITH filtered AS (
    SELECT * FROM job_facts
    WHERE date_received BETWEEN :start AND :end
      AND (:client = 'ALL' OR client_code = :client)
)
SELECT
    e.error_type,
    COUNT(*)                                                    AS errors,
    SUM(CASE WHEN j.date_received <  :mid THEN 1 ELSE 0 END)     AS first_half,
    SUM(CASE WHEN j.date_received >= :mid THEN 1 ELSE 0 END)     AS second_half,
    ROUND(100.0 * (
        SUM(CASE WHEN j.date_received >= :mid THEN 1 ELSE 0 END)
      - SUM(CASE WHEN j.date_received <  :mid THEN 1 ELSE 0 END)
    ) / NULLIF(SUM(CASE WHEN j.date_received < :mid THEN 1 ELSE 0 END), 0), 0) AS change_pct
FROM errors e
JOIN filtered j ON j.job_id = e.job_id
GROUP BY e.error_type
HAVING COUNT(*) >= 150
ORDER BY change_pct DESC;
