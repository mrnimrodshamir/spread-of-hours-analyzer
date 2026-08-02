# Payroll Audit — Spread of Hours Analyzer

**Built for the Connecteam Technical Product & Integration Specialist home assignment.**
This is a demo prototype, not an official Connecteam product, and does not use Connecteam's logo or branding.

---

## 1. Product Overview

A Streamlit dashboard that takes a Connecteam Timesheet Overview export (`.xlsx` or `.csv`) and identifies every workday eligible for a **Spread of Hours** premium — reviewing KPIs, drilling into individual flagged days, surfacing data-quality issues, and exporting a fully-annotated 3-sheet **Payroll Report**.

## 2. Business Problem

Under labor regulations such as New York State's Spread of Hours rule, when an employee's workday — from the start of their first shift to the end of their last shift — spans more than 10 hours, the employer owes a flat premium for that day, **regardless of how many hours were actually worked** within that span. Manually scanning a timesheet export for this is slow and error-prone, especially with split shifts, overnight shifts, and multi-shift days.

## 3. User Workflow

1. Upload a Connecteam Timesheet Overview export (`.xlsx` or `.csv`).
2. The app validates the file, parses shifts, calculates workday spans, and identifies eligible workdays.
3. Review KPIs and insights on the **Overview** tab.
4. Drill into individual eligible days on the **Eligible Workdays** tab (click a row for full shift detail).
5. Review any data-quality issues on the **Data Issues** tab — nothing is silently dropped.
6. Download the **Payroll Report** — a 3-sheet Excel workbook — from the **Export** tab.

## 4. Screenshots

| | |
|---|---|
| ![Landing](assets/screenshots/01_landing.png) Landing | ![Overview](assets/screenshots/03_overview_dashboard.png) Overview dashboard |
| ![Eligible Workdays](assets/screenshots/04_eligible_workdays_drawer.png) Eligible Workdays + detail drawer | ![Data Issues](assets/screenshots/06_data_issues.png) Data Issues |
| ![Export](assets/screenshots/07_export.png) Export | ![Excel Sheet 1](assets/screenshots/08_excel_sheet1_original_timesheet.png) Excel Sheet 1 |

More in `assets/screenshots/`, including the processing state, All Workdays tab, and Excel Sheets 2 & 3.

## 5. Technical Architecture

```
Upload
  → File Validation           (parser.py: extension, schema, empty-file checks)
  → Parser                    (parser.py: column resolution, date/time combining)
  → Normalized Shift Records  (one row per shift, has_clock_times flag)
  → Workday Aggregation       (logic.py: group by employee + Start Date)
  → Spread of Hours Logic     (logic.py: span calc, eligibility, manual-review overlap detection)
  → Dashboard                 (app.py: KPIs, tabs, charts, insights, detail drawer)
  → Excel Export              (export.py: 3-sheet workbook, formatting, highlighting)
```

**Why Python, Pandas, Streamlit, and openpyxl:** Pandas gives concise, testable groupby/aggregation semantics for the core span calculation; Streamlit turns that into an interactive dashboard with minimal boilerplate, ideal for a rapid prototype; openpyxl provides direct cell-level control (fills, freeze panes, autofilter) that a plain `df.to_excel()` can't, which matters for a payroll-facing deliverable.

Parsing (I/O), calculation (pure logic), export formatting, and presentation are kept in **separate modules** on purpose — `logic.py` and `export.py` can both be tested with plain DataFrames, no Streamlit or file dependency, which is what the `tests/` suite does.

## 6. Spread of Hours Logic

- **A "workday"** = one employee + one `Start Date`. All shifts sharing both are grouped together, even when an overnight shift's `Out` timestamp lands on the next calendar day — Connecteam's own `End Date` field is used directly, so no custom midnight-rollover logic is needed, and a *separate* shift on the *next* `Start Date` is correctly kept as its own workday, not merged into the overnight shift before it.
- **Daily Span** = earliest clock-in to latest clock-out for the day.
- **Worked Hours** = sum of each individual shift's own duration (excludes gaps between shifts).
- **Eligibility is based on Daily Span only, never on Worked Hours.** Example from the sample data: Daniel Cohen works 8:00 AM–12:00 PM and 4:00 PM–9:00 PM. Worked Hours = 9.00. Daily Span = 13.00 (includes the 4-hour gap). He's eligible because the *span* exceeds 10 hours, even though he only worked 9.
- **"Exceeds 10 hours" is strict**: exactly 10.00h is not eligible; 10.01h+ is.
- **Premium** is a flat, configurable amount (default $17.00), applied once per eligible workday regardless of shift count.
- **A row only affects a workday's span if it has valid, correctly-ordered clock-in AND clock-out timestamps.** Rows with a missing timestamp, or with `Out` at or before `In` (a genuine data error), are excluded from every calculation and instead surfaced on the **Data Issues** tab.

