"""
export.py
---------
Builds the 3-sheet "Payroll Report" Excel export:

  1. "Original Timesheet"  - every original row, untouched, plus appended
     computed columns (Spread Workday, Worked Hours, Daily Span, Eligible,
     Premium Amount, Validation Status, Review Note). Rows belonging to an
     eligible workday are visually marked with a green fill. Premium Amount
     is shown ONLY on the first original row of each eligible workday - every
     other row of that same workday is blank, with a Review Note explaining
     why, so summing the column can never double-count a day's premium.
  2. "Eligible Workdays"    - one row per eligible workday only, with summary
     totals at the top.
  3. "All Workdays"         - one row per workday, eligible and not, with
     summary totals at the top.

Kept separate from app.py (UI) and logic.py (pure calculation) because this
module does its own I/O (writing an .xlsx) and direct openpyxl formatting,
which is a distinct concern from either.
"""
from __future__ import annotations

import datetime as _dt
import io

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from logic import DEFAULT_THRESHOLD_HOURS, SpreadOfHoursResult
from rules import RuleConfig, default_rule

# Sheets 2 and 3 open with a compact metadata + totals block, then one blank
# spacer row, then the real table header. Exported so tests and callers read
# the position from here instead of hard-coding it.
SUMMARY_BLOCK_ROWS = 12
TABLE_HEADER_ROW = SUMMARY_BLOCK_ROWS + 2  # 8 block rows + 1 spacer + 1

HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
BODY_FONT = Font(name="Arial")
TOTALS_FONT = Font(name="Arial", bold=True)
ELIGIBLE_FILL = PatternFill("solid", fgColor="C6EFCE")  # Excel's standard "good" green
MANUAL_REVIEW_FILL = PatternFill("solid", fgColor="FFEB9C")  # standard "neutral" amber

PREMIUM_ONCE_NOTE = "Premium is counted once per employee per eligible workday - not repeated per shift row."


def _validation_status(row) -> str:
    if row.get("manual_review"):
        return "Manual Review - Overlapping Shifts"
    in_dt, out_dt = row.get("in_dt"), row.get("out_dt")
    has_in = pd.notna(in_dt)
    has_out = pd.notna(out_dt)
    if has_in and has_out and out_dt <= in_dt:
        return "Invalid Time - Out before or equal to In"
    if not row.get("has_clock_times", True):
        # logic.classify_issues() already distinguishes an EXPECTED non-shift
        # row (PTO/Sick/Vacation - has a Type, no clock times by design) from
        # a genuine data problem (blank Type, missing a clock time) and does
        # NOT flag the former as an issue. This export label must draw the
        # same line, or a payroll reviewer sees "Missing Clock Time" on a
        # correct PTO row and chases a problem that doesn't exist. Found via
        # QA fixture 04_pto_sick_vacation.
        row_type = str(row.get("type") or "").strip()
        if row_type:
            return f"Time Off / No Clock Event ({row_type})"
        return "Missing Clock Time"
    return "OK"


