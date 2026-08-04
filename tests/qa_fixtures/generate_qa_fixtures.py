"""
Generates 20 realistic Connecteam "Timesheet Overview" export variants used
by the QA matrix in tests/test_qa_matrix.py. Every fixture uses the real
column schema (see parser.COLUMN_ALIASES / the verified export in
tests/generate_sample_data.py) with one dimension varied per fixture, so a
failure points at exactly one cause.

All names are fictional. Run directly to (re)write every fixture file.
"""
import datetime as dt
import os

import openpyxl
from openpyxl.styles import Font

HERE = os.path.dirname(os.path.abspath(__file__))

FULL_COLUMNS = [
    "First name", "Last name", "Scheduled shift title", "Type", "Job code",
    "Sub item", "Sub item - code", "Start Date", "In", "Start - location",
    "Start - device", "End Date", "Out", "End - location", "End - device",
    "Employee notes", "Manager notes", "Shift hours", "Hourly rate (USD)",
    "Daily total hours", "Weekly total hours", "Total work hours",
]


def _wb(columns=FULL_COLUMNS, sheet_name="Timeclock Timesheet Overview"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    for c, name in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=c, value=name)
        cell.font = Font(bold=True)
    return wb, ws


def _row(columns, **vals):
    """Build a row list matching `columns`, filling named fields and blanking
    everything else - lets each fixture only specify what it cares about."""
    return [vals.get(col, "") for col in columns]


def _write_rows(ws, columns, rows, start_row=2):
    for r, row in enumerate(rows, start=start_row):
        for c, val in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=val)


def save(wb, name):
    path = os.path.join(HERE, name)
    wb.save(path)
    print("  wrote", name)
    return path


# ---------------------------------------------------------------- 1
def f01_standard_one_employee_one_shift():
    wb, ws = _wb()
    rows = [_row(FULL_COLUMNS, **{
        "First name": "John", "Last name": "Smith", "Type": "Shift",
        "Job code": "OPS", "Start Date": "09/01/2026", "In": "9:00 AM",
        "End Date": "09/01/2026", "Out": "5:00 PM", "Hourly rate (USD)": 25,
    })]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "01_standard_one_employee_one_shift.xlsx")


# ---------------------------------------------------------------- 2
def f02_multi_employee_split_shifts():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "Alice", "Last name": "Wong",
             "Start Date": "09/02/2026", "In": "8:00 AM",
             "End Date": "09/02/2026", "Out": "12:00 PM", "Hourly rate (USD)": 24}),
        _row(FULL_COLUMNS, **{"First name": "Alice", "Last name": "Wong",
             "Start Date": "09/02/2026", "In": "4:00 PM",
             "End Date": "09/02/2026", "Out": "9:00 PM", "Hourly rate (USD)": 24}),
        _row(FULL_COLUMNS, **{"First name": "Bob", "Last name": "Nguyen",
             "Start Date": "09/02/2026", "In": "8:00 AM",
             "End Date": "09/02/2026", "Out": "12:00 PM", "Hourly rate (USD)": 22}),
        _row(FULL_COLUMNS, **{"First name": "Bob", "Last name": "Nguyen",
             "Start Date": "09/02/2026", "In": "1:00 PM",
             "End Date": "09/02/2026", "Out": "5:00 PM", "Hourly rate (USD)": 22}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "02_multi_employee_split_shifts.xlsx")


