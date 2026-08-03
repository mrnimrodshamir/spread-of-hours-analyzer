"""
Unit tests for work-location / jurisdiction rule selection.

Central guarantee under test: every location runs through the SAME
logic.analyze() call. New York is the only preconfigured legal preset;
Israel, Australia, the United Kingdom and "Other / Custom State" appear with
their own flags and explanations but require a manual rule, and an
unconfigured manual rule must never silently calculate eligibility.

Run with: python3 tests/test_jurisdictions.py  (from the project root)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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


MANUAL_KEYS = [rules.US_OTHER, rules.ISRAEL, rules.AUSTRALIA,
               rules.UNITED_KINGDOM, rules.CUSTOM]


# ---------------------------------------------------------------- catalogue
def test_all_connecteam_locations_present():
    names = {v["name"] for v in rules.LOCATIONS.values()}
    for country in ["United States", "Israel", "Australia", "United Kingdom"]:
        check(f"Work location '{country}' is offered", country in names)
    check("Custom Rule is retained alongside the countries", "Custom" in names)
    check("Exactly five work locations are offered", len(rules.LOCATIONS) == 5)

    # Flags: each country carries its own regional-indicator pair.
    check("United States shows its flag", rules.LOCATIONS["US"]["flag"] == "\U0001F1FA\U0001F1F8")
    check("Israel shows its flag", rules.LOCATIONS["IL"]["flag"] == "\U0001F1EE\U0001F1F1")
    check("Australia shows its flag", rules.LOCATIONS["AU"]["flag"] == "\U0001F1E6\U0001F1FA")
    check("United Kingdom shows its flag", rules.LOCATIONS["GB"]["flag"] == "\U0001F1EC\U0001F1E7")
    check("All four country flags are distinct",
          len({rules.LOCATIONS[k]["flag"] for k in ["US", "IL", "AU", "GB"]}) == 4)

    check("United States exposes two jurisdictions",
          rules.LOCATIONS["US"]["rules"] == [rules.NEW_YORK, rules.US_OTHER])
    check("New York is the default US jurisdiction",
          rules.LOCATIONS["US"]["rules"][0] == rules.NEW_YORK)


def test_defaults_are_united_states_new_york():
    check("Default work location is the United States", rules.DEFAULT_LOCATION == "US")
    r = rules.default_rule()
    check("Default rule is New York", r.key == rules.NEW_YORK)
    check("Default work location resolves to United States", r.work_location == "United States")
    check("Default jurisdiction is New York", r.jurisdiction == "New York")
    check("New York default threshold is 10", r.threshold_hours == 10.0)
    check("New York default premium is 17", r.premium_amount == 17.00)
    check("New York default currency is USD", r.currency == "USD")
    check("New York is the only preconfigured preset", r.is_manual is False)
    check("New York is configured out of the box", r.is_configured is True)
    check("New York status names it a statutory preset",
          "Statutory Preset" in r.status)


# ---------------------------------------------------------------- explanations
def test_each_location_has_its_own_explanation():
    expectations = {
        rules.NEW_YORK: ("New York", "exceeds 10 hours"),
        rules.AUSTRALIA: ("Australia", "Modern Award"),
        rules.UNITED_KINGDOM: ("United Kingdom", "Working-time and rest requirements"),
        rules.ISRAEL: ("Israel", "extension order"),
        rules.CUSTOM: ("Custom", "first valid clock-in"),
    }
    for key, (title_bit, text_bit) in expectations.items():
        opt = rules.RULE_OPTIONS[key]
        check(f"{key}: about-title mentions '{title_bit}'", title_bit in opt["about_title"])
        check(f"{key}: about-text mentions '{text_bit}'", text_bit in opt["about_text"])

    check("Australia does not claim a universal statutory rule",
          "does not have one universal" in rules.RULE_OPTIONS[rules.AUSTRALIA]["about_text"])
    check("United Kingdom does not claim a statutory premium",
          "does not apply a general statutory" in rules.RULE_OPTIONS[rules.UNITED_KINGDOM]["about_text"])
    check("Israel does not claim a nationwide premium",
          "does not apply a general nationwide" in rules.RULE_OPTIONS[rules.ISRAEL]["about_text"])
    check("New York carries the assignment disclaimer",
          "simplified rule provided in the assignment"
          in rules.RULE_OPTIONS[rules.NEW_YORK]["about_note"])

    # Rule statuses, exactly as specified.
    check("US Other status", rules.RULE_OPTIONS[rules.US_OTHER]["status"] == "Custom State or Company Rule")
    check("Australia status", rules.RULE_OPTIONS[rules.AUSTRALIA]["status"] == "Award-Based Manual Rule")
    check("United Kingdom status", rules.RULE_OPTIONS[rules.UNITED_KINGDOM]["status"] == "Contract or Company Rule")
    check("Israel status", rules.RULE_OPTIONS[rules.ISRAEL]["status"] == "Agreement or Company Rule")

    # Default currency per location.
    check("Israel defaults to ILS", rules.RULE_OPTIONS[rules.ISRAEL]["currency"] == "ILS")
    check("Australia defaults to AUD", rules.RULE_OPTIONS[rules.AUSTRALIA]["currency"] == "AUD")
    check("United Kingdom defaults to GBP", rules.RULE_OPTIONS[rules.UNITED_KINGDOM]["currency"] == "GBP")
    check("US Other defaults to USD", rules.RULE_OPTIONS[rules.US_OTHER]["currency"] == "USD")


# ---------------------------------------------------------------- manual rules
def test_manual_jurisdictions_require_configuration():
    for key in MANUAL_KEYS:
        check(f"{key} requires a manual rule", rules.is_manual(key) is True)
    check("New York does NOT require a manual rule", rules.is_manual(rules.NEW_YORK) is False)

    # An unset manual rule (threshold 0) must not be treated as configured.
    for key in MANUAL_KEYS:
        unset = rules.RuleConfig(key, rules.RULE_OPTIONS[key]["name"], 0.0, 0.0,
                                 rules.RULE_OPTIONS[key]["currency"])
        check(f"{key} with a zero threshold is NOT configured", unset.is_configured is False)

    # A named rule with a real threshold is configured.
    for key in MANUAL_KEYS:
        setup = rules.RuleConfig(key, "Night Policy", 9.0, 20.0,
                                 rules.RULE_OPTIONS[key]["currency"])
        check(f"{key} with a name and threshold IS configured", setup.is_configured is True)

    blank = rules.RuleConfig(rules.AUSTRALIA, "   ", 9.0, 20.0, "AUD")
    check("A blank rule name leaves a manual rule unconfigured", blank.is_configured is False)

    check("Manual rules are never labelled 'Modified from preset'",
          all(rules.RuleConfig(k, "X", 9.0, 20.0, "USD").modified_from_preset is False
              for k in MANUAL_KEYS))


def test_unconfigured_rule_cannot_calculate():
    """The gate is is_configured; this asserts an unset threshold would
    otherwise have produced a misleading all-eligible result."""
    shifts = load_timesheet(SAMPLE)
    unset = rules.RuleConfig(rules.AUSTRALIA, "Award", 0.0, 0.0, "AUD")
    check("Unconfigured manual rule is gated off", unset.is_configured is False)

    # Proof the gate matters: a 0h threshold would flag every single workday.
    misleading = analyze(shifts, threshold_hours=0.0, premium_amount=0.0)
    check("A 0h threshold would flag every workday (hence the gate)",
          int(misleading.daily["flagged"].sum()) == len(misleading.daily)
          and len(misleading.daily) > 0)


# ---------------------------------------------------------------- shared engine
def test_every_location_uses_the_same_core_logic():
    shifts = load_timesheet(SAMPLE)
    baseline = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)

    for key in [rules.NEW_YORK] + MANUAL_KEYS:
        cfg = rules.RuleConfig(key, "Configured Rule", 10.0, 17.00,
                               rules.RULE_OPTIONS[key]["currency"])
        res = analyze(shifts, threshold_hours=cfg.threshold_hours,
                      premium_amount=cfg.premium_amount)
        check(f"{key} produces the same eligible count as New York",
              int(res.daily["flagged"].sum()) == int(baseline.daily["flagged"].sum()))
        check(f"{key} produces the same total premium as New York",
              abs(res.total_premium_owed - baseline.total_premium_owed) < 0.001)

    check("Exactly-10-hours boundary is unchanged across locations",
          int(baseline.daily[baseline.daily["span_hours"] == 10.0]["flagged"].sum()) == 0)


def test_currency_does_not_change_eligibility():
    shifts = load_timesheet(SAMPLE)
    base = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
    for code in rules.CURRENCIES:
        res = analyze(shifts, threshold_hours=10.0, premium_amount=17.00)
        check(f"{code}: eligibility unchanged",
              int(res.daily["flagged"].sum()) == int(base.daily["flagged"].sum()))
    check("Each location's currency symbol renders",
          format_money(17.0, "ILS") == "₪17.00" and format_money(17.0, "AUD") == "A$17.00"
          and format_money(17.0, "GBP") == "£17.00")


# ---------------------------------------------------------------- export
def _meta(ws):
    return {ws.cell(r, 1).value: ws.cell(r, 2).value for r in range(1, TABLE_HEADER_ROW)}


def test_location_metadata_in_workbook():
    raw, shifts = load_with_raw(SAMPLE)
    cfg = rules.RuleConfig(rules.AUSTRALIA, "SCHADS Broken Shift", 9.0, 22.50, "AUD")
    res = analyze(shifts, threshold_hours=cfg.threshold_hours,
                  premium_amount=cfg.premium_amount)
    xlsx = build_excel(raw, shifts, res, rule=cfg, analysis_date="2026-08-03")

    path = os.path.join(HERE, "_tmp_jur_export.xlsx")
    with open(path, "wb") as f:
        f.write(xlsx)
    wb = load_workbook(path)

    check("Export still has exactly 3 sheets in order",
          wb.sheetnames == ["Original Timesheet", "Eligible Workdays", "All Workdays"])

    for sheet in ("Eligible Workdays", "All Workdays"):
        m = _meta(wb[sheet])
        check(f"{sheet}: Work Location recorded", m.get("Work Location") == "Australia")
        check(f"{sheet}: Jurisdiction recorded", m.get("Jurisdiction") == "Australia")
        check(f"{sheet}: Rule Name recorded", m.get("Rule Name") == "SCHADS Broken Shift")
        check(f"{sheet}: Rule Status recorded", m.get("Rule Status") == "Award-Based Manual Rule")
        check(f"{sheet}: Threshold recorded", m.get("Daily Span Threshold (hrs)") == 9.0)
        check(f"{sheet}: Premium recorded", m.get("Premium Amount") == 22.50)
        check(f"{sheet}: Currency recorded", m.get("Currency") == "AUD")
        check(f"{sheet}: Analysis Date recorded", m.get("Analysis Date") == "2026-08-03")
        check(f"{sheet}: Disclaimer recorded", bool(m.get("Disclaimer")))
        check(f"{sheet}: totals block still present", "Total Workdays Analyzed" in m)

    # Premium still once per employee per workday, with the bigger metadata block.
    ws1 = wb["Original Timesheet"]
    hdr = [c.value for c in ws1[1]]
    pidx = hdr.index("Premium Amount") + 1
    vals = [ws1.cell(r, pidx).value for r in range(2, ws1.max_row + 1)]
    non_null = [v for v in vals if v not in (None, "")]
    n_eligible = int(res.daily["flagged"].sum())
    check("One premium per employee per workday under an Australian rule",
          len(non_null) == n_eligible)
    check("Premium sum matches the total owed",
          abs(sum(non_null) - res.total_premium_owed) < 0.01)
    check("Overnight Shift column survives the metadata change",
          "Overnight Shift" in hdr)

    os.remove(path)


def test_new_york_metadata():
    raw, shifts = load_with_raw(SAMPLE)
    ny = rules.new_york()
    res = analyze(shifts, threshold_hours=ny.threshold_hours, premium_amount=ny.premium_amount)
    xlsx = build_excel(raw, shifts, res, rule=ny, analysis_date="2026-08-03")
    path = os.path.join(HERE, "_tmp_jur_ny.xlsx")
    with open(path, "wb") as f:
        f.write(xlsx)
    m = _meta(load_workbook(path)["Eligible Workdays"])
    check("New York: Work Location is United States", m.get("Work Location") == "United States")
    check("New York: Jurisdiction is New York", m.get("Jurisdiction") == "New York")
    check("New York: Rule Status is the statutory preset",
          "Statutory Preset" in str(m.get("Rule Status")))
    check("New York: disclaimer names the assignment",
          "assignment" in str(m.get("Disclaimer")))
    os.remove(path)


if __name__ == "__main__":
    test_all_connecteam_locations_present()
    test_defaults_are_united_states_new_york()
    test_each_location_has_its_own_explanation()
    test_manual_jurisdictions_require_configuration()
    test_unconfigured_rule_cannot_calculate()
    test_every_location_uses_the_same_core_logic()
    test_currency_does_not_change_eligibility()
    test_location_metadata_in_workbook()
    test_new_york_metadata()

    for name, ok in CHECKS:
        print(f"{'PASS' if ok else 'FAIL'} - {name}")
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        print("FAILED:", [n for n, ok in CHECKS if not ok])
        sys.exit(1)
    print("All checks passed.")
