# This project, explained plainly

Read this twice before an interview. Every part of the project is on this page. If a
question comes up that this page cannot answer, say "I did not build that part that way"
rather than guessing.

---

## 1. What the project is

At work I did quality check on editorial jobs. When something was wrong, it went into a
tracking sheet: which job, which editor, which client, what kind of error, how serious, when
it came in, when it was closed, how many times it came back.

The sheet had thousands of rows and it could not answer the three questions my manager asked
every week:

1. What is going wrong?
2. What is it costing us?
3. What do we fix first?

So I built the tool that answers them.

**One sentence for the interviewer:** "I took a quality-check log from an editorial team and
turned it into a dashboard that ranks what to fix by the hours it would save."

---

## 2. The four parts

### Part 1: the data (a Python script that invents a log)

**What it does.** `scripts/generate_logs.py` writes a spreadsheet of 7,194 rows pretending to
be a year of editorial quality check work: 3,601 jobs, 5,307 errors, 12 editors, 6 clients,
10 error types.

**Why it is invented.** I cannot put my employer's data on the internet, and I would not put
a client's name anywhere. So the project runs on simulated data and says so, in the README
and on the page itself. The method is real; the numbers are not.

**Why it is messy on purpose.** A real export is never clean. This one has duplicate rows,
three different date formats, error types in capitals, blank severities and rows where the
finish date is before the start date. If the data was clean, the cleaning step would have
nothing to do and would not be worth showing.

### Part 2: cleaning and loading (Python and SQL)

**What it does.** `scripts/clean_load.py` reads the messy file, fixes ten specific problems,
prints how many rows each fix touched, and loads the result into a small SQLite database.

**Why the counts matter.** "I cleaned the data" means nothing. "137 duplicate rows removed,
32 errors dropped for having no severity, 8 rows where the dates were swapped" is something
you can check.

**Why two tables, not one.** `jobs` holds the job: pages, deadline, finish date. `errors`
holds one row per error, pointing at its job. Pages belong to the job, not to each error, so
if pages sat on the error rows then "errors per 100 pages" would count the same 40 pages
three times and be wrong.

**Why a view.** `job_facts` is a saved query that adds turnaround days, whether the job was
late, and how many hours it cost. Every metric needs those, so they are calculated once in
one place instead of in every query.

### Part 3: the questions (seven small SQL files)

**What it does.** Each file in `sql/queries/` answers one question and has a comment at the
top saying what the formula is and how to change it.

| file | the question |
|---|---|
| `kpis.sql` | the six numbers at the top |
| `weekly_by_type.sql` | is each error type getting worse week by week |
| `pareto_rework.sql` | where do the rework hours actually go |
| `turnaround_by_job_type.sql` | which kind of work is slow |
| `turnaround_by_editor.sql` | who is late, and how much work do they carry |
| `top_fixes.sql` | the three things to fix first |
| `trend_by_type.sql` | what is rising, ignoring types too small to trust |

**Why errors per 100 pages and not a count.** A 60-page typesetting job will always produce
more errors than a 10-page proof check. If I rank by count, the person handling the most
work looks the worst. Per 100 pages puts every job on the same scale.

**Why rework hours and not how often.** A type with 40 errors that each cost an hour is a
bigger problem than a type with 300 errors that take ten minutes and never come back.
Frequency tells you what is annoying. Hours tell you what is expensive.

**Why the median and not the average.** One job that sat for three weeks should not decide
the number that describes a normal job. SQLite has no median function, so the query ranks the
jobs by days and takes the middle one.

**Why the "what is rising" list has a minimum count.** A type with 60 errors can double by
accident. Types under 150 errors in the window are left out, because a list of noisy risers
is worse than no list.

### Part 4: the page (Streamlit)

**What it does.** `app.py` reads the SQL files, runs them, and draws the page. The first
screen answers the three questions in one sentence each. Under that: six numbers, three
charts, and the fix list with the hours each one would save.

**Why Streamlit.** It is one Python file and it gives a public link. Power BI needs a work
account to publish, and a stranger cannot open that.

**Why the SQL is in separate files and not inside `app.py`.** So a number can be checked and
changed without reading the page code. The page never calculates a metric itself.

---

## 3. Four questions an interviewer will ask

**Q: "Is this real data?"**
No. It is simulated, and the page says so at the top. I could not use employer data. What is
real is the method: the categories, the mess in the raw file, and the three decisions about
how to measure. I wrote the generator so it has known patterns buried in it, so I can check
the dashboard finds them.

**Q: "Why errors per 100 pages instead of a count?"**
Because a count punishes whoever handles the most work. A 60-page job produces more errors
than a 10-page job no matter who does it. Dividing by pages makes the jobs comparable, and it
means a heavy week does not look like a bad week.

**Q: "Why rank the fixes by rework hours and not by how many errors there are?"**
Because the most frequent error is usually the cheapest one. Spelling is frequent and takes
minutes. Metadata errors are rare and cost an hour each. If I ranked by count, the list would
send the team after the wrong thing. Hours is what the team is actually spending.

**Q: "What is the weakest part of this?"**
Three things. Turnaround is in calendar days, so it includes weekends and mixes queue time
with working time. The hours saved is an assumption, not a measurement: I assume we can halve
the rework, and the page says that. And the 90-day comparison is a window, not a trend, so a
type can look like it is rising when it is only noisy, which is why the weekly chart and the
minimum count are there.

**Q (if asked to change something live):** "Add a filter for one client." Say: the queries
already take a `:client` parameter and every one of them has the same line,
`(:client = 'ALL' OR client_code = :client)`. Adding another filter is copying that line with
a new parameter, and the same pattern covers the other changes an interviewer tends to ask
for: a shorter date window, a `HAVING` on small error types, a different ranking, a new KPI.

---

## 4. What I would say I built

- A Python script that generates a realistic messy log.
- A cleaning step that reports every change it makes, row by row.
- A two-table SQLite database with a view that holds the derived facts.
- Seven SQL queries, each answering one question, each with its formula written down.
- A Streamlit dashboard whose first screen answers three questions in three sentences.
- A one-page Power BI version of the same data, for teams that use Power BI.

That is the whole project. Nothing in it is a framework, and I can explain every line.