# ---------------------------------------------------------------- 3
def f03_overnight_shifts():
    wb, ws = _wb()
    rows = [
        # span 8h, NOT eligible, overnight=True
        _row(FULL_COLUMNS, **{"First name": "Carla", "Last name": "Diaz",
             "Start Date": "09/03/2026", "In": "10:00 PM",
             "End Date": "09/04/2026", "Out": "6:00 AM", "Hourly rate (USD)": 26}),
        # span 13h, eligible, overnight=True
        _row(FULL_COLUMNS, **{"First name": "Derek", "Last name": "Cho",
             "Start Date": "09/03/2026", "In": "8:00 PM",
             "End Date": "09/04/2026", "Out": "9:00 AM", "Hourly rate (USD)": 23}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "03_overnight_shifts.xlsx")


# ---------------------------------------------------------------- 4
def f04_pto_sick_vacation():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "Ella", "Last name": "Fischer",
             "Type": "PTO", "Start Date": "09/05/2026", "In": "",
             "End Date": "09/05/2026", "Out": ""}),
        _row(FULL_COLUMNS, **{"First name": "Ella", "Last name": "Fischer",
             "Type": "Sick", "Start Date": "09/06/2026", "In": "",
             "End Date": "09/06/2026", "Out": ""}),
        _row(FULL_COLUMNS, **{"First name": "Frank", "Last name": "Osei",
             "Type": "Vacation", "Start Date": "09/06/2026", "In": "",
             "End Date": "09/06/2026", "Out": ""}),
        # one real shift so the file isn't purely time-off
        _row(FULL_COLUMNS, **{"First name": "Frank", "Last name": "Osei",
             "Type": "Shift", "Start Date": "09/07/2026", "In": "9:00 AM",
             "End Date": "09/07/2026", "Out": "3:00 PM", "Hourly rate (USD)": 21}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "04_pto_sick_vacation.xlsx")


# ---------------------------------------------------------------- 5 / 6
def f05_missing_clock_in():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "Grace", "Last name": "Kim",
             "Start Date": "09/08/2026", "In": "",
             "End Date": "09/08/2026", "Out": "5:00 PM"}),
        _row(FULL_COLUMNS, **{"First name": "Grace", "Last name": "Kim",
             "Start Date": "09/09/2026", "In": "9:00 AM",
             "End Date": "09/09/2026", "Out": "3:00 PM"}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "05_missing_clock_in.xlsx")


def f06_missing_clock_out():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "Hassan", "Last name": "Ali",
             "Start Date": "09/10/2026", "In": "8:00 AM",
             "End Date": "09/10/2026", "Out": ""}),
        _row(FULL_COLUMNS, **{"First name": "Hassan", "Last name": "Ali",
             "Start Date": "09/11/2026", "In": "8:00 AM",
             "End Date": "09/11/2026", "Out": "4:00 PM"}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "06_missing_clock_out.xlsx")


# ---------------------------------------------------------------- 7
def f07_blank_rows():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "Ivy", "Last name": "Tran",
             "Start Date": "09/12/2026", "In": "9:00 AM",
             "End Date": "09/12/2026", "Out": "5:00 PM"}),
        _row(FULL_COLUMNS),  # fully blank
        _row(FULL_COLUMNS),  # fully blank
        _row(FULL_COLUMNS, **{"First name": "Jack", "Last name": "Doyle",
             "Start Date": "09/13/2026", "In": "9:00 AM",
             "End Date": "09/13/2026", "Out": "8:00 PM"}),  # 11h, eligible
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "07_blank_rows.xlsx")


