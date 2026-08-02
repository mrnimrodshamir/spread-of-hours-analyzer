"""
Generates a realistic SYNTHETIC Connecteam timesheet export for demo/testing
purposes, matching the exact real column schema.

IMPORTANT: All employee names, roles, departments, and locations below are
FICTIONAL, created solely for this demonstration. None of this represents
real Connecteam employees, customers, or personal data.

Each block documents which required test scenario it demonstrates.
"""
import openpyxl
from openpyxl.styles import Font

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

# Fictional employee roster (name, role/job code, location) - for README table only.
FICTIONAL_EMPLOYEES = [
    ("Maya Levin", "Customer Success Manager", "Customer Success", "Tel Aviv"),
    ("Daniel Cohen", "Product Support Specialist", "Support", "Tel Aviv"),
    ("Noa Shalev", "Implementation Manager", "Implementation", "New York"),
    ("Amir Ben-David", "Technical Integration Specialist", "Integrations", "Tel Aviv"),
    ("Emily Carter", "Account Executive", "Sales", "New York"),
    ("Liam Brooks", "Customer Onboarding Specialist", "Customer Success", "London"),
    ("Yael Barak", "Operations Coordinator", "Operations", "Tel Aviv"),
    ("Sofia Martinez", "Payroll Operations Specialist", "Operations", "New York"),
    ("Ethan Miller", "Support Team Lead", "Support", "New York"),
    ("Maya Levin", "Office Operations Associate", "Operations", "London"),  # intentional name collision
]


def row(first, last, start_date, in_time, start_loc, end_date, out_time, end_loc,
        shift_title="Shift", type_="Shift", job_code="", hourly_rate=28.00, notes=""):
    return [
        first, last, shift_title, type_, job_code, "", "",
        start_date, in_time, start_loc, "Mobile App",
        end_date, out_time, end_loc, "Mobile App",
        notes, "", "", hourly_rate, "", "", "", "", "", "", "", "", "", "", "", "",
    ]


rows = []

# 1. Maya Levin (CS Manager, TLV) - standard workday under 10h -> NOT eligible
rows.append(row("Maya", "Levin", "07/06/2026", "9:00 AM", "Tel Aviv HQ",
                 "07/06/2026", "5:00 PM", "Tel Aviv HQ", job_code="CS-MGR"))

# 2. Daniel Cohen (Support, TLV) - split shift, span 13h > 10h -> ELIGIBLE
rows.append(row("Daniel", "Cohen", "07/08/2026", "8:00 AM", "Tel Aviv HQ",
                 "07/08/2026", "12:00 PM", "Tel Aviv HQ", job_code="SUPPORT"))
rows.append(row("Daniel", "Cohen", "07/08/2026", "4:00 PM", "Tel Aviv HQ",
                 "07/08/2026", "9:00 PM", "Tel Aviv HQ", job_code="SUPPORT"))

# 3. Noa Shalev (Implementation, NY) - overnight shift + early shift same Start Date -> 23h span -> ELIGIBLE
rows.append(row("Noa", "Shalev", "07/13/2026", "6:00 AM", "NY Office",
                 "07/13/2026", "10:00 AM", "NY Office", job_code="IMPL"))
rows.append(row("Noa", "Shalev", "07/13/2026", "11:00 PM", "NY Office",
                 "07/14/2026", "5:00 AM", "NY Office", job_code="IMPL"))

# 4. Amir Ben-David (Integrations, TLV) - THREE shifts in one day, span 12.25h -> ELIGIBLE
rows.append(row("Amir", "Ben-David", "07/16/2026", "7:00 AM", "Tel Aviv HQ",
                 "07/16/2026", "11:00 AM", "Tel Aviv HQ", job_code="INTEG"))
rows.append(row("Amir", "Ben-David", "07/16/2026", "12:00 PM", "Tel Aviv HQ",
                 "07/16/2026", "3:30 PM", "Tel Aviv HQ", job_code="INTEG"))
rows.append(row("Amir", "Ben-David", "07/16/2026", "5:00 PM", "Tel Aviv HQ",
                 "07/16/2026", "7:15 PM", "Tel Aviv HQ", job_code="INTEG"))

# 5. Emily Carter (Sales, NY) - EXACTLY 10.0h span -> boundary, NOT eligible
rows.append(row("Emily", "Carter", "07/09/2026", "9:00 AM", "NY Office",
                 "07/09/2026", "7:00 PM", "NY Office", job_code="SALES"))

# 6. Liam Brooks (Onboarding, London) - MISSING CLOCK-OUT
rows.append(row("Liam", "Brooks", "07/14/2026", "9:00 AM", "London Office",
                 "07/14/2026", "", "", job_code="ONBOARD"))

# 7. Yael Barak (Operations, TLV) - MISSING CLOCK-IN
rows.append(row("Yael", "Barak", "07/15/2026", "", "",
                 "07/15/2026", "5:00 PM", "Tel Aviv HQ", job_code="OPS"))

# 8. Sofia Martinez (Payroll Ops, NY) - INVALID TIME (Out before In)
rows.append(row("Sofia", "Martinez", "07/17/2026", "5:00 PM", "NY Office",
                 "07/17/2026", "9:00 AM", "NY Office", job_code="PAYROLL"))

# 9. Ethan Miller (Support Lead, NY) - PTO row (no clock times) + a normal eligible-adjacent shift
rows.append(row("Ethan", "Miller", "07/20/2026", "", "",
                 "07/20/2026", "", "", shift_title="Time Off", type_="Paid Time Off", job_code="SUPPORT-LEAD"))
rows.append(row("Ethan", "Miller", "07/21/2026", "8:00 AM", "NY Office",
                 "07/21/2026", "3:00 PM", "NY Office", job_code="SUPPORT-LEAD"))

# 10. DUPLICATE NAME COLLISION: two DIFFERENT real people both named "Maya Levin"
#     with OVERLAPPING shifts on the same Start Date -> triggers manual_review
rows.append(row("Maya", "Levin", "07/22/2026", "8:00 AM", "Tel Aviv HQ",
                 "07/22/2026", "4:00 PM", "Tel Aviv HQ", job_code="CS-MGR"))
rows.append(row("Maya", "Levin", "07/22/2026", "1:00 PM", "London Office",
                 "07/22/2026", "9:00 PM", "London Office", job_code="OPS-ASSOC"))

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "All Employees"
ws.append(COLUMNS)
for c in ws[1]:
    c.font = Font(name="Arial", bold=True)
for r in rows:
    ws.append(r)
for c in ws[1]:
    ws.column_dimensions[c.column_letter].width = max(12, len(str(c.value)) + 2)
for row_cells in ws.iter_rows(min_row=2):
    for c in row_cells:
        c.font = Font(name="Arial")

out_path = "/home/claude/spread_of_hours/tests/sample_connecteam_timesheet.xlsx"
wb.save(out_path)
print(f"Wrote {out_path} with {len(rows)} data rows across {len(FICTIONAL_EMPLOYEES)} fictional employees")
