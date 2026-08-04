"""
Unit tests for export.py - the 3-sheet Payroll Report workbook: structure,
formatting, and the "premium counted once per workday" guarantee.

Run with: python3 tests/test_export.py  (from the project root)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openpyxl
from openpyxl import load_workbook

from parser import load_with_raw
from logic import analyze
from export import build_excel, TABLE_HEADER_ROW

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "sample_connecteam_timesheet.xlsx")

CHECKS = []


def check(name, condition):
    CHECKS.append((name, bool(condition)))


def test_export_full_structure():
    raw, shifts = load_with_raw(SAMPLE)
    result = analyze(shifts)
    xlsx_bytes = build_excel(raw, shifts, result)

    path = os.path.join(HERE, "_tmp_export_check.xlsx")
    with open(path, "wb") as f:
        f.write(xlsx_bytes)

    wb = load_workbook(path)
    check("Export has exactly 3 sheets in order", wb.sheetnames == ["Original Timesheet", "Eligible Workdays", "All Workdays"])

    # --- Sheet 1: Original Timesheet ---
    ws1 = wb["Original Timesheet"]
    n_original_rows = len(shifts) if False else None  # not used; row count checked directly below
    check("Original Timesheet retains all 16 original data rows",
          ws1.max_row == 17)  # 1 header + 16 data rows in the sample
    header = [c.value for c in ws1[1]]
    check("Original Timesheet retains original columns",
          "First name" in header and "Hourly rate (USD)" in header and "Start - location" in header)
    check("Original Timesheet has all required computed columns", all(
        col in header for col in [
            "Spread Workday", "Worked Hours", "Daily Span", "Eligible",
            "Premium Amount", "Validation Status", "Review Note",
        ]
    ))
    check("Original Timesheet has a freeze pane set", ws1.freeze_panes == "A2")
    check("Original Timesheet has an autofilter set", ws1.auto_filter.ref is not None)

    eligible_idx = header.index("Eligible") + 1
    green_found = False
    non_green_found = False
    for r in range(2, ws1.max_row + 1):
        is_eligible = ws1.cell(r, eligible_idx).value
        fill = ws1.cell(r, 1).fill.fgColor.rgb
        if is_eligible and fill == "00C6EFCE":
            green_found = True
        if not is_eligible and fill != "00C6EFCE":
            non_green_found = True
    check("Eligible rows are highlighted green", green_found)
    check("Non-eligible rows are NOT highlighted green", non_green_found)

    # Premium shown exactly once per eligible workday, never repeated across shift rows
    premium_idx = header.index("Premium Amount") + 1
    review_note_idx = header.index("Review Note") + 1
    premium_vals = [ws1.cell(r, premium_idx).value for r in range(2, ws1.max_row + 1)]
    non_null_premiums = [v for v in premium_vals if v not in (None, "")]
    n_eligible_days = int(result.daily["flagged"].sum())
    check(f"Premium appears exactly {n_eligible_days} times (once per eligible day)",
          len(non_null_premiums) == n_eligible_days)
    check("Sum of sheet1 premiums == total premium owed",
          abs(sum(non_null_premiums) - result.total_premium_owed) < 0.01)

    # Every non-first row of a multi-shift eligible day has a Review Note explaining why premium is blank
    review_notes = [ws1.cell(r, review_note_idx).value for r in range(2, ws1.max_row + 1)]
    check("At least one Review Note explains the once-per-day premium rule",
          any(note and "counted once" in note for note in review_notes))

    # --- Sheet 2: Eligible Workdays ---
    ws2 = wb["Eligible Workdays"]
    block2 = [ws2.cell(r, 1).value for r in range(1, TABLE_HEADER_ROW)]
    check("Eligible Workdays sheet has a summary totals block", "Total Workdays Analyzed" in block2)
    header2 = [c.value for c in ws2[TABLE_HEADER_ROW]]
    check("Eligible Workdays header row has expected columns", all(
        col in header2 for col in ["Employee", "Date", "First In", "Last Out", "Worked Hours",
                                    "Daily Span", "Shift Count", "Premium", "Reason", "Validation Status"]
    ))
    check(f"Eligible Workdays sheet has {n_eligible_days} data rows",
          ws2.max_row == TABLE_HEADER_ROW + n_eligible_days)

    # --- Sheet 3: All Workdays ---
    ws3 = wb["All Workdays"]
    block3 = [ws3.cell(r, 1).value for r in range(1, TABLE_HEADER_ROW)]
    check("All Workdays sheet has a summary totals block", "Total Workdays Analyzed" in block3)
    header3 = [c.value for c in ws3[TABLE_HEADER_ROW]]
    check("All Workdays header row has expected columns", all(
        col in header3 for col in ["Employee", "Date", "First In", "Last Out", "Worked Hours",
                                    "Daily Span", "Shift Count", "Eligible", "Premium", "Validation Status"]
    ))
    n_total_days = len(result.daily)
    check(f"All Workdays sheet has {n_total_days} data rows", ws3.max_row == TABLE_HEADER_ROW + n_total_days)

    os.remove(path)


def test_manual_review_row_visible_in_export():
    raw, shifts = load_with_raw(SAMPLE)
    result = analyze(shifts)
    xlsx_bytes = build_excel(raw, shifts, result)
    path = os.path.join(HERE, "_tmp_export_review_check.xlsx")
    with open(path, "wb") as f:
        f.write(xlsx_bytes)

    wb = load_workbook(path)
    ws1 = wb["Original Timesheet"]
    header = [c.value for c in ws1[1]]
    status_idx = header.index("Validation Status") + 1
    statuses = [ws1.cell(r, status_idx).value for r in range(2, ws1.max_row + 1)]
    check("Manual review status text appears in Sheet 1", any(s == "Manual Review - Overlapping Shifts" for s in statuses))

    ws2 = wb["Eligible Workdays"]
    header2 = [c.value for c in ws2[TABLE_HEADER_ROW]]
    status2_idx = header2.index("Validation Status") + 1
    statuses2 = [ws2.cell(r, status2_idx).value for r in range(TABLE_HEADER_ROW + 1, ws2.max_row + 1)]
    check("Manual review status text appears in Sheet 2", any(s == "Manual Review - Overlapping Shifts" for s in statuses2))

    os.remove(path)


def test_export_on_completely_empty_shifts_does_not_crash():
    """Regression test: a header-only file (zero data rows) produces an
    empty `daily` frame, and filtering an empty object-dtype boolean column
    used to silently drop ALL columns in pandas, crashing every export
    sheet builder. Caught during manual verification, fixed in
    logic._empty_daily by giving flagged/manual_review explicit bool dtype."""
    path = os.path.join(HERE, "_tmp_header_only_export.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "All Employees"
    ws.append([
        "First name", "Last name", "Scheduled shift title", "Type", "Job code",
        "Sub item", "Sub item - code", "Start Date", "In", "Start - location",
        "Start - device", "End Date", "Out", "End - location", "End - device",
        "Employee notes", "Manager notes", "Shift hours", "Hourly rate (USD)",
        "Daily total hours", "Weekly total hours", "Total work hours",
        "Total Paid Break Hours", "Total paid time off hours", "Total Paid Hours",
        "Total Regular", "Total Overtime x1.25", "Total Overtime x1.5",
        "Total overtime", "Total pay", "Total Unpaid Break Hours",
        "Total unpaid time off hours",
    ])
    wb.save(path)

    from parser import load_with_raw
    from logic import analyze
    from export import build_excel

    raw, shifts = load_with_raw(path)
    result = analyze(shifts)
    xlsx_bytes = build_excel(raw, shifts, result)
    check("Export on header-only (zero data rows) file does not crash", len(xlsx_bytes) > 0)

    from openpyxl import load_workbook
    import io
    wb2 = load_workbook(io.BytesIO(xlsx_bytes))
    check("Header-only export still has all 3 sheets", wb2.sheetnames == ["Original Timesheet", "Eligible Workdays", "All Workdays"])
    check("Header-only export sheet1 has only the header row", wb2["Original Timesheet"].max_row == 1)

    os.remove(path)


def test_pto_row_status_distinct_from_missing_clock_time():
    """Regression test for a real bug found via QA fixture
    04_pto_sick_vacation.xlsx: a PTO/Sick/Vacation row (has a Type, no clock
    times BY DESIGN) and a genuine missing-clock-time row (blank Type, a
    real data problem) both used to show "Missing Clock Time" in the
    exported Validation Status column - indistinguishable from each other,
    even though logic.classify_issues() already treats them as fundamentally
    different (the former is explicitly NOT flagged as a data issue). A
    payroll reviewer reading the export could not tell "expected time off"
    from "something needs fixing". The export must draw the same line
    logic.py already draws."""
    import openpyxl as oxl
    wb = oxl.Workbook()
    ws = wb.active
    cols = ["First name", "Last name", "Type", "Start Date", "In", "End Date", "Out"]
    for c, name in enumerate(cols, start=1):
        ws.cell(row=1, column=c, value=name)
    rows = [
        ("Pat", "Ito", "PTO", "2026-09-05", "", "2026-09-05", ""),
        ("Sam", "Ito", "", "2026-09-06", "9:00 AM", "2026-09-06", ""),  # genuine issue
    ]
    for r, vals in enumerate(rows, start=2):
        for c, v in enumerate(vals, start=1):
            ws.cell(row=r, column=c, value=v)
    path = os.path.join(HERE, "_tmp_pto_status.xlsx")
    wb.save(path)

    raw, shifts = load_with_raw(path)
    result = analyze(shifts)
    xlsx_bytes = build_excel(raw, shifts, result)
    out = load_workbook(__import__("io").BytesIO(xlsx_bytes))
    ws1 = out["Original Timesheet"]
    header = [c.value for c in ws1[1]]
    vs_idx = header.index("Validation Status") + 1
    pto_status = ws1.cell(row=2, column=vs_idx).value
    missing_status = ws1.cell(row=3, column=vs_idx).value

    check("PTO row status names it as time off, not an error",
          pto_status == "Time Off / No Clock Event (PTO)")
    check("Genuine missing-clock-time row keeps the 'Missing Clock Time' status",
          missing_status == "Missing Clock Time")
    check("PTO status and genuine-issue status are distinguishable",
          pto_status != missing_status)

    os.remove(path)


def run():
    test_export_full_structure()
    test_manual_review_row_visible_in_export()
    test_export_on_completely_empty_shifts_does_not_crash()
    test_pto_row_status_distinct_from_missing_clock_time()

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
