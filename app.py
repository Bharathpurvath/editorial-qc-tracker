"""
THE DASHBOARD.

Run it locally:   streamlit run app.py
Public link:      deployed from this repo on Streamlit Community Cloud.

How this file is organised:
    1. setup          - page config, colours, a few helpers
    2. data           - read the SQL files and run them against data/qc.db
    3. first screen   - the three questions, answered in one sentence each
    4. KPI strip      - six numbers
    5. charts         - weekly rate, Pareto, turnaround
    6. top three      - the fix list with hours saved
    7. footnotes      - every formula, written out

The SQL is not in this file. It lives in sql/queries/ as seven small files, so each
number can be read, checked and changed on its own.
"""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

HERE = Path(__file__).parent
DB = HERE / "data" / "qc.db"
QUERIES = HERE / "sql" / "queries"

# If the database is missing, build it. The repo ships the database, but a fresh
# copy of the repo on a host like Streamlit Community Cloud may not have it, and
# this is what makes the first run work anywhere.
if not DB.exists():
    import subprocess
    import sys

    subprocess.run([sys.executable, "scripts/generate_logs.py"], cwd=HERE, check=True)
    subprocess.run([sys.executable, "scripts/clean_load.py"], cwd=HERE, check=True)

INK = "#16181d"
RED = "#b3261e"
GREEN = "#2f6f4f"
BLUE = "#1f5f8b"
GREY = "#8b91a0"

st.set_page_config(page_title="Editorial QC Tracker", page_icon="📄", layout="wide")


# ---------------------------------------------------------------------------
# 2. DATA
# ---------------------------------------------------------------------------
def run_sql(filename, params):
    """Read one .sql file from sql/queries and run it. Returns a DataFrame."""
    sql = (QUERIES / filename).read_text()
    conn = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


@st.cache_data(show_spinner=False)
def date_bounds():
    """The newest date in the log. The report is always 'as of' this date, not
    today, so the numbers do not drift as the calendar moves."""
    conn = sqlite3.connect(DB)
    row = conn.execute("SELECT MIN(date_received), MAX(date_received) FROM jobs").fetchone()
    conn.close()
    return row[0], row[1]


def client_list():
    conn = sqlite3.connect(DB)
    rows = [r[0] for r in conn.execute(
        "SELECT DISTINCT client_code FROM jobs ORDER BY client_code")]
    conn.close()
    return ["ALL"] + rows


first_date, as_of = date_bounds()

# ---------------------------------------------------------------------------
# SIDEBAR - the window and the client filter
# ---------------------------------------------------------------------------
st.sidebar.header("Report settings")

window = st.sidebar.radio(
    "Period",
    ["Last 90 days", "Full year"],
    help="Everything on the page is recalculated for the period you pick.",
)
if window == "Last 90 days":
    start = (date.fromisoformat(as_of) - timedelta(days=89)).isoformat()
else:
    start = first_date
end = as_of

client = st.sidebar.selectbox(
    "Client",
    client_list(),
    help="ALL means every client. Pick one to see that client alone.",
)