## 7. Installation Instructions

```bash
git clone https://github.com/mrnimrodshamir/spread-of-hours-analyzer.git
cd spread-of-hours-analyzer
pip install -r requirements.txt
```

## 8. Run Instructions

```bash
streamlit run app.py
```

Then open the local URL Streamlit prints and upload a `.xlsx` or `.csv` file, or try the included fictional sample at `tests/sample_connecteam_timesheet.xlsx`.

## 9. Test Instructions

```bash
python3 tests/test_logic.py
python3 tests/test_parser.py
python3 tests/test_export.py
```

**Exact result from a clean local run:** 34/34 + 13/13 + 22/22 = **69/69 checks passed.**

## 10. Excel Export Structure ("Payroll Report")

1. **Original Timesheet** — every original row and column, untouched, plus seven appended columns: `Spread Workday`, `Worked Hours`, `Daily Span`, `Eligible`, `Premium Amount`, `Validation Status` (`OK`, `Missing Clock Time`, `Invalid Time - Out before or equal to In`, or `Manual Review - Overlapping Shifts`), and `Review Note`. Rows belonging to an eligible workday are highlighted **green**; rows flagged for manual review are highlighted **amber** (taking precedence over green). `Premium Amount` appears **only once per eligible workday**, on its first source row — every other row of that day is blank with a Review Note explaining why, so the column can never be double-summed. Header is frozen; an autofilter is applied; columns are auto-sized.
2. **Eligible Workdays** — one row per eligible workday only, with a summary totals block (Total Workdays Analyzed, Eligible Workdays, Total Premium Owed) above the table, plus a `Reason` and `Validation Status` column.
3. **All Workdays** — one row per workday, eligible and not, with the same summary totals block.

## 11. Assumptions & Limitations

1. **Employee identity is name-based — a real limitation, not an edge case.** The real Connecteam export used to build this tool has no unique employee ID column, only `First name`/`Last name`. `Job code` was considered as a substitute and rejected — it's a per-shift attribute, not a stable per-person ID. Two different real employees who happen to share a name will have their shifts merged into one "employee." If their shifts don't overlap in time, this is **silent and undetectable** with the fields available in this export. What the tool *can* detect: if two shifts under the same name physically **overlap** in time on the same day, that's impossible for one real person, so the workday is flagged for **manual review** (visible in the sidebar warning, the Data Issues tab, and the export's Validation Status). This produces zero false positives on legitimate long-gap single-person days (verified by test), but it only catches the overlapping case — non-overlapping name collisions are a documented, undetected gap.
2. **Insights are rule-based, not an LLM call.** The "Payroll Insights" panel is deterministic string templates over already-computed numbers.
3. **The premium is a flat, configurable amount**, not derived from wage rate.
4. **A blank clock time must never be silently treated as midnight** — an earlier version of the date/time combiner had exactly this bug; it's fixed and covered by a regression test.
5. **A row with both timestamps present but `Out` at or before `In` must be fully excluded from span/worked-hours calculations**, not produce a negative span. This was a real bug caught during manual verification (a synthetic invalid-time row produced a −8.0h span before the fix) and is now covered by a regression test.
6. **Filtering a completely empty results frame (e.g. a header-only file) must not silently drop all its columns.** This is a subtle pandas behavior (an empty object-dtype boolean column, when used as a filter mask, drops every column, not just rows) that broke every export sheet builder on a header-only file until `logic.py` was fixed to give that column an explicit `bool` dtype. Covered by a regression test.

## 12. Prototype vs. Production

| Prototype (this repo) | Production recommendation |
|---|---|
| Reads a manually-exported `.xlsx`/`.csv` file | Ingest directly via the Connecteam API |
| Groups employees by parsed full name | Group by the Connecteam **User ID** (or another immutable ID) |
| No authentication | Authentication and role-based access control |
| No persistence | Secure storage of uploaded/processed data |
| No audit trail | Audit logs for every payroll calculation run |
| Manual upload | Scheduled/automated payroll checks |
| Single hardcoded jurisdiction (NY, $17, 10h) | Configurable per-jurisdiction rule sets |
| Standalone tool | Integration into the actual payroll workflow/export pipeline |

