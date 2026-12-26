-- The database has two tables and one view.
--
--   jobs    one row per editorial job. This is the unit of work: it has pages,
--           a deadline and a finish date.
--   errors  one row per error found on a job. A job with three errors has three
--           rows here, all pointing at the same job_id.
--
-- Two tables, not one, because pages and deadlines belong to the JOB, not to each
-- error. If pages sat on every error row, "errors per 100 pages" would count the
-- same 40 pages three times and be wrong.

DROP VIEW  IF EXISTS job_facts;
DROP TABLE IF EXISTS errors;
DROP TABLE IF EXISTS jobs;

CREATE TABLE jobs (
    job_id        TEXT PRIMARY KEY,
    job_type      TEXT    NOT NULL,   -- Typesetting / Copyedit / Proof check / Figure QA / XML tagging
    editor_id     TEXT    NOT NULL,
    editor        TEXT    NOT NULL,
    client_code   TEXT    NOT NULL,
    pages         INTEGER NOT NULL,   -- how big the job was
    date_received TEXT    NOT NULL,   -- the day the work came in (YYYY-MM-DD)
    date_due      TEXT    NOT NULL,   -- the promised delivery day
    date_fixed    TEXT                -- the day it was delivered. Empty = still open
);

CREATE TABLE errors (
    error_id     INTEGER PRIMARY KEY,
    job_id       TEXT    NOT NULL REFERENCES jobs(job_id),
    error_type   TEXT    NOT NULL,    -- which rule was broken
    severity     TEXT    NOT NULL,    -- Critical / Major / Minor
    fix_hours    REAL    NOT NULL,    -- hours of work to put this right
    rework_count INTEGER NOT NULL,    -- how many times the fix came back
    rework_hours REAL    NOT NULL     -- extra hours the rework cost. 0 if none
);

CREATE INDEX idx_errors_job ON errors (job_id);
CREATE INDEX idx_jobs_received ON jobs (date_received);

-- A view is a saved query that you can read like a table. It adds the four things
-- that every metric needs and that are easy to get wrong: how long the job took,
-- whether it was late, how many errors it had, and how many hours it cost.
CREATE VIEW job_facts AS
SELECT
    j.job_id,
    j.job_type,
    j.editor_id,
    j.editor,
    j.client_code,
    j.pages,
    j.date_received,
    j.date_due,
    j.date_fixed,
    -- turnaround in whole days, or empty while the job is still open
    CAST(julianday(j.date_fixed) - julianday(j.date_received) AS INTEGER) AS turnaround_days,
    -- 1 = missed the deadline, 0 = on time, empty = still open
    CASE WHEN j.date_fixed IS NULL THEN NULL
         WHEN julianday(j.date_fixed) > julianday(j.date_due) THEN 1
         ELSE 0 END AS is_late,
    -- how many errors were logged against this job
    (SELECT COUNT(*) FROM errors e WHERE e.job_id = j.job_id) AS error_count,
    (SELECT COALESCE(SUM(e.fix_hours), 0)    FROM errors e WHERE e.job_id = j.job_id) AS fix_hours,
    (SELECT COALESCE(SUM(e.rework_hours), 0) FROM errors e WHERE e.job_id = j.job_id) AS rework_hours,
    -- 1 = the job passed quality check with nothing to fix
    CASE WHEN (SELECT COUNT(*) FROM errors e WHERE e.job_id = j.job_id) = 0
         THEN 1 ELSE 0 END AS first_pass
FROM jobs j;