# the three dates and the window length every query needs
days_in_window = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
months_in_window = max(1.0, days_in_window / 30.44)
mid = (date.fromisoformat(start) + timedelta(days=days_in_window // 2)).isoformat()
params = {"start": start, "end": end, "as_of": as_of, "client": client,
          "months": months_in_window, "mid": mid}

st.sidebar.caption(
    f"{start} to {end}. The log stops on {end}, so that is the 'as of' date "
    "for every number here."
)

kpi = run_sql("kpis.sql", params).iloc[0]
top = run_sql("top_fixes.sql", params)

# ---------------------------------------------------------------------------
# HEADER
# ---------------------------------------------------------------------------
st.title("Editorial QC Tracker")
st.caption(
    "What is going wrong in an editorial quality-check operation, what it costs "
    "in rework hours, and what to fix first. **All data is simulated.** "
    "No client, editor or job in it is real."
)

# ---------------------------------------------------------------------------
# 3. FIRST SCREEN - three answers, in plain sentences
# ---------------------------------------------------------------------------
weekly = run_sql("weekly_by_type.sql", params)
by_type = (weekly.groupby("error_type", as_index=False)
           .agg(errors=("errors", "sum"))
           .sort_values("errors", ascending=False))

trend = run_sql("trend_by_type.sql", params)          # what is rising
riser = trend.iloc[0] if len(trend) else None

biggest = by_type.iloc[0]
biggest_rate = (weekly[weekly["error_type"] == biggest["error_type"]]
                ["errors_per_100_pages"].mean())
hours_per_month = kpi["rework_hours"] / months_in_window
saved_per_month = top["hours_saved_per_month"].sum()

period_label = ("the last 90 days" if window == "Last 90 days"
                else "the full year")
st.subheader(f"What {period_label} say" + ("" if window == "Last 90 days" else ""))

a1, a2, a3 = st.columns(3)
with a1:
    st.markdown("**What is going wrong**")
    st.markdown(
        f"{biggest['error_type']} is the biggest problem: **{biggest['errors']:,} errors**, "
        f"about {biggest_rate:.1f} per 100 pages."
        + (f" {riser['error_type']} is the one getting worse fastest, up "
           f"**{riser['change_pct']:.0f}%** between the two halves of the period."
           if riser is not None and riser["change_pct"] >= 15 else "")
    )
with a2:
    st.markdown("**What it costs in rework hours**")
    st.markdown(
        f"Fixes that had to be redone cost **{kpi['rework_hours']:,.0f} hours** in "
        f"this period, about **{hours_per_month:,.0f} hours a month**. "
        f"{kpi['rework_rate_pct']:.1f}% of jobs needed at least one fix redone."
    )
with a3:
    st.markdown("**What to fix first**")
    st.markdown(
        f"**{top.iloc[0]['error_type']}**, then {top.iloc[1]['error_type']} and "
        f"{top.iloc[2]['error_type']}. Between them, about "
        f"**{saved_per_month:.0f} hours a month** if their rework is halved."
    )

# ---------------------------------------------------------------------------
# 4. KPI STRIP
# ---------------------------------------------------------------------------
st.divider()


def kpi_tiles(items):
    """Six numbers in a grid that folds to two or three per row on a phone.
    st.metric stacks one per row on a narrow screen, which pushes the charts
    below the fold, so the tiles are plain HTML with a CSS grid."""
    tiles = "".join(
        f'<div class="kpi"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="kpi-help">{help_text}</div></div>'
        for label, value, help_text in items
    )
    st.markdown(
        f"""
        <style>
        .kpi-grid {{ display: grid; grid-template-columns: repeat(2, 1fr);
                     gap: 10px; margin: 4px 0 8px; }}
        @media (min-width: 720px) {{ .kpi-grid {{ grid-template-columns: repeat(6, 1fr); }} }}
        .kpi {{ border: 1px solid #e4e1d9; border-radius: 8px; padding: 10px 12px; background: #fff; }}
        .kpi-label {{ font-size: 11px; letter-spacing: .06em; text-transform: uppercase;
                      color: #8b91a0; font-weight: 600; }}
        .kpi-value {{ font-size: 24px; font-weight: 650; letter-spacing: -.02em; margin: 2px 0 1px;
                      color: #16181d; }}
        .kpi-help {{ font-size: 11.5px; color: #8b91a0; line-height: 1.35; }}
        </style>
        <div class="kpi-grid">{tiles}</div>
        """,
        unsafe_allow_html=True,
    )


kpi_tiles([
    ("First-pass yield", f"{kpi['first_pass_yield_pct']:.1f}%",
     "jobs passing with no error"),
    ("Rework rate", f"{kpi['rework_rate_pct']:.1f}%",
     "jobs with a fix redone"),
    ("Errors / 100 pages", f"{kpi['errors_per_100_pages']:.2f}",
     "per 100 pages, not raw counts"),
    ("Median turnaround", f"{kpi['median_turnaround_days']:.1f} d",
     "the middle job"),
    ("90th percentile", f"{kpi['p90_turnaround_days']:.0f} d",
     "1 job in 10 was slower"),
    ("Missed deadline", f"{kpi['pct_late']:.1f}%",
     "late or still open"),
])

# ---------------------------------------------------------------------------
# 5. CHARTS
# ---------------------------------------------------------------------------
st.divider()
st.subheader("Weekly error rate by type")
st.caption(
    "Errors per 100 pages received that week, for the five most common types. "
    "A rate, so a heavy week does not look like a bad week."
)
top5 = list(by_type.head(5)["error_type"])
chart_df = (weekly[weekly["error_type"].isin(top5)]
            .pivot_table(index="week", columns="error_type",
                         values="errors_per_100_pages", aggfunc="sum")
            .fillna(0).reset_index())
chart_df["week_label"] = "W" + chart_df["week"].astype(str).str[-2:]
long = chart_df.melt(id_vars=["week", "week_label"], var_name="error_type",
                     value_name="per_100_pages")
PALETTE = [RED, BLUE, GREEN, "#c98a00", "#7a5ea8"]
st.altair_chart(
    alt.Chart(long).mark_line(strokeWidth=2).encode(
        x=alt.X("week_label:N", title=None,
                axis=alt.Axis(labelAngle=-45, labelOverlap=True)),
        y=alt.Y("per_100_pages:Q", title="errors per 100 pages"),
        color=alt.Color("error_type:N", scale=alt.Scale(range=PALETTE), title=None,
                        legend=alt.Legend(orient="bottom", columns=2, labelLimit=220)),
        tooltip=["week_label", "error_type", alt.Tooltip("per_100_pages:Q", format=".2f")],
    ).properties(height=330),
    width="stretch",
)

st.divider()
st.subheader("Where the rework hours go")
st.caption(
    "Bars are rework hours per error type, biggest first. The line is the running "
    "total: when it crosses 80%, the types to its left are where the hours are. "
    "The six biggest types are drawn; the table has all ten."
)
pareto = run_sql("pareto_rework.sql", params)
# The chart shows the top six types so the labels stay readable on a phone.
# The table underneath still lists every type.
chart_pareto = pareto.head(6)
base = alt.Chart(chart_pareto)
bars = base.mark_bar(color=RED, size=24).encode(
    x=alt.X("short_label:N", sort="-y", title=None,
            axis=alt.Axis(labelAngle=-40, labelLimit=80, labelOverlap=False)),
    y=alt.Y("rework_hours:Q", title="rework hours"),
    tooltip=["error_type", "rework_hours", "errors", "avg_fix_hours"],
)
line = base.mark_line(color=INK, point=alt.OverlayMarkDef(size=45, filled=True),
                      strokeWidth=1.6).encode(
    x=alt.X("short_label:N", sort="-y"),
    y=alt.Y("cumulative_pct:Q", title=None),
)
st.altair_chart(
    alt.layer(bars, line).resolve_scale(y="independent")
    .properties(height=330)
    .configure(padding={"right": 18}),
    width="stretch",
)
st.dataframe(
    pareto[["error_type", "errors", "avg_fix_hours", "reworked_errors",
            "rework_hours", "cumulative_pct"]]
    .rename(columns={"error_type": "error type", "errors": "errors",
                     "avg_fix_hours": "hours per fix",
                     "reworked_errors": "fixes redone",
                     "rework_hours": "rework hours",
                     "cumulative_pct": "running %"}),
    hide_index=True, width="stretch",
)

st.divider()
st.subheader("Turnaround")
c1, c2 = st.columns(2)
with c1:
    st.caption("By job type. Median days, with how many jobs sit behind each bar.")
    jt = run_sql("turnaround_by_job_type.sql", params)
    st.altair_chart(
        alt.Chart(jt).mark_bar(color=BLUE).encode(
            y=alt.Y("job_type:N", sort="-x", title=None),
            x=alt.X("median_days:Q", title="median days"),
            tooltip=["job_type", "jobs", "median_days", "avg_days", "pct_late"],
        ).properties(height=26 * len(jt) + 60),
        width="stretch",
    )
    st.dataframe(jt[["job_type", "jobs", "median_days", "pct_late"]]
                 .rename(columns={"job_type": "type", "jobs": "jobs",
                                  "median_days": "median days", "pct_late": "% late"}),
                 hide_index=True, width="stretch")
with c2:
    st.caption("By editor. Sorted by how often they miss the date, with job counts.")
    ed = run_sql("turnaround_by_editor.sql", params)
    st.altair_chart(
        alt.Chart(ed).mark_bar(color=GREY).encode(
            y=alt.Y("editor:N", sort="-x", title=None),
            x=alt.X("pct_late:Q", title="% of jobs late"),
            tooltip=["editor", "jobs", "median_days", "pct_late", "errors_per_100_pages"],
        ).properties(height=26 * len(ed) + 60),
        width="stretch",
    )
    st.dataframe(ed[["editor", "jobs", "median_days", "pct_late", "errors_per_100_pages"]]
                 .rename(columns={"editor": "editor", "jobs": "jobs",
                                  "median_days": "median days", "pct_late": "% late",
                                  "errors_per_100_pages": "errors /100p"}),
                 hide_index=True, width="stretch")

# ---------------------------------------------------------------------------
# 6. TOP THREE
# ---------------------------------------------------------------------------
st.divider()
st.subheader("The three things to fix first")
st.caption(
    "Ranked by rework hours, not by how often the error happens. Frequency tells "
    "you what is annoying; hours tell you what is expensive."
)
st.dataframe(
    top.rename(columns={
        "error_type": "error type", "errors": "errors", "serious_errors": "critical + major",
        "serious_pct": "% serious", "avg_fix_hours": "hrs per fix",
        "reworked_errors": "reworked", "rework_hours": "rework hrs",
        "hours_saved_per_month": "hours saved / month"}),
    hide_index=True, width="stretch",
)
st.caption(
    "**Hours saved is an assumption, not a measurement:** it assumes we can halve "
    "the rework in that error type, and it is spread over the months in the period. "
    "The evidence for each row is the columns beside it: how many errors, how many "
    "were serious, how long each fix takes, and how many came back."
)

# ---------------------------------------------------------------------------
# 7. FOOTNOTES - the formulas, written out
# ---------------------------------------------------------------------------
st.divider()
with st.expander("Every formula on this page"):
    st.markdown(
        f"""
- **Errors per 100 pages** = errors ÷ pages × 100. Pages come from the jobs table,
  so a job with three errors still counts its pages once.
- **First-pass yield** = jobs with zero errors ÷ all jobs × 100.
- **Rework rate** = jobs with at least one redone fix ÷ all jobs × 100.
- **Turnaround** = delivered date − received date, in calendar days. Open jobs have
  no turnaround until they close.
- **Median** = the middle value after sorting. **90th percentile** = the value only
  1 job in 10 goes above.
- **Missed deadline** = jobs late or still open past their due date ÷ jobs due in
  the period × 100.
- **Rework hours** = the extra hours a redone fix cost. The original fix hours are
  counted separately.
- **Hours saved per month** = rework hours ÷ months in the period × 0.5.

The window runs to **{end}**, the last day in the log. Nothing here is live data;
`scripts/generate_logs.py` invents the log, `scripts/clean_load.py` loads it, and
this page reads the result with seven SQL files in `sql/queries/`.
"""
    )
