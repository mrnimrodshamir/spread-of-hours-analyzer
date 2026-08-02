"""
Unit tests for logic.py, run against the realistic synthetic fictional
dataset (tests/sample_connecteam_timesheet.xlsx) plus purpose-built fixtures
for cases the sample doesn't cover in isolation.

Run with: python3 tests/test_logic.py  (from the project root)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openpyxl

from parser import load_timesheet
from logic import analyze

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "sample_connecteam_timesheet.xlsx")

CHECKS = []


def check(name, condition):
    CHECKS.append((name, bool(condition)))


def get_day(daily, employee, workday):
    row = daily[(daily["employee"] == employee) & (daily["workday"].astype(str) == workday)]
    assert len(row) == 1, f"Expected exactly 1 row for {employee}/{workday}, got {len(row)}"
    return row.iloc[0]


COLUMNS = [
    "First name", "Last name", "Scheduled shift title", "Type", "Job code",
    "Sub item", "Sub item - code", "Start Date", "In", "Start - location",
    "Start - device", "End Date", "Out", "End - location", "End - device",
    "Employee notes", "Manager notes", "Shift hours", "Hourly rate (USD)",
    "Daily total hours", "Weekly total hours", "Total work hours",
    "Total Paid Break Hours", "Total paid time off hours", "Total Paid Hours",
    "Total Regular", "Total Overtime x1.25", "Total Overtime x1.5",
    "Total overtime", "Total pay", "Total Unpaid Break Hours",
    "Total unpaid time off hours",
]


def make_row(first, last, start_date, in_time, end_date, out_time, job_code=""):
    return [first, last, "Shift", "Shift", job_code, "", "", start_date, in_time, "", "",
            end_date, out_time, "", "", "", "", "", 17.5, "", "", "", "", "", "", "", "", "", "", "", ""]


def make_workbook(rows, path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "All Employees"
    ws.append(COLUMNS)
    for r in rows:
        ws.append(r)
    wb.save(path)


def test_sample_dataset_all_scenarios():
    shifts = load_timesheet(SAMPLE)
    result = analyze(shifts)
    daily = result.daily

    # Standard workday under 10h -> NOT eligible
    r = get_day(daily, "Maya Levin", "2026-07-06")
    check("Standard day span==8.0 not eligible", r["span_hours"] == 8.0 and not r["flagged"])

    # Split shift -> eligible, worked_hours differs from span
    r = get_day(daily, "Daniel Cohen", "2026-07-08")
    check("Split shift span==13.0 eligible", r["span_hours"] == 13.0 and r["flagged"])
    check("Split shift worked_hours==9.0 (differs from span)", r["worked_hours"] == 9.0)
    check("Split shift shift_count==2", r["shift_count"] == 2)

    # Exactly 10.0h -> boundary, NOT eligible
    r = get_day(daily, "Emily Carter", "2026-07-09")
    check("Exactly 10h boundary not eligible", r["span_hours"] == 10.0 and not r["flagged"])

    # Overnight shift + early shift same Start Date -> 23h span, eligible
    r = get_day(daily, "Noa Shalev", "2026-07-13")
    check("Overnight+early span==23.0 eligible", r["span_hours"] == 23.0 and r["flagged"])

    # Three shifts in one day -> eligible, shift_count==3
    r = get_day(daily, "Amir Ben-David", "2026-07-16")
    check("Three shifts shift_count==3", r["shift_count"] == 3)
    check("Three shifts span==12.25 eligible", r["span_hours"] == 12.25 and r["flagged"])

    # Missing clock-out (Liam Brooks) -> excluded from daily, present in incomplete
    check("Missing clock-out excluded from daily",
          not ((daily["employee"] == "Liam Brooks")).any())
    check("Missing clock-out present in incomplete",
          (result.incomplete["employee"] == "Liam Brooks").any())

    # Missing clock-in (Yael Barak) -> excluded from daily, present in incomplete
    check("Missing clock-in excluded from daily",
          not ((daily["employee"] == "Yael Barak")).any())
    check("Missing clock-in present in incomplete",
          (result.incomplete["employee"] == "Yael Barak").any())

    # Invalid time / Out before In (Sofia Martinez) -> excluded from daily entirely,
    # NOT just given a nonsensical negative span (this was a real bug caught during
    # verification and fixed in logic.py's `analyze`)
    check("Invalid time (Out<=In) excluded from daily entirely",
          not (daily["employee"] == "Sofia Martinez").any())
    check("Invalid time surfaced in issues", (result.issues["issue"] == "Invalid Time").any())
    check("No negative span values anywhere in daily", (daily["span_hours"] >= 0).all())
    check("No negative worked_hours values anywhere in daily", (daily["worked_hours"] >= 0).all())

    # PTO row (Ethan Miller, no clock times) -> no daily row for that date, doesn't crash
    check("PTO-only day produces no daily row",
          not ((daily["employee"] == "Ethan Miller") & (daily["workday"].astype(str) == "2026-07-20")).any())
    # Ethan's separate real shift the next day still analyzes normally
    r = get_day(daily, "Ethan Miller", "2026-07-21")
    check("Ethan's real shift day span==7.0 not eligible", r["span_hours"] == 7.0 and not r["flagged"])

    # Duplicate-name collision: two different "Maya Levin"s, overlapping shifts -> manual_review
    r = get_day(daily, "Maya Levin", "2026-07-22")
    check("Duplicate-name day IS flagged for manual review", r["manual_review"] == True)
    check("Duplicate-name day reason mentions overlap", "Overlapping shifts" in r["manual_review_reason"])
    check("Duplicate-name day is also span-eligible", r["flagged"] == True and r["span_hours"] == 13.0)

    # Multiple locations/departments implicitly covered by job_code variety - spot check
    check("Multiple distinct job codes present", shifts["job_code"].nunique() >= 5)


def test_worked_hours_differs_from_span_on_split_shift():
    shifts = load_timesheet(SAMPLE)
    result = analyze(shifts)
    r = get_day(result.daily, "Daniel Cohen", "2026-07-08")
    check("worked_hours < span_hours on split shift with gap", r["worked_hours"] < r["span_hours"])
    check("eligibility uses span not worked_hours", r["flagged"] and r["worked_hours"] == 9.0)


def test_premium_counted_once_per_multishift_day():
    shifts = load_timesheet(SAMPLE)
    result = analyze(shifts)
    daily = result.daily
    multi = daily[daily["shift_count"] > 1]
    check("Multi-shift days each have exactly 1 daily row (groupby enforces this)",
          (daily.groupby(["employee", "workday"]).size() == 1).all())
    for _, r in multi[multi["flagged"]].iterrows():
        check(f"{r['employee']} {r['workday']}: premium == flat rate, not per-shift",
              r["premium_owed"] == 17.0)


def test_overnight_then_separate_next_day_shift():
    path = os.path.join(HERE, "_tmp_overnight.xlsx")
    rows = [
        make_row("Elena", "Petrov", "07/21/2026", "10:00 PM", "07/22/2026", "6:00 AM"),
        make_row("Elena", "Petrov", "07/22/2026", "8:00 PM", "07/22/2026", "11:00 PM"),
    ]
    make_workbook(rows, path)
    shifts = load_timesheet(path)
    result = analyze(shifts)
    daily = result.daily

    check("Two separate workdays produced (not merged)", len(daily) == 2)
    r1 = get_day(daily, "Elena Petrov", "2026-07-21")
    check("Overnight shift span==8.0 not flagged", r1["span_hours"] == 8.0 and not r1["flagged"])
    r2 = get_day(daily, "Elena Petrov", "2026-07-22")
    check("Next-day separate shift span==3.0 not flagged", r2["span_hours"] == 3.0 and not r2["flagged"])

    os.remove(path)


def test_overlap_vs_nonoverlap_manual_review():
    path = os.path.join(HERE, "_tmp_overlap.xlsx")
    rows = [
        make_row("John", "Smith", "07/25/2026", "8:00 AM", "07/25/2026", "4:00 PM", job_code="KITCHEN-01"),
        make_row("John", "Smith", "07/25/2026", "2:00 PM", "07/25/2026", "10:00 PM", job_code="WAREHOUSE-07"),
        make_row("Jane", "Doe", "07/26/2026", "8:00 AM", "07/26/2026", "11:00 AM", job_code="A"),
        make_row("Jane", "Doe", "07/26/2026", "6:00 PM", "07/26/2026", "10:00 PM", job_code="B"),
    ]
    make_workbook(rows, path)
    shifts = load_timesheet(path)
    result = analyze(shifts)

    r = get_day(result.daily, "John Smith", "2026-07-25")
    check("Overlapping same-name day IS flagged for manual review", r["manual_review"] == True)

    r = get_day(result.daily, "Jane Doe", "2026-07-26")
    check("Non-overlapping same-name day NOT flagged (documented limitation)", r["manual_review"] == False)

    os.remove(path)


def run():
    test_sample_dataset_all_scenarios()
    test_worked_hours_differs_from_span_on_split_shift()
    test_premium_counted_once_per_multishift_day()
    test_overnight_then_separate_next_day_shift()
    test_overlap_vs_nonoverlap_manual_review()

    failed = [name for name, ok in CHECKS if not ok]
    for name, ok in CHECKS:
        print(("PASS" if ok else "FAIL"), "-", name)
    print()
    print(f"{len(CHECKS) - len(failed)}/{len(CHECKS)} checks passed")
    if failed:
        print("FAILED:", failed)
        sys.exit(1)
    print("All checks passed.")


if __name__ == "__main__":
    run()
