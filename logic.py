"""
logic.py
--------
Pure spread-of-hours calculation logic. No file I/O, no Streamlit - this
module takes a normalized shift DataFrame (see parser.load_timesheet) and
returns a day-level analysis, row-level data-issue classification, and
duplicate-employee-name manual-review flags. Kept separate from I/O and UI
so it can be unit tested and reasoned about independently.

Business rule (NY Spread of Hours):
    If the total span of a workday - from the start of the first shift to
    the end of the last shift - exceeds a threshold (default 10 hours),
    the employer owes a flat premium (default $17.00) for that day.

Key design decisions:
- A "workday" is grouped by (employee, Start Date) using only rows that
  have valid clock-in/clock-out timestamps.
- Eligibility is based on Daily Span ONLY, never on Worked Hours. Worked
  Hours (the sum of actually-clocked shift durations) is informational -
  it explains *why* a span is large (e.g. a long unpaid gap between split
  shifts vs. one continuous long shift) but never itself decides eligibility.
- Employees are identified by full name ("First Last") because the real
  Connecteam export has no employee ID column. Per spec, this grouping is
  NOT changed - Job code is not used as an identifier. Instead, a
  `manual_review` flag is raised on any workday whose shifts, under the
  SAME name, physically OVERLAP in time. One real person cannot work two
  overlapping shifts, so an overlap is either a data error or - most
  plausibly - two different employees who happen to share a full name.
  This is a hard logical signal, not a soft heuristic like "a long gap
  between shifts": a long gap (e.g. an early shift, then an overnight
  shift starting late the same day) is completely normal for one real
  person and must NOT be flagged, which is exactly why overlap - not gap
  size - is the detection signal used here.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

DEFAULT_THRESHOLD_HOURS = 10.0
DEFAULT_PREMIUM_AMOUNT = 17.00


@dataclass(frozen=True)
class SpreadOfHoursResult:
    daily: pd.DataFrame          # one row per (employee, workday); includes
                                  # manual_review / manual_review_reason
    incomplete: pd.DataFrame     # rows excluded for missing clock times
    issues: pd.DataFrame         # row-level data issues (missing/invalid data)
    threshold_hours: float
    premium_amount: float

    @property
    def flagged(self) -> pd.DataFrame:
        return self.daily[self.daily["flagged"]].copy()

    @property
    def manual_review(self) -> pd.DataFrame:
        return self.daily[self.daily["manual_review"]].copy()

    @property
    def total_premium_owed(self) -> float:
        return round(self.flagged["premium_owed"].sum(), 2)


def _empty_daily() -> pd.DataFrame:
    df = pd.DataFrame(columns=[
        "employee", "workday", "first_in", "last_out", "worked_hours",
        "span_hours", "shift_count", "overnight", "flagged", "premium_owed", "reason",
        "manual_review", "manual_review_reason",
    ])
    # Explicit dtypes matter here: filtering an empty DataFrame with an
    # empty *object*-dtype boolean column (the pandas default for a column
    # created with no data) silently drops ALL columns from the result,
    # not just rows. That broke `.flagged`, `.manual_review`, and every
    # export function whenever a file had zero data rows - a real bug
    # caught while testing the original header-only Connecteam export.
    df["flagged"] = df["flagged"].astype(bool)
    df["manual_review"] = df["manual_review"].astype(bool)
    df["overnight"] = df["overnight"].astype(bool)
    return df


def _reason(span_hours: float, threshold_hours: float, flagged: bool) -> str:
    if flagged:
        return f"{span_hours:g}h span > {threshold_hours:g}h threshold"
    return f"{span_hours:g}h span \u2264 {threshold_hours:g}h threshold"


def analyze(
    shifts: pd.DataFrame,
    threshold_hours: float = DEFAULT_THRESHOLD_HOURS,
    premium_amount: float = DEFAULT_PREMIUM_AMOUNT,
) -> SpreadOfHoursResult:
    """
    Group shifts into workdays per employee and flag days whose span exceeds
    threshold_hours. Also classifies row-level data issues and flags workdays
    for manual review when shifts under the same name physically overlap.
    """
    issues = classify_issues(shifts)

    if shifts.empty:
        return SpreadOfHoursResult(_empty_daily(), shifts.copy(), issues, threshold_hours, premium_amount)

    incomplete = shifts[~shifts["has_clock_times"]].copy()

    # A row can have BOTH timestamps present yet still be invalid data (Out
    # at or before In - a genuine data error since overnight shifts are
    # already handled correctly via a separate End Date, not via this
    # ordering). Such rows must never enter the span/worked-hours grouping -
    # they were slipping through here and producing nonsensical negative
    # spans until this check was added (caught during verification against
    # the "Sofia Martinez, Out before In" synthetic test case).
    has_valid_order = shifts["has_clock_times"] & (shifts["out_dt"] > shifts["in_dt"])
    complete = shifts[has_valid_order].copy()

    if complete.empty:
        return SpreadOfHoursResult(_empty_daily(), incomplete, issues, threshold_hours, premium_amount)

    complete["shift_hours"] = (
        (complete["out_dt"] - complete["in_dt"]).dt.total_seconds() / 3600.0
    )

    grouped = (
        complete.groupby(["employee", "start_date"])
        .agg(
            first_in=("in_dt", "min"),
            last_out=("out_dt", "max"),
            shift_count=("in_dt", "count"),
            worked_hours=("shift_hours", "sum"),
            overnight=("overnight", "any"),
        )
        .reset_index()
        .rename(columns={"start_date": "workday"})
    )

    grouped["span_hours"] = (
        (grouped["last_out"] - grouped["first_in"]).dt.total_seconds() / 3600.0
    ).round(2)
    grouped["worked_hours"] = grouped["worked_hours"].round(2)

    # Eligibility uses span_hours ONLY - never worked_hours.
    grouped["flagged"] = grouped["span_hours"] > threshold_hours
    grouped["premium_owed"] = grouped["flagged"].map({True: premium_amount, False: 0.0})
    grouped["reason"] = [
        _reason(s, threshold_hours, f) for s, f in zip(grouped["span_hours"], grouped["flagged"])
    ]

    review_flags = _detect_overlaps(complete)
    grouped = grouped.merge(review_flags, on=["employee", "workday"], how="left")
    grouped["manual_review"] = grouped["manual_review"].fillna(False)
    grouped["manual_review_reason"] = grouped["manual_review_reason"].fillna("")

    grouped = grouped.sort_values(["workday", "employee"]).reset_index(drop=True)

    return SpreadOfHoursResult(grouped, incomplete, issues, threshold_hours, premium_amount)


def _detect_overlaps(complete_shifts: pd.DataFrame) -> pd.DataFrame:
    """
    For each (employee, workday) group with 2+ shifts, check whether any two
    shifts' [in_dt, out_dt) intervals overlap. An overlap is physically
    impossible for a single real person, so it's flagged for manual review -
    most plausibly two different people sharing a full name.

    Non-overlapping shifts, however far apart, are NOT flagged here, even
    with a very large gap - a long gap alone (e.g. an early morning shift
    plus a late-night shift the same Start Date) is normal single-person
    behavior and must not trigger a false "possible duplicate" warning.
    """
    reasons: dict[tuple, str] = {}

    def _note(employee, workday, text):
        if (employee, workday) not in reasons:
            reasons[(employee, workday)] = text

    # Compare every pair of a person's shifts by their REAL intervals, across
    # all attributed workdays. An overnight shift attributed to Monday can
    # overlap a shift attributed to Tuesday; grouping per-workday alone could
    # never see that. Workdays are NOT merged - only the review flag is shared.
    for employee, grp in complete_shifts.groupby("employee"):
        grp = grp.sort_values("in_dt")
        recs = list(zip(grp["in_dt"], grp["out_dt"], grp["start_date"]))
        for i in range(1, len(recs)):
            prev_in, prev_out, prev_day = recs[i - 1]
            cur_in, cur_out, cur_day = recs[i]
            if cur_in >= prev_out:            # no overlap
                continue
            if prev_day == cur_day:
                text = (
                    "Overlapping shifts under the same name on the same day - "
                    "physically impossible for one person. Likely two different "
                    "employees sharing a name."
                )
                _note(employee, cur_day, text)
            else:
                text = (
                    f"Shift assigned to {prev_day} overlaps a shift assigned to "
                    f"{cur_day} from {cur_in:%H:%M} to {min(prev_out, cur_out):%H:%M}. "
                    "One person cannot work two shifts at once - check the source "
                    "dates or whether two employees share this name."
                )
                # Flag BOTH workdays: each is individually suspect.
                _note(employee, prev_day, text)
                _note(employee, cur_day, text)

    if not reasons:
        return pd.DataFrame(columns=["employee", "workday", "manual_review", "manual_review_reason"])
    return pd.DataFrame([
        {"employee": e, "workday": d, "manual_review": True, "manual_review_reason": t}
        for (e, d), t in reasons.items()
    ])


def classify_issues(shifts: pd.DataFrame) -> pd.DataFrame:
    """
    Row-level data-quality issues, so bad data is always visible and never
    silently dropped from the analysis without explanation.

    Detected issue types:
      - "Missing Clock In"   : Out present, In missing
      - "Missing Clock Out"  : In present, Out missing
      - "Invalid Date"       : Start Date or End Date failed to parse
      - "Invalid Time"       : both timestamps present but Out <= In
                                (a genuine data error - overnight shifts are
                                already handled correctly via End Date, so a
                                same-or-earlier Out here means bad source data)

    Rows with both timestamps missing and a non-blank Type (e.g. a PTO entry
    with no clock times) are NOT flagged as issues - that's expected, not an
    error - they're simply excluded from span calculations (see `analyze`).
    """
    if shifts.empty:
        return pd.DataFrame(columns=["employee", "type", "start_date", "in_dt", "end_date", "out_dt", "issue", "details"])

    rows = []
    for _, r in shifts.iterrows():
        date_invalid = pd.isna(r["start_date"]) or pd.isna(r["end_date"])
        in_present = pd.notna(r["in_dt"])
        out_present = pd.notna(r["out_dt"])

        issue = None
        details = ""
        if r.get("invalid_date_range", False):
            # Checked before the generic date check: both dates parsed fine,
            # they simply contradict each other.
            issue = "Invalid Date Range"
            details = (f"End Date {r['end_date']} precedes Start Date {r['start_date']}")
        elif r.get("ambiguous_overnight", False):
            # Looks overnight but the source never said so - never rolled forward.
            issue = "Ambiguous Overnight Shift"
            details = ("End Date is missing and Out is earlier than In. The shift "
                       "may cross midnight, but the export does not confirm it.")
        elif date_invalid:
            issue = "Invalid Date"
            details = "Start Date or End Date could not be parsed"
        elif in_present and not out_present:
            issue = "Missing Clock Out"
            details = f"In: {r['in_dt']}"
        elif out_present and not in_present:
            issue = "Missing Clock In"
            details = f"Out: {r['out_dt']}"
        elif in_present and out_present and r["out_dt"] <= r["in_dt"]:
            issue = "Invalid Time"
            details = "Out before or equal to In"

        if issue:
            rows.append({
                "employee": r["employee"], "type": r["type"],
                "start_date": r["start_date"], "in_dt": r["in_dt"],
                "end_date": r["end_date"], "out_dt": r["out_dt"],
                "issue": issue, "details": details,
            })

    return pd.DataFrame(rows, columns=["employee", "type", "start_date", "in_dt", "end_date", "out_dt", "issue", "details"])
