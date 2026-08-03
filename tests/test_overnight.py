"""
Unit tests for overnight (midnight-crossing) shift handling.

Attribution rule under test: a shift belongs to its source `Start Date`; the
clock-out timestamp is built from the source `End Date`. Nothing here ever
infers or rolls a date forward - an overnight shift is recognised only
because the export said so.

Timezone: the Connecteam export carries no timezone column, so every
timestamp is timezone-naive local time. That is asserted below. DST is a
documented production limitation: a shift spanning a DST boundary will be
off by an hour because the source cannot express the offset.

Run with: python3 tests/test_overnight.py  (from the project root)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openpyxl
import pandas as pd
from openpyxl import load_workbook

from parser import load_timesheet, load_with_raw
from logic import analyze, classify_issues
from export import build_excel

HERE = os.path.dirname(os.path.abspath(__file__))

CHECKS = []


def check(name, condition):
    CHECKS.append((name, bool(condition)))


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


def build(rows, name):
    path = os.path.join(HERE, f"_tmp_overnight_{name}.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "All Employees"
    ws.append(COLUMNS)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def day(daily, employee):
    rows = daily[daily["employee"] == employee]
    assert len(rows) >= 1, f"no workday for {employee}"
    return rows.iloc[0]


# ---------------------------------------------------------------- 1 + 2
def test_overnight_below_and_above_threshold():
    path = build([
        # 8:00 PM Jul 10 -> 4:00 AM Jul 11 = 8h worked, 8h span, NOT eligible
        make_row("Below", "Threshold", "07/10/2026", "8:00 PM", "07/11/2026", "4:00 AM"),
        # 6:00 PM Jul 10 -> 5:00 AM Jul 11 = 11h worked, 11h span, ELIGIBLE
        make_row("Above", "Threshold", "07/10/2026", "6:00 PM", "07/11/2026", "5:00 AM"),
    ], "basic")
    res = analyze(load_timesheet(path), threshold_hours=10.0, premium_amount=17.00)
    d = res.daily

    lo = day(d, "Below Threshold")
    check("Overnight 8PM-4AM worked hours == 8", abs(lo["worked_hours"] - 8.0) < 0.001)
    check("Overnight 8PM-4AM span == 8 (not 20)", abs(lo["span_hours"] - 8.0) < 0.001)
    check("Overnight 8PM-4AM NOT eligible at 10h", bool(lo["flagged"]) is False)
    check("Overnight 8PM-4AM attributed to the Start Date (Jul 10)",
          str(lo["workday"]) == "2026-07-10")
    check("Overnight 8PM-4AM marked as overnight", bool(lo["overnight"]) is True)
    check("Overnight shift is NOT split into two workdays",
          len(d[d["employee"] == "Below Threshold"]) == 1)

    hi = day(d, "Above Threshold")
    check("Overnight 6PM-5AM worked hours == 11", abs(hi["worked_hours"] - 11.0) < 0.001)
    check("Overnight 6PM-5AM span == 11", abs(hi["span_hours"] - 11.0) < 0.001)
    check("Overnight 6PM-5AM IS eligible at 10h", bool(hi["flagged"]) is True)
    check("Overnight 6PM-5AM owed the premium once",
          abs(float(hi["premium_owed"]) - 17.00) < 0.001)
    check("No negative durations anywhere", (d["worked_hours"] >= 0).all()
          and (d["span_hours"] >= 0).all())
    os.remove(path)


# ---------------------------------------------------------------- 3
def test_multiple_shifts_last_crosses_midnight():
    path = build([
        make_row("Split", "Night", "07/10/2026", "8:00 AM", "07/10/2026", "12:00 PM"),   # 4h
        make_row("Split", "Night", "07/10/2026", "9:00 PM", "07/11/2026", "1:00 AM"),    # 4h
    ], "multi")
    res = analyze(load_timesheet(path), threshold_hours=10.0, premium_amount=17.00)
    r = day(res.daily, "Split Night")
    check("Multi-shift with overnight tail: worked == 8 (sum of shifts)",
          abs(r["worked_hours"] - 8.0) < 0.001)
    check("Multi-shift with overnight tail: span == 17 (8AM -> 1AM next day)",
          abs(r["span_hours"] - 17.0) < 0.001)
    check("Multi-shift with overnight tail: eligible", bool(r["flagged"]) is True)
    check("Multi-shift with overnight tail: one workday only",
          len(res.daily[res.daily["employee"] == "Split Night"]) == 1)
    check("Multi-shift with overnight tail: shift_count == 2", int(r["shift_count"]) == 2)
    check("Multi-shift with overnight tail: flagged overnight", bool(r["overnight"]) is True)
    check("Multi-shift with overnight tail: NOT manual review (no overlap)",
          bool(r["manual_review"]) is False)
    os.remove(path)


# ---------------------------------------------------------------- 4
def test_consecutive_overnight_shifts_stay_separate():
    path = build([
        make_row("Nurse", "Rota", "07/10/2026", "8:00 PM", "07/11/2026", "4:00 AM"),
        make_row("Nurse", "Rota", "07/11/2026", "8:00 PM", "07/12/2026", "4:00 AM"),
    ], "consec")
    res = analyze(load_timesheet(path), threshold_hours=10.0, premium_amount=17.00)
    rows = res.daily[res.daily["employee"] == "Nurse Rota"]
    check("Consecutive overnight shifts produce 2 separate workdays", len(rows) == 2)
    check("Consecutive overnight workdays are not merged",
          sorted(str(w) for w in rows["workday"]) == ["2026-07-10", "2026-07-11"])
    check("Each consecutive overnight workday spans 8h",
          all(abs(v - 8.0) < 0.001 for v in rows["span_hours"]))
    check("Consecutive overnight shifts raise NO manual review",
          not rows["manual_review"].any())
    check("Consecutive overnight shifts are not eligible at 10h",
          not rows["flagged"].any())
    os.remove(path)


# ---------------------------------------------------------------- 5
def test_cross_workday_overlap_is_flagged():
    path = build([
        # Jul 10 overnight 8:00 PM -> 4:00 AM Jul 11
        make_row("Clash", "Case", "07/10/2026", "8:00 PM", "07/11/2026", "4:00 AM"),
        # Jul 11 shift 2:00 AM -> 5:00 AM overlaps the tail of the above
        make_row("Clash", "Case", "07/11/2026", "2:00 AM", "07/11/2026", "5:00 AM"),
    ], "clash")
    res = analyze(load_timesheet(path), threshold_hours=10.0, premium_amount=17.00)
    rows = res.daily[res.daily["employee"] == "Clash Case"]
    check("Cross-workday overlap keeps both workdays separate", len(rows) == 2)
    check("Cross-workday overlap raises manual review on both",
          bool(rows["manual_review"].all()))
    reason = rows.iloc[0]["manual_review_reason"]
    check("Cross-workday reason names both workdays",
          "2026-07-10" in reason and "2026-07-11" in reason)
    check("Cross-workday reason states the overlapping interval",
          "02:00" in reason and "04:00" in reason)
    check("Cross-workday overlap does NOT merge into one long workday",
          all(r["span_hours"] <= 8.001 for _, r in rows.iterrows()))
    os.remove(path)


# ---------------------------------------------------------------- 6
def test_missing_end_date_with_out_before_in():
    path = build([
        make_row("Ambig", "Night", "07/10/2026", "8:00 PM", None, "4:00 AM"),
    ], "ambig")
    shifts = load_timesheet(path)
    check("Ambiguous overnight is flagged on the shift row",
          bool(shifts.iloc[0]["ambiguous_overnight"]) is True)
    check("Ambiguous overnight produces NO silent rollover (out_dt stays NaT)",
          pd.isna(shifts.iloc[0]["out_dt"]))

    res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    check("Ambiguous overnight yields no workday", len(res.daily) == 0)

    issues = classify_issues(shifts)
    check("Ambiguous overnight raises its own issue type",
          "Ambiguous Overnight Shift" in set(issues["issue"]))
    check("Ambiguous overnight is NOT mislabelled as Missing Clock Out",
          "Missing Clock Out" not in set(issues["issue"]))
    os.remove(path)


# ---------------------------------------------------------------- 7
def test_missing_start_date():
    path = build([
        make_row("NoStart", "Date", None, "9:00 AM", "07/10/2026", "5:00 PM"),
    ], "nostart")
    shifts = load_timesheet(path)
    res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    check("Missing Start Date yields no workday attribution", len(res.daily) == 0)
    check("Missing Start Date leaves in_dt unset", pd.isna(shifts.iloc[0]["in_dt"]))
    issues = classify_issues(shifts)
    check("Missing Start Date is surfaced as an issue", len(issues) >= 1)
    os.remove(path)


# ---------------------------------------------------------------- 8
def test_end_date_before_start_date():
    path = build([
        make_row("Backwards", "Dates", "07/11/2026", "9:00 AM", "07/10/2026", "5:00 PM"),
    ], "backwards")
    shifts = load_timesheet(path)
    check("End-before-Start is flagged on the row",
          bool(shifts.iloc[0]["invalid_date_range"]) is True)
    res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    check("End-before-Start produces no workday", len(res.daily) == 0)
    check("End-before-Start never yields a negative duration",
          res.daily.empty or (res.daily["worked_hours"] >= 0).all())
    issues = classify_issues(shifts)
    check("End-before-Start uses a specific validation message",
          "Invalid Date Range" in set(issues["issue"]))
    detail = issues[issues["issue"] == "Invalid Date Range"].iloc[0]["details"]
    check("End-before-Start message names the contradiction",
          "precedes Start Date" in detail)
    os.remove(path)


# ---------------------------------------------------------------- 9 + 10
def test_same_day_and_boundary_regression():
    path = build([
        make_row("Normal", "Day", "07/10/2026", "9:00 AM", "07/10/2026", "5:00 PM"),   # 8h
        make_row("Exact", "Ten", "07/10/2026", "9:00 AM", "07/10/2026", "7:00 PM"),    # 10h
        make_row("Over", "Ten", "07/10/2026", "9:00 AM", "07/10/2026", "7:01 PM"),     # 10h01
    ], "regress")
    res = analyze(load_timesheet(path), threshold_hours=10.0, premium_amount=17.00)
    d = res.daily
    n = day(d, "Normal Day")
    check("Same-day shift unchanged: span == 8", abs(n["span_hours"] - 8.0) < 0.001)
    check("Same-day shift unchanged: not eligible", bool(n["flagged"]) is False)
    check("Same-day shift is NOT marked overnight", bool(n["overnight"]) is False)
    check("Exactly 10 hours remains NOT eligible",
          bool(day(d, "Exact Ten")["flagged"]) is False)
    check("Just over 10 hours remains eligible",
          bool(day(d, "Over Ten")["flagged"]) is True)
    os.remove(path)


# ---------------------------------------------------------------- 11
def test_export_overnight_column():
    path = build([
        make_row("Export", "Night", "07/10/2026", "6:00 PM", "07/11/2026", "5:00 AM"),
        make_row("Export", "Daytime", "07/10/2026", "9:00 AM", "07/10/2026", "5:00 PM"),
    ], "export")
    raw, shifts = load_with_raw(path)
    res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    xlsx = build_excel(raw, shifts, res)

    out = os.path.join(HERE, "_tmp_overnight_export_out.xlsx")
    with open(out, "wb") as f:
        f.write(xlsx)
    wb = load_workbook(out)
    ws1 = wb["Original Timesheet"]
    header = [c.value for c in ws1[1]]

    check("Export retains Start Date / End Date / In / Out",
          all(c in header for c in ["Start Date", "End Date", "In", "Out"]))
    check("Export adds an Overnight Shift column", "Overnight Shift" in header)
    check("Export retains the workday attribution column", "Spread Workday" in header)

    on_idx = header.index("Overnight Shift") + 1
    wd_idx = header.index("Spread Workday") + 1
    prem_idx = header.index("Premium Amount") + 1
    vals = {ws1.cell(r, 1).value: ws1.cell(r, on_idx).value for r in range(2, ws1.max_row + 1)}
    check("Overnight row marked Yes in export", vals.get("Export") == "Yes"
          or "Yes" in [ws1.cell(r, on_idx).value for r in range(2, ws1.max_row + 1)])
    check("Same-day row marked No in export",
          "No" in [ws1.cell(r, on_idx).value for r in range(2, ws1.max_row + 1)])

    workdays = [ws1.cell(r, wd_idx).value for r in range(2, ws1.max_row + 1)]
    check("Overnight row is attributed to its Start Date in the export",
          all(w and "2026-07-10" in str(w) for w in workdays))

    premiums = [ws1.cell(r, prem_idx).value for r in range(2, ws1.max_row + 1)]
    non_null = [v for v in premiums if v not in (None, "")]
    n_eligible = int(res.daily["flagged"].sum())
    check("Premium still counted once per employee per attributed workday",
          len(non_null) == n_eligible)

    ws2 = wb["Eligible Workdays"]
    from export import TABLE_HEADER_ROW
    h2 = [c.value for c in ws2[TABLE_HEADER_ROW]]
    check("Eligible Workdays sheet exposes Overnight Shift", "Overnight Shift" in h2)

    os.remove(out)
    os.remove(path)


# ---------------------------------------------------------------- 12
def test_timestamps_are_timezone_naive():
    """The Connecteam export carries no timezone column, so timestamps must
    stay consistently naive. Mixing naive and aware values would raise on
    comparison - this asserts we never introduce that."""
    path = build([
        make_row("Naive", "Check", "07/10/2026", "8:00 PM", "07/11/2026", "4:00 AM"),
        make_row("Naive", "Check2", "07/10/2026", "9:00 AM", "07/10/2026", "5:00 PM"),
    ], "tz")
    shifts = load_timesheet(path)
    check("in_dt is timezone-naive", shifts["in_dt"].dt.tz is None)
    check("out_dt is timezone-naive", shifts["out_dt"].dt.tz is None)
    check("No timezone column is invented by the parser",
          not any("tz" in c.lower() or "timezone" in c.lower() for c in shifts.columns))

    res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    check("daily first_in stays timezone-naive", res.daily["first_in"].dt.tz is None)
    check("daily last_out stays timezone-naive", res.daily["last_out"].dt.tz is None)
    # Arithmetic across naive timestamps must not raise.
    delta = (res.daily["last_out"] - res.daily["first_in"]).dt.total_seconds()
    check("naive timestamp arithmetic works without tz errors", (delta >= 0).all())
    os.remove(path)


if __name__ == "__main__":
    test_overnight_below_and_above_threshold()
    test_multiple_shifts_last_crosses_midnight()
    test_consecutive_overnight_shifts_stay_separate()
    test_cross_workday_overlap_is_flagged()
    test_missing_end_date_with_out_before_in()
    test_missing_start_date()
    test_end_date_before_start_date()
    test_same_day_and_boundary_regression()
    test_export_overnight_column()
    test_timestamps_are_timezone_naive()

    for name, ok in CHECKS:
        print(f"{'PASS' if ok else 'FAIL'} - {name}")
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        print("FAILED:", [n for n, ok in CHECKS if not ok])
        sys.exit(1)
    print("All checks passed.")
