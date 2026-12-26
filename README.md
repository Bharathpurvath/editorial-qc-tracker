# Editorial QC Tracker

An editorial quality-check operation produces one row every time something is wrong:
which job, which editor, which client, what kind of error, how serious, how many hours it
took to fix, whether the fix had to be redone, and whether the job hit its date.

Kept in a spreadsheet, that log answers nothing. This turns it into the three questions a
QC lead is actually asked on a Monday: **what is going wrong, what does it cost, and what
do we fix first.**

**Live dashboard:** https://editorial-qc-tracker.streamlit.app

> **The data is simulated.** Every job, page count, editor, client and hour in this repo
> was invented by `scripts/generate_logs.py`. Nothing comes from a real employer, client or
> rulebook, and the error categories are plain editorial ones written for this project. The
> patterns planted in the data are listed at the bottom of this file.

## The problem

Editorial QC is measured in error counts, and error counts lie. They punish whoever handles
the most work, they hide the difference between an error that takes ten minutes and one that
takes four hours, and they cannot tell you whether a type of error is getting worse or
whether the team is simply taking on more pages.

Three decisions fix that, and they are the whole idea of this project:

1. **Measure errors per 100 pages, not raw counts.** A 60-page typesetting job will always
   produce more errors than a 10-page proof check. Per 100 pages puts them on the same scale.
2. **Measure cost in rework hours, not frequency.** A type with 40 errors that each cost an
   hour of rework is a bigger problem than a type with 300 errors that never come back.
3. **Rank the fixes by hours saved.** Not by how annoying the error is. That is what makes
   this an analysis instead of a chart.

## Findings from the simulated data

- **Reference / Citation is the biggest and fastest-worsening problem.** 1,008 errors over the
  year, about 1.4 per 100 pages in the last 90 days, and rising every month.
- **It is also the most expensive type to rework** (about 53 rework hours in the last 90 days,
  27% of all rework hours in that window).
- **Metadata / DOI is small but serious:** 124 errors in 90 days, but 62% of them are Critical
  or Major, and it costs the second-most rework hours.
- **Style guide deviation spiked after the style guide changed in September** (131 errors that
  month against a baseline near 50), and has been falling back since.
- **Spelling collapsed in June** when a spell-checker was switched on, and stayed down.
- **Proof check is the type of work that misses its date most** (25.7% late against 7.1% for
  XML tagging), because its promise is only one day.
- **First-pass yield is 48.6%**: about half of all jobs need no fix at all.

## How it works

```
scripts/generate_logs.py     invents a messy export      -> data/raw_jobs.csv
scripts/clean_load.py        cleans it, loads SQLite     -> data/qc.db
sql/schema.sql               two tables + one view
sql/queries/*.sql            seven small queries, one per question
app.py                       Streamlit page, reads the queries -> the dashboard
```

Run it locally:

```bash
python3 scripts/generate_logs.py     # 1. invent the log
python3 scripts/clean_load.py        # 2. clean it and load the database
streamlit run app.py                 # 3. open the dashboard
```

Only Python is needed. `pip install -r requirements.txt` for Streamlit.

## Data dictionary

**jobs** - one row per editorial job, the unit of work.

| column | meaning |
|---|---|
| `job_id` | job number |
| `job_type` | Typesetting / Copyedit / Proof check / Figure QA / XML tagging |
| `editor_id`, `editor` | who did the work |
| `client_code` | which client's rulebook applied (code only, never a name) |
| `pages` | size of the job, used for every per-100-pages measure |
| `date_received` | the day the work came in |
| `date_due` | the promised delivery day |
| `date_fixed` | the day it was delivered. Empty means still open |

**errors** - one row per error found. A job with three errors has three rows here.

| column | meaning |
|---|---|
| `error_id` | auto number |
| `job_id` | which job it was found on |
| `error_type` | which rule was broken |
| `severity` | Critical / Major / Minor |
| `fix_hours` | hours of work to put it right |
| `rework_count` | how many times the fix came back |
| `rework_hours` | extra hours the redo cost. 0 if it never came back |

**job_facts** (a view, not a table) adds `turnaround_days`, `is_late`, `error_count`,
`fix_hours`, `rework_hours` and `first_pass` to every job, so no query has to rebuild them.

## Metric formulas

