"""
STEP 1 of 3 - invent the raw data.

This script pretends to be a real editorial team's tracking sheet. It writes one
file, data/raw_jobs.csv, which is messy on purpose: duplicate rows, three date
formats, mixed capitals, blanks. clean_load.py then has something real to clean.

Nothing here is real. No client, editor, job or page count comes from anywhere.
The categories are plain editorial ones (spelling, grammar, reference checking)
written for this simulation, not any company's rulebook.

Run:  python3 scripts/generate_logs.py
Out:  data/raw_jobs.csv
"""

import csv
import random
from datetime import date, timedelta

random.seed(20261226)          # same file every run, so the numbers never move

START = date(2026, 1, 2)
END = date(2026, 12, 20)       # the day the log was exported

# --- who does the work ------------------------------------------------------
# Invented names. The last number is a speed factor: above 1 is slower.
EDITORS = [
    ("ED-01", "R. Karthik", 1.22), ("ED-02", "S. Meena", 1.02),
    ("ED-03", "A. Farhan", 0.78), ("ED-04", "J. Divya", 0.94),
    ("ED-05", "P. Naveen", 1.12), ("ED-06", "K. Anitha", 1.05),
    ("ED-07", "M. Suresh", 0.88), ("ED-08", "T. Lakshmi", 1.16),
    ("ED-09", "V. Arun", 0.84), ("ED-10", "B. Kavya", 0.99),
    ("ED-11", "G. Rahul", 1.08), ("ED-12", "N. Shalini", 1.19),
]

CLIENTS = ["CLT-01", "CLT-02", "CLT-03", "CLT-04", "CLT-05", "CLT-06"]
# CLT-03 runs a stricter rulebook, so their jobs collect more errors per 100 pages.
CLIENT_ERROR_MULT = {"CLT-01": 1.00, "CLT-02": 0.90, "CLT-03": 1.40,
                     "CLT-04": 1.00, "CLT-05": 0.80, "CLT-06": 1.10}

# --- the kinds of work ------------------------------------------------------
# pages = how many pages a job of this type usually has.
# sla   = the promised days from received to delivered.
JOB_TYPES = {
    "Typesetting":  {"pages": (22, 60), "sla": 3, "weight": 26},
    "Copyedit":     {"pages": (14, 38), "sla": 2, "weight": 22},
    "Proof check":  {"pages": (8, 24),  "sla": 1, "weight": 20},
    "Figure QA":    {"pages": (5, 16),  "sla": 2, "weight": 16},
    "XML tagging":  {"pages": (30, 80), "sla": 4, "weight": 16},
}

# --- the error categories ---------------------------------------------------
# Weights change month by month. This is where the story is planted:
#   * "Reference / Citation" climbs all year: clients started asking for a source
#     on every factual claim, and it never stopped climbing.
#   * "Style guide deviation" spikes in September, when style guide v4 went out,
#     then falls back towards normal without reaching the old level.
#   * "Spelling" drops in June, when the team switched on a spell-checker.
def type_weights(month):
    if month <= 8:
        reference = 8 + (month - 1) * 1.2         # 8% in January -> 16% in August
    else:
        reference = 20 + (month - 9) * 3.0        # 20% in September -> 29% in December
    style = {1: 9, 2: 9, 3: 9, 4: 9, 5: 9, 6: 9, 7: 9, 8: 9,
             9: 30, 10: 20, 11: 14, 12: 12}[month]
    spelling = 9 if month <= 5 else max(3, 9 - (month - 5) * 1.2)
    return {
        "Reference / Citation": reference,
        "Broken cross-reference": 7,
        "Spelling": spelling,
        "Grammar / Syntax": 11,
        "Missing alt text": 8,
        "Table / Layout overflow": 6,
        "Figure numbering": 6,
        "Metadata / DOI": 8,
        "Style guide deviation": style,
        "Duplicate content": 5,
    }

