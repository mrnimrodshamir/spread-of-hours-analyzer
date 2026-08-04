"""
Unit tests for parser.py - file-format edge cases that must never crash the
app: empty files, header-only files, unsupported extensions, missing
required columns, and CSV/XLSX parity.

Run with: python3 tests/test_parser.py  (from the project root)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openpyxl
import pandas as pd

from parser import load_timesheet, load_with_raw, TimesheetFormatError

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_XLSX = os.path.join(HERE, "sample_connecteam_timesheet.xlsx")
SAMPLE_CSV = os.path.join(HERE, "sample_connecteam_timesheet.csv")

CHECKS = []


def check(name, condition):
    CHECKS.append((name, bool(condition)))


REAL_COLUMNS = [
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


def test_csv_and_xlsx_produce_identical_results():
    shifts_xlsx = load_timesheet(SAMPLE_XLSX)
    shifts_csv = load_timesheet(SAMPLE_CSV)
    check("CSV and XLSX produce same row count", len(shifts_xlsx) == len(shifts_csv))
    check("CSV and XLSX produce same employee set",
          set(shifts_xlsx["employee"]) == set(shifts_csv["employee"]))


def test_header_only_file_does_not_crash():
    """A file with the real column headers but ZERO data rows must parse
    cleanly to an empty result, not raise or crash - this is the exact
    real export originally provided for this assignment."""
    path = os.path.join(HERE, "_tmp_header_only.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "All Employees"
    ws.append(REAL_COLUMNS)
    wb.save(path)

    shifts = load_timesheet(path)
    check("Header-only file parses without error", shifts is not None)
    check("Header-only file yields zero shift rows", len(shifts) == 0)

    from logic import analyze
    result = analyze(shifts)
    check("Header-only file analyzes to zero daily rows without crashing", len(result.daily) == 0)

    os.remove(path)


def test_completely_empty_file_raises_clear_error():
    path = os.path.join(HERE, "_tmp_empty.xlsx")
    wb = openpyxl.Workbook()
    wb.save(path)  # a workbook with a blank sheet, no header at all

    raised = False
    msg = ""
    try:
        load_timesheet(path)
    except TimesheetFormatError as e:
        raised = True
        msg = str(e)
    check("Completely empty file raises TimesheetFormatError", raised)
    check("Empty-file error message is informative", "missing" in msg.lower() or "empty" in msg.lower())

    os.remove(path)


def test_unsupported_extension_rejected():
    path = os.path.join(HERE, "_tmp_unsupported.txt")
    with open(path, "w") as f:
        f.write("not a spreadsheet")

    raised = False
    try:
        load_timesheet(path)
    except TimesheetFormatError as e:
        raised = True
        check("Unsupported extension error names the problem", "unsupported" in str(e).lower())
    check("Unsupported file extension raises TimesheetFormatError", raised)

    os.remove(path)


def test_invalid_schema_missing_required_columns():
    path = os.path.join(HERE, "_tmp_invalid_schema.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Name", "Date", "Hours"])  # wrong schema entirely
    ws.append(["Someone", "2026-01-01", 8])
    wb.save(path)

    raised = False
    msg = ""
    try:
        load_timesheet(path)
    except TimesheetFormatError as e:
        raised = True
        msg = str(e)
    check("Invalid schema raises TimesheetFormatError", raised)
    check("Invalid schema error names missing columns", "first_name" in msg or "required column" in msg.lower())

    os.remove(path)


def test_source_row_maps_back_to_raw():
    raw, shifts = load_with_raw(SAMPLE_XLSX)
    check("source_row values are valid indices into raw", shifts["source_row"].max() < len(raw))
    # spot-check one row's identity matches between raw and shifts
    sample_shift = shifts.iloc[0]
    raw_row = raw.loc[sample_shift["source_row"]]
    check("source_row correctly links back to matching name in raw",
          f"{raw_row['First name']} {raw_row['Last name']}" == sample_shift["employee"])


def test_mixed_date_text_formats_in_one_column():
    """Regression test for a real bug found via QA fixture
    16_text_formatted_datetime.xlsx: pandas infers ONE date format from a
    column's early values and applies it to every row when format="mixed"
    is not passed, so a file mixing "2026-09-22" (ISO) with
    "September 23, 2026" (long-form) on different rows silently turned the
    second row's date into NaT - a legitimate row vanished from analysis
    with no error shown. Both formats are things a real Connecteam export
    (or a payroll team's manual edit of one) can plausibly contain."""
    path = os.path.join(HERE, "_qa_mixed_date_formats.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    for c, name in enumerate(REAL_COLUMNS, start=1):
        ws.cell(row=1, column=c, value=name)

    def write_row(r, first, last, start_date, in_time, end_date, out_time):
        vals = {"First name": first, "Last name": last, "Start Date": start_date,
                "In": in_time, "End Date": end_date, "Out": out_time}
        for c, name in enumerate(REAL_COLUMNS, start=1):
            ws.cell(row=r, column=c, value=vals.get(name, ""))

    write_row(2, "Iso", "Format", "2026-09-22", "09:00", "2026-09-22", "17:00")
    write_row(3, "Long", "Format", "September 23, 2026", "9:00am", "September 23, 2026", "6:00pm")
    wb.save(path)

    _, shifts = load_with_raw(path)
    check("mixed-format file yields 2 shift rows", len(shifts) == 2)
    check("ISO-format date parsed", shifts.iloc[0]["has_clock_times"])
    check("long-form-format date ALSO parsed (not silently dropped)",
          shifts.iloc[1]["has_clock_times"])
    check("long-form date value is correct",
          str(shifts.iloc[1]["start_date"]) == "2026-09-23")

    os.remove(path)


def run():
    test_csv_and_xlsx_produce_identical_results()
    test_header_only_file_does_not_crash()
    test_completely_empty_file_raises_clear_error()
    test_unsupported_extension_rejected()
    test_invalid_schema_missing_required_columns()
    test_source_row_maps_back_to_raw()
    test_mixed_date_text_formats_in_one_column()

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