## 13. Privacy Note

Uploaded files are processed **locally within the app session** — the Streamlit app does not upload, log, or transmit the file contents anywhere else. No data persists after the session ends.

## 14. Synthetic Data Disclaimer

**All employee names, roles, departments, and records in this repository (`tests/sample_connecteam_timesheet.xlsx`/`.csv`, `sample_output/payroll_audit_report.xlsx`, and the tables below) are entirely fictional, created solely for this demonstration.** None of it represents real Connecteam employees, customers, or personal data. The original real (header-only, zero-data-row) Connecteam export used to verify the column schema during development is **not included** in this repository.

**Sample fictional employee roster:**

| Employee | Role | Department | Location |
|---|---|---|---|
| Maya Levin | Customer Success Manager | Customer Success | Tel Aviv |
| Daniel Cohen | Product Support Specialist | Support | Tel Aviv |
| Noa Shalev | Implementation Manager | Implementation | New York |
| Amir Ben-David | Technical Integration Specialist | Integrations | Tel Aviv |
| Emily Carter | Account Executive | Sales | New York |
| Liam Brooks | Customer Onboarding Specialist | Customer Success | London |
| Yael Barak | Operations Coordinator | Operations | Tel Aviv |
| Sofia Martinez | Payroll Operations Specialist | Operations | New York |
| Ethan Miller | Support Team Lead | Support | New York |
| Maya Levin *(different person, same name — intentional collision case)* | Office Operations Associate | Operations | London |

**Sample eligible workdays (from `sample_output/payroll_audit_report.xlsx`):**

| Employee | Date | Worked Hours | Daily Span | Premium | Reason |
|---|---|---|---|---|---|
| Daniel Cohen | 2026-07-08 | 9.00 | 13.00 | $17.00 | 13h span > 10h threshold |
| Noa Shalev | 2026-07-13 | 10.00 | 23.00 | $17.00 | 23h span > 10h threshold |
| Amir Ben-David | 2026-07-16 | 9.75 | 12.25 | $17.00 | 12.25h span > 10h threshold |
| Maya Levin | 2026-07-22 | 16.00 | 13.00 | $17.00 | 13h span > 10h threshold (also flagged for manual review — overlapping shifts) |

## 15. Future Improvements

- Connecteam API ingestion instead of manual file upload
- Group by Connecteam User ID instead of parsed name
- Authentication and access control
- Secure storage and audit logs for payroll runs
- Scheduled/automated payroll checks
- Configurable per-jurisdiction rule sets (span threshold, premium amount/formula)
- Direct integration into a payroll processing workflow

---

## Project Structure

```
spread-of-hours-analyzer/
├── app.py                       Streamlit dashboard - layout and interaction only
├── parser.py                    Reads .xlsx/.csv, resolves columns, normalizes rows
├── logic.py                     Pure spread-of-hours + worked-hours + manual-review calculation
├── export.py                    Builds the 3-sheet formatted Payroll Report (openpyxl)
├── insights.py                  Rule-based Payroll Insights generator (not an LLM call)
├── utils.py                     Display/formatting helpers for the UI
├── requirements.txt
├── LICENSE
├── .gitignore
├── assets/
│   └── screenshots/             Real screenshots from the verification pass
├── tests/
│   ├── test_logic.py            Core business logic (34 checks)
│   ├── test_parser.py           File-format edge cases (13 checks)
│   ├── test_export.py           Excel export structure/formatting (22 checks)
│   ├── generate_sample_data.py  Builds the fictional sample dataset
│   ├── sample_connecteam_timesheet.xlsx
│   └── sample_connecteam_timesheet.csv
└── sample_output/
    └── payroll_audit_report.xlsx   Real output from analyzing the sample file
```

## Exact commands to run locally

```bash
git clone https://github.com/mrnimrodshamir/spread-of-hours-analyzer.git
cd spread-of-hours-analyzer
pip install -r requirements.txt
streamlit run app.py
```

```bash
python3 tests/test_logic.py
python3 tests/test_parser.py
python3 tests/test_export.py
```