| metric | formula |
|---|---|
| Errors per 100 pages | `errors / pages * 100` |
| First-pass yield | jobs with zero errors / all jobs * 100 |
| Rework rate | jobs with at least one redone fix / all jobs * 100 |
| Turnaround | `date_fixed - date_received`, in calendar days |
| Median turnaround | the middle job after sorting by days |
| 90th percentile | the value only 1 job in 10 goes above |
| Missed deadline | jobs late or still open past due / jobs due * 100 |
| Rework hours | `rework_hours` summed. The original `fix_hours` are counted separately |
| Hours saved per month | rework hours / months in the period * 0.5 |

The 0.5 is an assumption, stated on the page: it means "if we can halve the rework in this
type". It is not measured.

## Cleaning rules and what each one changed

`scripts/clean_load.py` counts what each rule changed and prints those counts when it runs.
The table below is its last run, with the date-format, whitespace and error-type counts
read the same way off `data/raw_jobs.csv`:

| rule | rows affected |
|---|---|
| Rows read from the export | 7,194 |
| Duplicate rows dropped (the export contains rows twice) | 137 |
| **Rows left to clean** | **7,057** |
| Rows with a date in one of the other two formats (`04/03/2026`, `4-Mar-2026`), parsed back | 4,658 |
| Rows with an unreadable date dropped | 0 |
| Rows where the finish date came before the start date, swapped back | 8 |
| Editor names with trailing spaces trimmed | 663 |
| Error types with stray capitals or extra spaces normalised (30 spellings of 10 categories) | 517 |
| Error types that matched no known category | 0 |
| Rows with no error kept as jobs (these are the jobs that passed) | 1,718 |
| Errors with a blank severity dropped (cannot be weighted) | 32 |
| Blank client codes labelled `CLT-UNKNOWN` | 25 |
| Blank rework counts filled with 0 | 259 |
| Rows with a blank page count, dropped or filled | 0 |
| Rework-hour values stored as text, parsed back to numbers | 0 |
| **Jobs loaded** | **3,601** |
| **Error rows loaded** | **5,307** |

The rows add up: 7,057 left to clean, less the 1,718 rows that carried no error and the
32 errors with no severity, leaves 5,307 error rows spread across 3,601 jobs. The last two
checks came back empty and are listed anyway, so the log shows they were checked rather
than skipped: no row in this export is missing a page count, and no rework-hours value
arrived as text.

## Assumptions and limits

- **The data is simulated, so every finding here is a finding about the simulation.** The
  method is the point; the numbers are not evidence about any real team.
- **Calendar days, not working hours.** Turnaround includes weekends. Work that lands on a
  Friday therefore looks slower, which is real, but it does not separate queue time from
  working time.
- **Hours saved is an assumption** (halving rework), not a measurement.
- **The 90-day comparison is a window, not a trend line.** A type can rise 20% in one window
  and fall in the next; the weekly chart is there to check that the window is not lying.
- **`date_due` is derived from a fixed promise per job type.** Real promises vary by contract.
- **Open jobs have no turnaround** until they close, so they are left out of median and p90.
- **Small types are excluded from the "what is rising" list** (fewer than 150 errors in the
  window), because a type with 60 errors can double on noise alone.
- **The editor comparison is unadjusted.** Each editor's job count is shown next to their
  lateness, and it matters: an editor carrying a few dozen jobs in the window is a small
  sample, so read their rate as indicative until they have enough work behind it to
  separate them. No adjustment has been made for the mix of job types or clients an editor
  handles, so an editor carrying harder work can look slower than they are.

## Patterns planted in the simulated data

So that the dashboard has something true to find, the generator plants these:

1. **Reference / Citation climbs all year**, then climbs faster from September as clients ask
   for a source on every factual claim. It ends as the biggest and slowest error type.
2. **Style guide deviation spikes in September** when style guide v4 went out (131 errors
   against a baseline near 50), then decays over the next three months.
3. **Spelling falls sharply in June** after a spell-checker was switched on.
4. **Critical errors are closed faster than minor ones** - an escalation rule visible in data.
5. **Rework concentrates in Critical and Major errors**, not in the small ones.
6. **One client's rulebook produces about 40% more errors per 100 pages** than the average.
7. **Proof check misses its date most often**, because its promise is one day.
8. **Jobs received on Friday and Saturday are later**, because work sits over the weekend.
9. **Editor speed varies** between about 0.8x and 1.2x, which shows up in lateness rather than
   in median turnaround.

## What I would do next

Working-day turnaround. A client-mix adjustment on the editor view so a hard client does not
look like a slow editor. And an upload step so a real export could be dropped in instead of
generated.