# ---------------------------------------------------------------- 8
def f08_duplicate_full_names():
    wb, ws = _wb()
    rows = [
        # two DIFFERENT "Sam Rivera"s, overlapping same day -> manual_review
        _row(FULL_COLUMNS, **{"First name": "Sam", "Last name": "Rivera",
             "Job code": "STORE-A", "Start Date": "09/14/2026", "In": "8:00 AM",
             "End Date": "09/14/2026", "Out": "4:00 PM"}),
        _row(FULL_COLUMNS, **{"First name": "Sam", "Last name": "Rivera",
             "Job code": "STORE-B", "Start Date": "09/14/2026", "In": "2:00 PM",
             "End Date": "09/14/2026", "Out": "10:00 PM"}),
        # a second, NON-overlapping same-name pair on another day -> must NOT
        # be flagged (proves the detector isn't just "name appears twice")
        _row(FULL_COLUMNS, **{"First name": "Sam", "Last name": "Rivera",
             "Job code": "STORE-A", "Start Date": "09/15/2026", "In": "8:00 AM",
             "End Date": "09/15/2026", "Out": "12:00 PM"}),
        _row(FULL_COLUMNS, **{"First name": "Sam", "Last name": "Rivera",
             "Job code": "STORE-B", "Start Date": "09/15/2026", "In": "1:00 PM",
             "End Date": "09/15/2026", "Out": "5:00 PM"}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "08_duplicate_full_names.xlsx")


# ---------------------------------------------------------------- 9
def f09_reordered_columns():
    shuffled = ["Job code", "Out", "End Date", "Last name", "Hourly rate (USD)",
                "In", "Start Date", "First name", "Type", "Scheduled shift title"]
    wb, ws = _wb(columns=shuffled)
    rows = [_row(shuffled, **{
        "First name": "Karen", "Last name": "Blake", "Type": "Shift",
        "Job code": "OPS", "Start Date": "09/16/2026", "In": "9:00 AM",
        "End Date": "09/16/2026", "Out": "6:00 PM", "Hourly rate (USD)": 27,
    })]
    _write_rows(ws, shuffled, rows)
    return save(wb, "09_reordered_columns.xlsx")


# ---------------------------------------------------------------- 10
def f10_additional_unknown_columns():
    cols = FULL_COLUMNS[:8] + ["Department", "Cost Center", "GPS Coordinates",
                                "Badge ID"] + FULL_COLUMNS[8:]
    wb, ws = _wb(columns=cols)
    rows = [_row(cols, **{
        "First name": "Leo", "Last name": "Marsh", "Start Date": "09/17/2026",
        "In": "9:00 AM", "End Date": "09/17/2026", "Out": "5:30 PM",
        "Department": "Warehouse", "Cost Center": "CC-402",
        "GPS Coordinates": "40.7128,-74.0060", "Badge ID": "B-9981",
    })]
    _write_rows(ws, cols, rows)
    return save(wb, "10_additional_unknown_columns.xlsx")


# ---------------------------------------------------------------- 11
def f11_header_only():
    wb, ws = _wb()
    return save(wb, "11_header_only.xlsx")


# ---------------------------------------------------------------- 12 (csv)
def f12_csv_export():
    import csv
    path = os.path.join(HERE, "12_csv_export.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FULL_COLUMNS)
        w.writerow(_row(FULL_COLUMNS, **{
            "First name": "Mona", "Last name": "Habib", "Start Date": "09/18/2026",
            "In": "9:00 AM", "End Date": "09/18/2026", "Out": "5:00 PM",
            "Hourly rate (USD)": 25,
        }))
    print("  wrote", os.path.basename(path))
    return path


# ---------------------------------------------------------------- 13
def f13_multiple_worksheets():
    wb, ws = _wb(sheet_name="Timeclock Timesheet Overview")
    rows = [_row(FULL_COLUMNS, **{
        "First name": "Nadia", "Last name": "Petrov", "Start Date": "09/19/2026",
        "In": "9:00 AM", "End Date": "09/19/2026", "Out": "8:00 PM",
    })]  # 11h -> eligible
    _write_rows(ws, FULL_COLUMNS, rows)
    decoy = wb.create_sheet("Summary Pivot")
    decoy.cell(row=1, column=1, value="This sheet is a decoy summary/pivot tab")
    decoy.cell(row=2, column=1, value="Total Hours")
    decoy.cell(row=2, column=2, value=11)
    return save(wb, "13_multiple_worksheets.xlsx")


# ---------------------------------------------------------------- 14
def f14_different_worksheet_name():
    wb, ws = _wb(sheet_name="Export_2026_09_20 FINAL v3")
    rows = [_row(FULL_COLUMNS, **{
        "First name": "Omar", "Last name": "Said", "Start Date": "09/20/2026",
        "In": "9:00 AM", "End Date": "09/20/2026", "Out": "5:00 PM",
    })]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "14_different_worksheet_name.xlsx")


# ---------------------------------------------------------------- 15
def f15_excel_native_datetime():
    wb, ws = _wb()
    for c, name in enumerate(FULL_COLUMNS, start=1):
        ws.cell(row=1, column=c, value=name)
    ci = {name: i + 1 for i, name in enumerate(FULL_COLUMNS)}
    ws.cell(row=2, column=ci["First name"], value="Priya")
    ws.cell(row=2, column=ci["Last name"], value="Nair")
    ws.cell(row=2, column=ci["Start Date"], value=dt.date(2026, 9, 21))
    ws.cell(row=2, column=ci["In"], value=dt.time(9, 0))
    ws.cell(row=2, column=ci["End Date"], value=dt.date(2026, 9, 21))
    ws.cell(row=2, column=ci["Out"], value=dt.time(17, 30))
    ws.cell(row=2, column=ci["Start Date"]).number_format = "MM/DD/YYYY"
    ws.cell(row=2, column=ci["In"]).number_format = "h:mm AM/PM"
    ws.cell(row=2, column=ci["End Date"]).number_format = "MM/DD/YYYY"
    ws.cell(row=2, column=ci["Out"]).number_format = "h:mm AM/PM"
    return save(wb, "15_excel_native_datetime.xlsx")


# ---------------------------------------------------------------- 16
def f16_text_formatted_datetime():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "Quinn", "Last name": "Adler",
             "Start Date": "2026-09-22", "In": "09:00",
             "End Date": "2026-09-22", "Out": "17:00"}),
        _row(FULL_COLUMNS, **{"First name": "Rosa", "Last name": "Bianchi",
             "Start Date": "September 23, 2026", "In": "9:00am",
             "End Date": "September 23, 2026", "Out": "6:00pm"}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "16_text_formatted_datetime.xlsx")


