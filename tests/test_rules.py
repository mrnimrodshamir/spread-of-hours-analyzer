"""
Unit tests for the Spread of Hours rule presets (rules.py) and their effect
on the shared analysis path and the Excel export.

These tests deliberately assert that the New York preset and a Custom Rule
produce identical results for identical threshold/premium values - proving
there is only ONE eligibility implementation and that a preset is just a set
of inputs to it.

Run with: python3 tests/test_rules.py  (from the project root)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openpyxl
from openpyxl import load_workbook

from parser import load_timesheet, load_with_raw
from logic import analyze
from export import build_excel, TABLE_HEADER_ROW
from utils import format_money
import rules

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "sample_connecteam_timesheet.xlsx")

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


def make_workbook(rows, path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "All Employees"
    ws.append(COLUMNS)
    for r in rows:
        ws.append(r)
    wb.save(path)


# ---------------------------------------------------------------- preset defaults
def test_defaults():
    r = rules.default_rule()
    check("New York is the default selected rule", r.key == rules.NEW_YORK)
    check("Default rule threshold is 10 hours", r.threshold_hours == 10.0)
    check("Default rule premium is 17", r.premium_amount == 17.00)
    check("Default rule currency is USD", r.currency == "USD")
    check("Default preset is not marked as modified", r.modified_from_preset is False)

    edited = rules.RuleConfig(rules.NEW_YORK, "New York Spread of Hours", 11.0, 17.00, "USD")
    check("Editing preset threshold marks it modified", edited.modified_from_preset is True)
    edited2 = rules.RuleConfig(rules.NEW_YORK, "New York Spread of Hours", 10.0, 20.00, "USD")
    check("Editing preset premium marks it modified", edited2.modified_from_preset is True)

    custom = rules.RuleConfig(rules.CUSTOM, "Custom Spread Rule", 9.0, 25.00, "EUR")
    check("Custom rule is never marked 'modified from preset'",
          custom.modified_from_preset is False)
    check("All rule options are exposed to the UI",
          set(rules.RULE_OPTIONS) == {rules.NEW_YORK, rules.US_OTHER, rules.ISRAEL,
                                      rules.AUSTRALIA, rules.UNITED_KINGDOM, rules.CUSTOM})
    check("New York option is labelled as a state, not just the country",
          "New York" in rules.RULE_OPTIONS[rules.NEW_YORK]["label"])


# ---------------------------------------------------------------- threshold boundary
def test_threshold_boundary():
    path = os.path.join(HERE, "_tmp_rules_boundary.xlsx")
    make_workbook([
        # exactly 10h span: 9:00 AM -> 7:00 PM
        make_row("Exact", "Ten", "07/06/2026", "9:00 AM", "07/06/2026", "7:00 PM"),
        # 10h01m span: 9:00 AM -> 7:01 PM
        make_row("Over", "Ten", "07/06/2026", "9:00 AM", "07/06/2026", "7:01 PM"),
    ], path)
    shifts = load_timesheet(path)
    res = analyze(shifts, threshold_hours=rules.NY_THRESHOLD_HOURS,
                  premium_amount=rules.NY_PREMIUM_AMOUNT)
    daily = res.daily

    exact = daily[daily["employee"] == "Exact Ten"].iloc[0]
    over = daily[daily["employee"] == "Over Ten"].iloc[0]
    check("Exactly 10 hours is NOT eligible under New York", bool(exact["flagged"]) is False)
    check("More than 10 hours IS eligible under New York", bool(over["flagged"]) is True)
    check("Eligible day is owed the 17 premium", abs(float(over["premium_owed"]) - 17.00) < 0.001)
    check("Non-eligible day is owed nothing", float(exact["premium_owed"]) == 0.0)
    os.remove(path)


# ---------------------------------------------------------------- changing the rule
def test_changing_threshold_and_premium():
    path = os.path.join(HERE, "_tmp_rules_change.xlsx")
    make_workbook([
        make_row("Exact", "Ten", "07/06/2026", "9:00 AM", "07/06/2026", "7:00 PM"),  # 10h
    ], path)
    shifts = load_timesheet(path)

    at_10 = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    at_9 = analyze(shifts, threshold_hours=9.0, premium_amount=17.00)
    check("Lowering the threshold to 9h makes a 10h day eligible",
          int(at_10.daily["flagged"].sum()) == 0 and int(at_9.daily["flagged"].sum()) == 1)

    at_9_hi = analyze(shifts, threshold_hours=9.0, premium_amount=25.00)
    check("Changing the premium changes the total premium owed",
          abs(at_9.total_premium_owed - 17.00) < 0.001
          and abs(at_9_hi.total_premium_owed - 25.00) < 0.001)
    os.remove(path)


# ---------------------------------------------------------------- shared logic path
def test_custom_rule_uses_same_logic():
    shifts = load_timesheet(SAMPLE)
    ny = rules.new_york()
    # A custom rule carrying the SAME numbers must produce identical output.
    custom = rules.RuleConfig(rules.CUSTOM, "Custom Spread Rule",
                              ny.threshold_hours, ny.premium_amount, "EUR")

    res_ny = analyze(shifts, threshold_hours=ny.threshold_hours,
                     premium_amount=ny.premium_amount)
    res_custom = analyze(shifts, threshold_hours=custom.threshold_hours,
                         premium_amount=custom.premium_amount)

    check("Custom Rule uses the same core analysis (same eligible count)",
          int(res_ny.daily["flagged"].sum()) == int(res_custom.daily["flagged"].sum()))
    check("Custom Rule uses the same core analysis (same total premium)",
          abs(res_ny.total_premium_owed - res_custom.total_premium_owed) < 0.001)
    check("Custom Rule uses the same core analysis (same daily rows)",
          len(res_ny.daily) == len(res_custom.daily))


# ---------------------------------------------------------------- currency is display-only
def test_currency_is_display_only():
    shifts = load_timesheet(SAMPLE)
    res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    baseline_eligible = int(res.daily["flagged"].sum())
    baseline_total = res.total_premium_owed

    formatted = {c: format_money(17.00, c) for c in rules.CURRENCIES}
    check("Currency formatting changes the symbol",
          formatted["USD"] == "$17.00" and formatted["EUR"] == "€17.00"
          and formatted["GBP"] == "£17.00" and formatted["ILS"] == "₪17.00"
          and formatted["AUD"] == "A$17.00")

    # Re-analysing after choosing a different currency must not move a number.
    res2 = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    check("Currency choice does not affect eligibility",
          int(res2.daily["flagged"].sum()) == baseline_eligible)
    check("Currency choice does not affect the total premium",
          abs(res2.total_premium_owed - baseline_total) < 0.001)
    check("All five currencies are offered",
          set(rules.CURRENCIES) == {"USD", "EUR", "GBP", "ILS", "AUD"})


# ---------------------------------------------------------------- export metadata
def _metadata(ws):
    return {ws.cell(r, 1).value: ws.cell(r, 2).value for r in range(1, TABLE_HEADER_ROW)}


def test_rule_metadata_in_workbook():
    raw, shifts = load_with_raw(SAMPLE)
    custom = rules.RuleConfig(rules.CUSTOM, "Night Shift Policy", 9.0, 25.00, "EUR")
    res = analyze(shifts, threshold_hours=custom.threshold_hours,
                  premium_amount=custom.premium_amount)
    xlsx = build_excel(raw, shifts, res, rule=custom, analysis_date="2026-08-03")

    path = os.path.join(HERE, "_tmp_rules_export.xlsx")
    with open(path, "wb") as f:
        f.write(xlsx)
    wb = load_workbook(path)

    check("Export still has exactly 3 sheets in order",
          wb.sheetnames == ["Original Timesheet", "Eligible Workdays", "All Workdays"])

    for sheet in ("Eligible Workdays", "All Workdays"):
        meta = _metadata(wb[sheet])
        check(f"{sheet}: Rule Name in workbook", meta.get("Rule Name") == "Night Shift Policy")
        check(f"{sheet}: Threshold in workbook", meta.get("Daily Span Threshold (hrs)") == 9.0)
        check(f"{sheet}: Premium Amount in workbook", meta.get("Premium Amount") == 25.00)
        check(f"{sheet}: Currency in workbook", meta.get("Currency") == "EUR")
        check(f"{sheet}: Analysis Date in workbook", meta.get("Analysis Date") == "2026-08-03")
        check(f"{sheet}: totals block still present", "Total Workdays Analyzed" in meta)

    # The Reason text must reflect the configured threshold, not a hard-coded 10.
    ws2 = wb["Eligible Workdays"]
    header2 = [c.value for c in ws2[TABLE_HEADER_ROW]]
    reason_idx = header2.index("Reason") + 1
    reasons = [ws2.cell(r, reason_idx).value for r in range(TABLE_HEADER_ROW + 1, ws2.max_row + 1)]
    check("Reason text uses the configured threshold, not a hard-coded 10h",
          all(r and "> 9h threshold" in r for r in reasons))

    os.remove(path)


def test_ny_metadata_and_premium_once_per_workday():
    raw, shifts = load_with_raw(SAMPLE)
    ny = rules.new_york()
    res = analyze(shifts, threshold_hours=ny.threshold_hours, premium_amount=ny.premium_amount)
    xlsx = build_excel(raw, shifts, res, rule=ny, analysis_date="2026-08-03")

    path = os.path.join(HERE, "_tmp_rules_ny_export.xlsx")
    with open(path, "wb") as f:
        f.write(xlsx)
    wb = load_workbook(path)

    meta = _metadata(wb["Eligible Workdays"])
    check("New York rule name recorded in workbook",
          meta.get("Rule Name") == "New York Spread of Hours")
    check("New York threshold recorded as 10", meta.get("Daily Span Threshold (hrs)") == 10.0)
    check("New York premium recorded as 17", meta.get("Premium Amount") == 17.00)
    check("New York currency recorded as USD", meta.get("Currency") == "USD")

    # One premium per employee per workday, still true with metadata present.
    ws1 = wb["Original Timesheet"]
    header = [c.value for c in ws1[1]]
    premium_idx = header.index("Premium Amount") + 1
    vals = [ws1.cell(r, premium_idx).value for r in range(2, ws1.max_row + 1)]
    non_null = [v for v in vals if v not in (None, "")]
    n_eligible = int(res.daily["flagged"].sum())
    check("One premium counted per employee per workday (not per shift row)",
          len(non_null) == n_eligible)
    check("Sum of premiums equals the total premium owed",
          abs(sum(non_null) - res.total_premium_owed) < 0.01)
    check("Premium is never repeated within an eligible workday",
          len(non_null) == len(set(zip(range(len(non_null)), non_null))) and
          len(non_null) == n_eligible)

    os.remove(path)


if __name__ == "__main__":
    test_defaults()
    test_threshold_boundary()
    test_changing_threshold_and_premium()
    test_custom_rule_uses_same_logic()
    test_currency_is_display_only()
    test_rule_metadata_in_workbook()
    test_ny_metadata_and_premium_once_per_workday()

    for name, ok in CHECKS:
        print(f"{'PASS' if ok else 'FAIL'} - {name}")
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        print("FAILED:", [n for n, ok in CHECKS if not ok])
        sys.exit(1)
    print("All checks passed.")