# how often each type is Critical / Major / Minor
SEVERITY_MIX = {
    "Reference / Citation":    (0.06, 0.34, 0.60),
    "Broken cross-reference":  (0.10, 0.40, 0.50),
    "Spelling":                (0.00, 0.10, 0.90),
    "Grammar / Syntax":        (0.02, 0.18, 0.80),
    "Missing alt text":        (0.01, 0.12, 0.87),
    "Table / Layout overflow": (0.08, 0.45, 0.47),
    "Figure numbering":        (0.03, 0.30, 0.67),
    "Metadata / DOI":          (0.20, 0.40, 0.40),
    "Style guide deviation":   (0.01, 0.20, 0.79),
    "Duplicate content":       (0.12, 0.38, 0.50),
}
# hours of work one fix takes, by grade
FIX_HOURS = {"Critical": (1.5, 4.0), "Major": (0.5, 1.5), "Minor": (0.2, 0.5)}

def weekday_jobs(d):
    """Monday is the big intake day. Weekends are quiet but not empty."""
    return {0: 1.30, 1: 1.12, 2: 1.05, 3: 1.00, 4: 0.92, 5: 0.38, 6: 0.18}[d.weekday()]

rows = []
job_seq = 0
day = START

while day <= END:
    month = day.month
    month_index = month - 1
    growth = 1 + 0.010 * month_index                 # the team takes on a little more each month
    n_jobs = max(0, int(random.gauss(12 * weekday_jobs(day) * growth, 2.0)))

    for _ in range(n_jobs):
        job_seq += 1
        job_id = "JOB-%05d" % job_seq
        editor_id, editor, speed = random.choice(EDITORS)
        client = random.choices(CLIENTS, weights=[22, 20, 18, 16, 14, 10])[0]

        jtype = random.choices(list(JOB_TYPES), weights=[JOB_TYPES[t]["weight"] for t in JOB_TYPES])[0]
        lo, hi = JOB_TYPES[jtype]["pages"]
        pages = random.randint(lo, hi)
        sla = JOB_TYPES[jtype]["sla"]

        # --- how many errors does this job pick up? -------------------------
        # Errors scale with pages, so a 60-page job is not punished for being big
        # in a per-100-pages measure, but it does collect more raw errors.
        per_100 = random.gauss(9.0 * CLIENT_ERROR_MULT[client], 3.2)
        per_100 = max(0.0, per_100)
        n_errors = 0
        expected = pages * per_100 / 100.0
        while expected > 0 and random.random() < min(expected, 0.95):
            n_errors += 1
            expected -= 1
        # roughly 4 jobs in 10 pass QC with nothing to fix (first-pass yield)
        if random.random() < 0.40:
            n_errors = 0

        # --- turnaround ----------------------------------------------------
        # Most jobs land on the promised day. Some finish early. Some are late,
        # and late jobs are late by one to five days. Proof checks are the
        # tightest promise (one day) so they miss it most often.
        late_chance = {"Typesetting": 0.15, "Copyedit": 0.14, "Proof check": 0.23,
                       "Figure QA": 0.13, "XML tagging": 0.08}[jtype]
        late_chance *= speed                       # slower editors miss more often
        if day.weekday() in (4, 5):
            late_chance *= 1.6                     # work that sits over a weekend
        late_chance = min(late_chance, 0.65)

        if random.random() < late_chance:
            days = sla + 1 + int(random.expovariate(0.55))
            days = min(days, sla + 6)
        else:
            days = max(1, sla - random.choice([0, 0, 0, 1]))
        fixed = day + timedelta(days=days)
        if fixed > END:                       # still open on export day
            fixed = None
        elif (END - day).days <= 10 and random.random() < 0.30:
            fixed = None

        # --- the errors on this job ----------------------------------------
        w = type_weights(month)
        types = list(w.keys())
        weights = list(w.values())
        job_errors = []
        for _e in range(n_errors):
            etype = random.choices(types, weights=weights)[0]
            crit, maj, _minor = SEVERITY_MIX[etype]
            r = random.random()
            severity = "Critical" if r < crit else ("Major" if r < crit + maj else "Minor")

            lo_h, hi_h = FIX_HOURS[severity]
            fix_hours = round(random.uniform(lo_h, hi_h), 1)

            p_rework = {"Critical": 0.24, "Major": 0.13, "Minor": 0.05}[severity]
            rework_count = 0
            if random.random() < p_rework:
                rework_count = 1 if random.random() < 0.78 else 2
            # rework means the same work again, plus a little handling time
            rework_hours = round(rework_count * fix_hours * random.uniform(0.8, 1.2), 1) if rework_count else 0.0

            job_errors.append((etype, severity, fix_hours, rework_count, rework_hours))

        rows.append({
            "job_id": job_id,
            "job_type": jtype,
            "editor_id": editor_id,
            "editor": editor,
            "client_code": client,
            "pages": pages,
            "date_received": day,
            "date_due": day + timedelta(days=sla),
            "date_fixed": fixed,
            "errors": job_errors,
        })
    day += timedelta(days=1)