# ---------------------------------------------------------------- 17
def f17_large_monthly_export():
    wb, ws = _wb()
    first_names = ["Ava", "Ben", "Cleo", "Dan", "Eve", "Finn", "Gia", "Hugo",
                   "Iris", "Jax", "Kira", "Leo2", "Mira", "Nico", "Opal",
                   "Paz", "Quy", "Rae", "Sena", "Theo", "Uma", "Vik", "Wren",
                   "Xia", "Yara"]
    last_names = ["Adams", "Boyd", "Cruz", "Diaz2", "Ellis", "Frost", "Gomez",
                  "Hale", "Ito", "Jung", "Kelly", "Lund", "Moss", "Nash",
                  "Ochoa", "Pratt", "Quinn2", "Reyes", "Soto", "Tate", "Ueda",
                  "Vance", "Ward", "Xu", "York"]
    rows = []
    for i, (fn, ln) in enumerate(zip(first_names, last_names)):
        for day in range(1, 23):  # ~22 workdays, one shift each
            d = f"09/{day:02d}/2026" if day <= 30 else f"10/{day-30:02d}/2026"
            span_long = (i + day) % 5 == 0     # ~1 in 5 days exceeds threshold
            out_h = "9:00 PM" if span_long else "5:00 PM"
            rows.append(_row(FULL_COLUMNS, **{
                "First name": fn, "Last name": ln, "Start Date": d,
                "In": "9:00 AM", "End Date": d, "Out": out_h,
                "Hourly rate (USD)": 20 + (i % 10),
            }))
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "17_large_monthly_export.xlsx")


# ---------------------------------------------------------------- 18
def f18_mixed_valid_invalid():
    wb, ws = _wb()
    rows = [
        # valid, not eligible
        _row(FULL_COLUMNS, **{"First name": "Zane", "Last name": "Colt",
             "Start Date": "09/24/2026", "In": "9:00 AM",
             "End Date": "09/24/2026", "Out": "3:00 PM"}),
        # valid, eligible
        _row(FULL_COLUMNS, **{"First name": "Ada", "Last name": "Byron",
             "Start Date": "09/24/2026", "In": "7:00 AM",
             "End Date": "09/24/2026", "Out": "7:00 PM"}),
        # missing clock out
        _row(FULL_COLUMNS, **{"First name": "Cy", "Last name": "Drax",
             "Start Date": "09/25/2026", "In": "9:00 AM",
             "End Date": "09/25/2026", "Out": ""}),
        # missing clock in
        _row(FULL_COLUMNS, **{"First name": "Cy", "Last name": "Drax",
             "Start Date": "09/26/2026", "In": "",
             "End Date": "09/26/2026", "Out": "5:00 PM"}),
        # Out before In (same day, genuine data error - not overnight)
        _row(FULL_COLUMNS, **{"First name": "Eve", "Last name": "Frost2",
             "Start Date": "09/27/2026", "In": "5:00 PM",
             "End Date": "09/27/2026", "Out": "9:00 AM"}),
        # invalid date range (End Date before Start Date)
        _row(FULL_COLUMNS, **{"First name": "Gus", "Last name": "Holt",
             "Start Date": "09/28/2026", "In": "9:00 AM",
             "End Date": "09/27/2026", "Out": "5:00 PM"}),
        # PTO, no clock times - expected, not an error
        _row(FULL_COLUMNS, **{"First name": "Zane", "Last name": "Colt",
             "Type": "PTO", "Start Date": "09/29/2026", "In": "",
             "End Date": "09/29/2026", "Out": ""}),
        # fully blank row
        _row(FULL_COLUMNS),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "18_mixed_valid_invalid.xlsx")


