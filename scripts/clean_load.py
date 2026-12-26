"""
STEP 2 of 3 - clean the raw export and load it into SQLite.

The raw file is messy on purpose. This script fixes each kind of mess, counts how
many rows each rule touched, and prints the counts. Those counts go in the README,
because "I cleaned the data" means nothing without "and here is exactly what
changed".

Read the RULES list below. Each one is a few lines and each one can be changed
without touching the others.

Run:  python3 scripts/clean_load.py
In:   data/raw_jobs.csv  +  sql/schema.sql
Out:  data/qc.db
"""

import csv
import re
import sqlite3
from datetime import datetime

RAW = "data/raw_jobs.csv"
DB = "data/qc.db"

# The ten error categories. A row whose type does not match one of these after
# cleaning is reported and dropped, never guessed at.
CANONICAL_TYPES = [
    "Reference / Citation", "Broken cross-reference", "Spelling",
    "Grammar / Syntax", "Missing alt text", "Table / Layout overflow",
    "Figure numbering", "Metadata / DOI", "Style guide deviation",
    "Duplicate content",
]
TYPE_LOOKUP = {t.lower(): t for t in CANONICAL_TYPES}

counts = {
    "rows_read": 0,
    "duplicate_rows_dropped": 0,
    "rows_with_no_error_kept_as_jobs": 0,
    "blank_severity_errors_dropped": 0,
    "unknown_error_type_dropped": 0,
    "unreadable_date_rows_dropped": 0,
    "dates_swapped_back": 0,
    "blank_client_filled": 0,
    "blank_rework_filled": 0,
}

# RULE 1 - tidy text: strip spaces, collapse double spaces
def tidy(s):
    return re.sub(r"\s+", " ", (s or "").strip())

# RULE 2 - the sheet has three date formats mixed together. Try each.
def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None

with open(RAW, newline="") as f:
    raw = list(csv.DictReader(f))
counts["rows_read"] = len(raw)

jobs = {}      # job_id -> one clean job row
errors = []    # one clean row per real error
seen = set()   # RULE 3 - exact duplicate rows

for r in raw:
    job_id = tidy(r["job_id"])

    # RULE 3 - the export contains some rows twice. Keep the first of each.
    fingerprint = tuple(tidy(r[k]).lower() for k in
                        ("job_id", "job_type", "editor_id", "editor", "client_code", "pages",
                         "date_received", "date_due", "date_fixed", "error_type",
                         "severity", "fix_hours", "rework_count", "rework_hours"))
    if fingerprint in seen:
        counts["duplicate_rows_dropped"] += 1
        continue
    seen.add(fingerprint)

    # RULE 4 - dates: parse all three formats into one
    received = parse_date(r["date_received"])
    due = parse_date(r["date_due"])
    fixed = parse_date(r["date_fixed"])
    if received is None or due is None or (r["date_fixed"].strip() and fixed is None):
        counts["unreadable_date_rows_dropped"] += 1
        continue

    # RULE 5 - a finish date before the start date is a typing mistake. Swap it.
    if fixed and fixed < received:
        received, fixed = fixed, received
        counts["dates_swapped_back"] += 1

    # RULE 6 - a blank client code keeps the row and gets an honest label
    client = tidy(r["client_code"]) or "CLT-UNKNOWN"
    if not tidy(r["client_code"]):
        counts["blank_client_filled"] += 1

    # the job is written once, no matter how many error rows mention it
    if job_id not in jobs:
        jobs[job_id] = (
            job_id, tidy(r["job_type"]), tidy(r["editor_id"]), tidy(r["editor"]),
            client, int(tidy(r["pages"])), received.isoformat(), due.isoformat(),
            fixed.isoformat() if fixed else None,
        )

    # RULE 7 - a row with no error type is not an error. It is a job that passed
    # quality check, which is the most useful row in the whole file: it is the
    # only way to measure first-pass yield. Keep the job, skip the error.
    if not tidy(r["error_type"]):
        counts["rows_with_no_error_kept_as_jobs"] += 1
        continue

    # RULE 8 - error type: match to the ten real categories whatever the capitals
    etype = TYPE_LOOKUP.get(tidy(r["error_type"]).lower())
    if etype is None:
        counts["unknown_error_type_dropped"] += 1
        continue

    # RULE 9 - an error with no grade cannot be weighted, so drop it and say so
    severity = tidy(r["severity"])
    if severity not in ("Critical", "Major", "Minor"):
        counts["blank_severity_errors_dropped"] += 1
        continue

    # RULE 10 - blank rework means no rework
    rework_raw = tidy(r["rework_count"])
    if rework_raw == "":
        rework_count = 0
        counts["blank_rework_filled"] += 1
    else:
        rework_count = int(rework_raw)

    fix_hours = float(tidy(r["fix_hours"]) or 0)
    rework_hours = float(tidy(r["rework_hours"]) or 0)

    errors.append((job_id, etype, severity, fix_hours, rework_count, rework_hours))

# --- write the database -----------------------------------------------------
conn = sqlite3.connect(DB)
with open("sql/schema.sql") as f:
    conn.executescript(f.read())

conn.executemany("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?)", list(jobs.values()))
conn.executemany(
    """INSERT INTO errors (job_id, error_type, severity, fix_hours, rework_count, rework_hours)
       VALUES (?,?,?,?,?,?)""", errors)
conn.commit()

print("--- cleaning report: rows before and after each rule ---")
for k, v in counts.items():
    print(f"{k:34s} {v}")
print(f"{'rows read':34s} {counts['rows_read']}")
print(f"{'jobs kept':34s} {len(jobs)}")
print(f"{'error rows kept':34s} {len(errors)}")
conn.close()
