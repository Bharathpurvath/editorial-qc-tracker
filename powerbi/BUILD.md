# The one-page Power BI version

Power BI is the second artefact. The Streamlit page is the public link; this is for a
team that already lives in Power BI and wants the same five numbers in a `.pbix`.

**Status: build sheet only.** The `.pbix` file is a proprietary binary that cannot be
created outside the Power BI desktop app, so this folder holds the data and the exact
build steps instead of a finished file. Building it from this sheet takes about 15
minutes. Add the `.pbix` and screenshots to `powerbi/` when it is done.

## What is in this folder

| file | what it is |
|---|---|
| `qc_powerbi_export.csv` | the whole dataset as one flat table, one row per error, job attributes repeated. 7,028 rows |
| `BUILD.md` | this sheet |

## Step 1: load the data

1. Open Power BI Desktop, then **Get data > Text/CSV**, choose `qc_powerbi_export.csv`.
2. Check the column types: `pages`, `fix_hours`, `rework_count`, `rework_hours` are
   numbers; `date_received`, `date_due`, `date_fixed` are dates.
3. Rows where `error_type` is empty are jobs that passed with no error. **Keep them** -
   they are what first-pass yield is measured from.

## Step 2: the five measures

Create each one with **New measure**. The DAX is short on purpose.

```dax
Errors = COUNTROWS ( FILTER ( qc, qc[error_type] <> BLANK () ) )

Pages = SUMX ( VALUES ( qc[job_id] ), MAX ( qc[pages] ) )

Errors per 100 pages = DIVIDE ( [Errors], [Pages] ) * 100

Jobs = DISTINCTCOUNT ( qc[job_id] )

Jobs with no error =
CALCULATE ( [Jobs], FILTER ( VALUES ( qc[job_id] ), CALCULATE ( [Errors] ) = 0 ) )

First-pass yield = DIVIDE ( [Jobs with no error], [Jobs] )

Rework hours = SUM ( qc[rework_hours] )

Jobs with rework =
CALCULATE ( [Jobs], FILTER ( VALUES ( qc[job_id] ), CALCULATE ( SUM ( qc[rework_hours] ) ) > 0 ) )

Rework rate = DIVIDE ( [Jobs with rework], [Jobs] )

Turnaround days =
AVERAGEX (
    FILTER ( VALUES ( qc[job_id] ), NOT ISBLANK ( CALCULATE ( MAX ( qc[date_fixed] ) ) ) ),
    CALCULATE ( MAX ( qc[date_fixed] ) ) - CALCULATE ( MAX ( qc[date_received] ) )
)

Median turnaround =
MEDIANX (
    FILTER ( VALUES ( qc[job_id] ), NOT ISBLANK ( CALCULATE ( MAX ( qc[date_fixed] ) ) ) ),
    CALCULATE ( MAX ( qc[date_fixed] ) ) - CALCULATE ( MAX ( qc[date_received] ) )
)

Late jobs =
CALCULATE (
    [Jobs],
    FILTER (
        VALUES ( qc[job_id] ),
        VAR fixed = CALCULATE ( MAX ( qc[date_fixed] ) )
        VAR due = CALCULATE ( MAX ( qc[date_due] ) )
        RETURN ( NOT ISBLANK ( fixed ) && fixed > due )
            || ( ISBLANK ( fixed ) && due < TODAY () )
    )
)

Pct late = DIVIDE ( [Late jobs], [Jobs] )

Hours saved per month = [Rework hours] / 3 * 0.5
```

`Hours saved per month` assumes a 3-month window and a halving of rework. Change the
`3` to match the period on the page, and say so when you present it.

## Step 3: the page layout (one page, top to bottom)

1. **Three cards across the top**, each a text box with a measure inside:
   - *What is going wrong* - biggest error type by `[Errors]`, and the one with the
     biggest increase in the last 90 days.
   - *What it costs* - `[Rework hours]` and `[Rework rate]`.
   - *What to fix first* - the three types with the highest `[Rework hours]`.
2. **KPI row:** `[First-pass yield]`, `[Rework rate]`, `[Errors per 100 pages]`,
   `[Median turnaround]`, `[Pct late]`.
3. **Line chart:** weekly `[Errors per 100 pages]` by `error_type`, top five types.
   Put `date_received` on a week hierarchy on the axis.
4. **Pareto:** bar chart of `[Rework hours]` by `error_type`, sorted descending, with
   a line on a secondary axis showing the running percentage. In Power BI that is one
   bar chart plus one line chart in a Line and clustered column chart visual, with the
   cumulative measure added as a line.
5. **Two bar charts side by side:** `[Median turnaround]` by `job_type`, and
   `[Pct late]` by `editor`, with `[Jobs]` in the tooltip.
6. **Table:** the top three error types with errors, serious errors, hours per fix,
   rework hours and hours saved per month.

## Step 4: what to say about it

The Power BI version and the Streamlit version answer the same questions from the same
data. The difference is the tool the team already has. Keep the measures identical, or
the two pages will disagree and the first question in the interview will be why.

## Screenshots to add

- `powerbi/screenshots/page-desktop.png` - the full one-page report at 1280 wide
- `powerbi/screenshots/page-mobile.png` - the same page in the Power BI mobile layout
- `powerbi/screenshots/top-three.png` - the fix table, close enough to read