# --- flatten to one row per error, then add the mess ------------------------
out = []
for r in rows:
    base = {k: r[k] for k in ("job_id", "job_type", "editor_id", "editor",
                              "client_code", "pages", "date_received", "date_due")}
    if not r["errors"]:
        # a job with no errors is still a job: it belongs in the sheet
        out.append(dict(base, error_type="", severity="", fix_hours="", rework_count="",
                        rework_hours="", date_fixed=r["date_fixed"]))
        continue
    for (etype, severity, fix_hours, rework_count, rework_hours) in r["errors"]:
        out.append(dict(base, error_type=etype, severity=severity, fix_hours=fix_hours,
                        rework_count=rework_count, rework_hours=rework_hours,
                        date_fixed=r["date_fixed"]))

def messy_date(d, style):
    if d is None:
        return ""
    if style == 0:
        return d.isoformat()                       # 2026-03-04
    if style == 1:
        return "%02d/%02d/%04d" % (d.day, d.month, d.year)   # 04/03/2026
    return "%d-%s-%d" % (d.day, d.strftime("%b"), d.year)    # 4-Mar-2026

for r in out:
    r["date_received"] = messy_date(r["date_received"], random.choices([0, 1, 2], weights=[70, 20, 10])[0])
    r["date_due"] = messy_date(r["date_due"], random.choices([0, 1, 2], weights=[70, 20, 10])[0])
    r["date_fixed"] = messy_date(r["date_fixed"], random.choices([0, 1, 2], weights=[70, 20, 10])[0])
    if random.random() < 0.05 and r["error_type"]:
        r["error_type"] = r["error_type"].upper()
    elif random.random() < 0.05 and r["error_type"]:
        r["error_type"] = " " + r["error_type"].lower() + "  "
    if random.random() < 0.09:
        r["editor"] = r["editor"] + "  "
    if random.random() < 0.005 and r["severity"]:
        r["severity"] = ""
    if random.random() < 0.004:
        r["client_code"] = ""
    if r["rework_count"] == 0 and random.random() < 0.06:
        r["rework_count"] = ""

# about 1.5% of rows exported twice
dupes = [dict(r) for r in out if random.random() < 0.015]
out.extend(dupes)

# a handful of rows where someone typed the dates in the wrong boxes
for i in random.sample(range(len(out)), 8):
    r = out[i]
    if r["date_fixed"]:
        r["date_received"], r["date_fixed"] = r["date_fixed"], r["date_received"]

random.shuffle(out)      # a real export is not in date order

FIELDS = ["job_id", "job_type", "editor_id", "editor", "client_code", "pages",
          "date_received", "date_due", "date_fixed", "error_type", "severity",
          "fix_hours", "rework_count", "rework_hours"]
with open("data/raw_jobs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    for r in out:
        w.writerow(r)

jobs = len({r["job_id"] for r in out})
errors = len([r for r in out if r["error_type"]])
print("rows written:", len(out))
print("jobs:", jobs, " error rows:", errors)