# ---------------------------------------------------------------- 19
def f19_non_english_names():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "מיכאל",  # מיכאל
             "Last name": "כהן",  # כהן
             "Start Date": "09/30/2026", "In": "9:00 AM",
             "End Date": "09/30/2026", "Out": "6:00 PM"}),
        _row(FULL_COLUMNS, **{"First name": "أحمد",  # أحمد
             "Last name": "السيد",  # السيد
             "Start Date": "10/01/2026", "In": "8:00 AM",
             "End Date": "10/01/2026", "Out": "4:00 PM"}),
        _row(FULL_COLUMNS, **{"First name": "Елена",  # Елена
             "Last name": "Петрова",  # Петрова
             "Start Date": "10/02/2026", "In": "9:00 AM",
             "End Date": "10/02/2026", "Out": "8:00 PM"}),  # 11h eligible
        _row(FULL_COLUMNS, **{"First name": "中文",  # 中文
             "Last name": "名字",  # 名字
             "Start Date": "10/03/2026", "In": "9:00 AM",
             "End Date": "10/03/2026", "Out": "5:00 PM"}),
        _row(FULL_COLUMNS, **{"First name": "José",
             "Last name": "François",
             "Start Date": "10/04/2026", "In": "9:00 AM",
             "End Date": "10/04/2026", "Out": "5:00 PM"}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "19_non_english_names.xlsx")


# ---------------------------------------------------------------- 20
def f20_special_characters():
    wb, ws = _wb()
    rows = [
        _row(FULL_COLUMNS, **{"First name": "Seán", "Last name": "O'Brien",
             "Job code": "R&D", "Start Date": "10/05/2026", "In": "9:00 AM",
             "End Date": "10/05/2026", "Out": "5:00 PM",
             "Start - location": "Café “Central”"}),
        _row(FULL_COLUMNS, **{"First name": "Anne-Marie", "Last name": "Smith-Jones",
             "Job code": "OPS/QA", "Start Date": "10/06/2026", "In": "9:00 AM",
             "End Date": "10/06/2026", "Out": "8:00 PM",  # 11h eligible
             "Start - location": "Warehouse – Bay #5"}),
        _row(FULL_COLUMNS, **{"First name": "D'Angelo", "Last name": "St. Clair",
             "Job code": "OPS*", "Start Date": "10/07/2026", "In": "9:00 AM",
             "End Date": "10/07/2026", "Out": "3:00 PM",
             "Employee notes": "Note w/ emoji \U0001F680 and quotes ‘like this’"}),
    ]
    _write_rows(ws, FULL_COLUMNS, rows)
    return save(wb, "20_special_characters.xlsx")


ALL = [
    f01_standard_one_employee_one_shift, f02_multi_employee_split_shifts,
    f03_overnight_shifts, f04_pto_sick_vacation, f05_missing_clock_in,
    f06_missing_clock_out, f07_blank_rows, f08_duplicate_full_names,
    f09_reordered_columns, f10_additional_unknown_columns, f11_header_only,
    f12_csv_export, f13_multiple_worksheets, f14_different_worksheet_name,
    f15_excel_native_datetime, f16_text_formatted_datetime,
    f17_large_monthly_export, f18_mixed_valid_invalid,
    f19_non_english_names, f20_special_characters,
]

if __name__ == "__main__":
    print(f"Generating {len(ALL)} QA fixtures into {HERE} ...")
    for fn in ALL:
        fn()
    print("Done.")