def build_original_timesheet_sheet(raw: pd.DataFrame, shifts: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """
    Every original row + appended columns:
      Spread Workday, Worked Hours, Daily Span, Eligible, Premium Amount
      (shown only on the first source row of that workday - see module
      docstring), Validation Status, Review Note.
    """
    per_shift = shifts.merge(
        daily.rename(columns={"workday": "start_date"}),
        on=["employee", "start_date"],
        how="left",
    )

    if per_shift.empty:
        # No shift rows at all (e.g. a header-only export) - nothing to
        # compute, but the sheet must still exist with the right columns
        # rather than crashing on string concatenation over an empty Series.
        out = raw.copy()
        for col in ["Spread Workday", "Overnight Shift", "Worked Hours", "Daily Span",
                    "Eligible", "Premium Amount", "Validation Status", "Review Note"]:
            out[col] = None
        return out

    per_shift["spread_workday"] = per_shift["employee"].astype(str) + " | " + per_shift["start_date"].astype(str)
    per_shift["eligible"] = per_shift["flagged"].fillna(False)
    # NaN from the left-join is truthy in Python, so it must be coerced to a
    # real bool BEFORE _validation_status checks it.
    per_shift["manual_review"] = per_shift["manual_review"].fillna(False).astype(bool)
    per_shift["validation_status"] = per_shift.apply(_validation_status, axis=1)

    per_shift = per_shift.sort_values("source_row")
    is_first_in_group = ~per_shift.duplicated(subset=["employee", "start_date"], keep="first")
    show_premium = is_first_in_group & per_shift["eligible"]

    per_shift["premium_display"] = None
    per_shift.loc[show_premium, "premium_display"] = per_shift.loc[show_premium, "premium_owed"]

    per_shift["review_note"] = ""
    # Every OTHER row of an eligible workday (not the first) gets an explicit note.
    same_day_not_first = per_shift["eligible"] & ~is_first_in_group
    per_shift.loc[same_day_not_first, "review_note"] = PREMIUM_ONCE_NOTE
    per_shift.loc[per_shift["manual_review"], "review_note"] = (
        per_shift.loc[per_shift["manual_review"], "manual_review_reason"].fillna(
            "Overlapping shifts under this name - possible duplicate employee."
        )
    )

    # Per-ROW overnight flag: whether that individual shift crossed midnight,
    # taken from the source's own Start/End dates.
    per_shift["overnight_row"] = per_shift["overnight_x"].fillna(False) \
        if "overnight_x" in per_shift.columns else per_shift["overnight"].fillna(False)
    per_shift["overnight_row"] = per_shift["overnight_row"].astype(bool).map(
        {True: "Yes", False: "No"})

    computed = per_shift.set_index("source_row")[[
        "spread_workday", "overnight_row", "worked_hours", "span_hours", "eligible",
        "premium_display", "validation_status", "review_note",
    ]]

    out = raw.copy()
    out = out.join(computed, how="left")
    out["eligible"] = out["eligible"].fillna(False)
    out["overnight_row"] = out["overnight_row"].fillna("No")
    out["validation_status"] = out["validation_status"].fillna("Skipped - No employee name")
    out["review_note"] = out["review_note"].fillna("")
    out = out.rename(columns={
        "spread_workday": "Spread Workday",
        "overnight_row": "Overnight Shift",
        "worked_hours": "Worked Hours",
        "span_hours": "Daily Span",
        "eligible": "Eligible",
        "premium_display": "Premium Amount",
        "validation_status": "Validation Status",
        "review_note": "Review Note",
    })
    return out


def build_eligible_workdays_sheet(daily: pd.DataFrame,
                                  threshold_hours: float = DEFAULT_THRESHOLD_HOURS) -> pd.DataFrame:
    elig = daily[daily["flagged"]].copy()
    # Uses the configured threshold rather than a hard-coded 10, so a custom
    # rule's Reason text matches the rule that was actually applied.
    elig["Reason"] = elig["span_hours"].map(
        lambda s: f"{s:.2f}h span > {threshold_hours:g}h threshold" if s else "")
    elig["Validation Status"] = elig["manual_review"].map(
        {True: "Manual Review - Overlapping Shifts", False: "OK"}
    )
    elig = elig.rename(columns={
        "employee": "Employee", "workday": "Date", "first_in": "First In",
        "last_out": "Last Out", "worked_hours": "Worked Hours",
        "span_hours": "Daily Span", "shift_count": "Shift Count", "overnight": "Overnight Shift",
        "premium_owed": "Premium",
    })
    return elig[["Employee", "Date", "First In", "Last Out", "Worked Hours",
                 "Daily Span", "Shift Count", "Overnight Shift", "Premium", "Reason", "Validation Status"]]


def build_all_workdays_sheet(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.copy()
    d["Validation Status"] = d["manual_review"].map(
        {True: "Manual Review - Overlapping Shifts", False: "OK"}
    )
    d = d.rename(columns={
        "employee": "Employee", "workday": "Date", "first_in": "First In",
        "last_out": "Last Out", "worked_hours": "Worked Hours",
        "span_hours": "Daily Span", "shift_count": "Shift Count", "overnight": "Overnight Shift",
        "flagged": "Eligible", "premium_owed": "Premium",
    })
    return d[["Employee", "Date", "First In", "Last Out", "Worked Hours",
              "Daily Span", "Shift Count", "Overnight Shift", "Eligible", "Premium", "Validation Status"]]


def _write_summary_block(ws, labels_values: list[tuple[str, object]], start_row: int = 1) -> int:
    """Write a small bold summary block at the top of a sheet; returns the
    next free row index for the real table to start at."""
    r = start_row
    for label, value in labels_values:
        ws.cell(row=r, column=1, value=label).font = TOTALS_FONT
        ws.cell(row=r, column=2, value=value).font = TOTALS_FONT
        r += 1
    r += 1  # blank spacer row
    return r


def _style_table(ws, df: pd.DataFrame, header_row: int, eligible_col: str | None = None,
                  manual_review_status_value: str | None = "Manual Review - Overlapping Shifts",
                  status_col: str | None = "Validation Status"):
    for c_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=header_row, column=c_idx, value=col_name)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")

    eligible_idx = list(df.columns).index(eligible_col) + 1 if eligible_col else None
    status_idx = list(df.columns).index(status_col) + 1 if status_col and status_col in df.columns else None

    for i, (_, row) in enumerate(df.iterrows()):
        r_idx = header_row + 1 + i
        is_eligible = bool(row[eligible_col]) if eligible_col else False
        is_review = bool(status_idx and row[status_col] == manual_review_status_value)
        for c_idx, col_name in enumerate(df.columns, start=1):
            val = row[col_name]
            if isinstance(val, float) and pd.isna(val):
                val = None
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = BODY_FONT
            if is_review:
                cell.fill = MANUAL_REVIEW_FILL
            elif is_eligible:
                cell.fill = ELIGIBLE_FILL

    last_row = header_row + len(df)
    last_col = len(df.columns)
    if last_row > header_row:
        ws.auto_filter.ref = f"A{header_row}:{get_column_letter(last_col)}{last_row}"

    for c_idx, col_name in enumerate(df.columns, start=1):
        max_content = max(
            [len(str(col_name))] + [len(str(v)) for v in df[col_name].astype(str).tolist()]
        ) if len(df) else len(str(col_name))
        width = max(12, min(42, max_content + 3))
        ws.column_dimensions[get_column_letter(c_idx)].width = width

    ws.freeze_panes = ws.cell(row=header_row + 1, column=1).coordinate


def build_excel(raw: pd.DataFrame, shifts: pd.DataFrame, result: SpreadOfHoursResult,
                rule: RuleConfig | None = None, analysis_date: str | None = None) -> bytes:
    """Build the full 3-sheet Payroll Report workbook and return it as bytes.

    `rule` records which configuration produced the numbers. It does not take
    part in any calculation - the thresholds it carries were already applied by
    logic.analyze() before this function is called. When omitted, the rule is
    reconstructed from the result so existing callers keep working.
    """
    daily = result.daily

    if rule is None:
        base = default_rule()
        rule = RuleConfig(base.key, base.name, result.threshold_hours,
                          result.premium_amount, base.currency)
    if analysis_date is None:
        analysis_date = _dt.date.today().isoformat()

    sheet1 = build_original_timesheet_sheet(raw, shifts, daily)
    sheet2 = build_eligible_workdays_sheet(daily, result.threshold_hours)
    sheet3 = build_all_workdays_sheet(daily)

    total_workdays = len(daily)
    eligible_workdays = int(daily["flagged"].sum()) if not daily.empty else 0
    total_premium = result.total_premium_owed

    # Rule metadata first, then the totals it produced.
    summary = [
        ("Work Location", rule.work_location),
        ("Jurisdiction", rule.jurisdiction),
        ("Rule Name", rule.name),
        ("Rule Status", rule.status),
        ("Daily Span Threshold (hrs)", rule.threshold_hours),
        ("Premium Amount", rule.premium_amount),
        ("Currency", rule.currency),
        ("Analysis Date", analysis_date),
        ("Disclaimer", rule.disclaimer or "Manually configured rule."),
        ("Total Workdays Analyzed", total_workdays),
        ("Eligible Workdays", eligible_workdays),
        (f"Total Premium Owed ({rule.currency})", total_premium),
    ]

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        startrow = TABLE_HEADER_ROW - 1
        sheet1.to_excel(writer, sheet_name="Original Timesheet", index=False)
        sheet2.to_excel(writer, sheet_name="Eligible Workdays", index=False, startrow=startrow)
        sheet3.to_excel(writer, sheet_name="All Workdays", index=False, startrow=startrow)

        wb = writer.book

        _style_table(wb["Original Timesheet"], sheet1, header_row=1, eligible_col="Eligible")

        ws2 = wb["Eligible Workdays"]
        _write_summary_block(ws2, summary)
        _style_table(ws2, sheet2, header_row=TABLE_HEADER_ROW)

        ws3 = wb["All Workdays"]
        _write_summary_block(ws3, summary)
        _style_table(ws3, sheet3, header_row=TABLE_HEADER_ROW, eligible_col="Eligible")

    return buf.getvalue()
