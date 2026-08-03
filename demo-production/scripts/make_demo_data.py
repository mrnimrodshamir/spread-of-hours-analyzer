"""
Builds the deterministic fictional timesheet used in the demo video.

Every name is invented. The dataset is hand-tuned so the demo shows, in one
short file: a clear split-shift eligible day, an overnight day, a three-shift
day, an exactly-10-hour day that is deliberately NOT eligible, a missing
clock-out, and an overlapping-shift manual-review case.

Expected result at the New York preset (10h / $17):
    7 employees | 6 workdays | 4 eligible | $68.00 | 1 manual review
"""
import os
import openpyxl

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "assets", "demo_timesheet.xlsx")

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


def row(first, last, sd, i, ed, o, job, loc="Downtown Branch"):
    return [first, last, "Shift", "Shift", job, "", "", sd, i, loc, "Mobile App",
            ed, o, loc, "Mobile App", "", "", "", 18.0, "", "", "", "", "", "",
            "", "", "", "", "", "", ""]


ROWS = [
    # Maya Levin - split shift, 8h worked but 13h span -> the headline example
    row("Maya", "Levin", "07/06/2026", "8:00 AM", "07/06/2026", "12:00 PM", "OPS"),
    row("Maya", "Levin", "07/06/2026", "5:00 PM", "07/06/2026", "9:00 PM", "OPS"),

    # Daniel Cohen - ordinary same-day shift, not eligible
    row("Daniel", "Cohen", "07/07/2026", "9:00 AM", "07/07/2026", "5:00 PM", "SUPPORT"),

    # Noa Shalev - early shift plus an overnight shift, 23h span
    row("Noa", "Shalev", "07/08/2026", "6:00 AM", "07/08/2026", "10:00 AM", "IMPL"),
    row("Noa", "Shalev", "07/08/2026", "11:00 PM", "07/09/2026", "5:00 AM", "IMPL"),

    # Amir Ben-David - three shifts in one day, 12.25h span
    row("Amir", "Ben-David", "07/09/2026", "7:00 AM", "07/09/2026", "11:00 AM", "INTEG"),
    row("Amir", "Ben-David", "07/09/2026", "12:00 PM", "07/09/2026", "3:30 PM", "INTEG"),
    row("Amir", "Ben-David", "07/09/2026", "5:00 PM", "07/09/2026", "7:15 PM", "INTEG"),

    # Emily Carter - exactly 10 hours, deliberately NOT eligible
    row("Emily", "Carter", "07/10/2026", "9:00 AM", "07/10/2026", "7:00 PM", "SALES"),

    # Liam Brooks - missing clock-out -> data issue
    row("Liam", "Brooks", "07/13/2026", "9:00 AM", "07/13/2026", "", "ONBOARD"),

    # Sofia Martinez - overlapping shifts under one name -> manual review
    row("Sofia", "Martinez", "07/14/2026", "8:00 AM", "07/14/2026", "4:00 PM", "PAYROLL"),
    row("Sofia", "Martinez", "07/14/2026", "2:00 PM", "07/14/2026", "7:00 PM", "PAYROLL"),
]

if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "All Employees"
    ws.append(COLUMNS)
    for r in ROWS:
        ws.append(r)
    wb.save(OUT)
    print("wrote", OUT)

    # Verify the numbers the narration will claim.
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))
    from parser import load_with_raw
    from logic import analyze
    raw, shifts = load_with_raw(OUT)
    res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    d = res.daily
    print(f"employees={shifts['employee'].nunique()} workdays={len(d)} "
          f"eligible={int(d['flagged'].sum())} premium=${res.total_premium_owed:,.2f} "
          f"manual_review={res.manual_review.shape[0]} incomplete={len(res.incomplete)}")
    print(d[["employee", "workday", "worked_hours", "span_hours",
             "shift_count", "overnight", "flagged", "manual_review"]].to_string(index=False))
