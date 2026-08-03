"""
utils.py
--------
Small formatting/display helpers, kept out of app.py to keep the UI file
focused on layout and out of logic.py to keep it free of presentation concerns.
"""
from __future__ import annotations

import pandas as pd

from rules import CURRENCIES, DEFAULT_CURRENCY


def format_money(value, currency: str = DEFAULT_CURRENCY) -> str:
    """Format an amount with the selected currency's symbol. Display only -
    it never changes the stored number, so eligibility and totals are
    unaffected by the currency choice."""
    if pd.isna(value):
        return "—"
    return f"{CURRENCIES.get(currency, '')}{value:,.2f}"


def format_hhmm(dt) -> str:
    """Format a datetime as 'Jul 08, 9:00 AM' for display."""
    if pd.isna(dt):
        return "—"
    return dt.strftime("%b %d, %I:%M %p").replace(" 0", " ")


def format_span(hours) -> str:
    if pd.isna(hours):
        return "—"
    h = int(hours)
    m = round((hours - h) * 60)
    if m == 60:
        h += 1
        m = 0
    return f"{h}h {m:02d}m"


def build_daily_display_table(daily: pd.DataFrame,
                              currency: str = DEFAULT_CURRENCY) -> pd.DataFrame:
    """Presentation-friendly copy of the daily analysis table, used for both
    the Eligible Days and All Workdays tabs."""
    if daily.empty:
        return daily
    out = daily.copy()
    out["First In"] = out["first_in"].apply(format_hhmm)
    out["Last Out"] = out["last_out"].apply(format_hhmm)
    out["Span"] = out["span_hours"].apply(format_span)
    out["Eligible"] = out["flagged"].map({True: "🟢 Yes", False: "—"})
    if "overnight" in out.columns:
        out["Overnight"] = out["overnight"].map({True: "🌙 Yes", False: "—"})
    else:
        out["Overnight"] = "—"
    out["Manual Review"] = out["manual_review"].map({True: "🟡 Yes", False: "—"})
    out["Premium"] = out["premium_owed"].apply(
        lambda v: format_money(v, currency) if v else "—")
    out["Worked"] = out["worked_hours"].apply(lambda v: f"{v:.2f}h" if pd.notna(v) else "—")
    out = out.rename(columns={
        "employee": "Employee",
        "workday": "Date",
        "shift_count": "Shifts",
        "span_hours": "Span (hrs)",
    })
    return out[[
        "Employee", "Date", "First In", "Last Out", "Worked",
        "Span", "Span (hrs)", "Shifts", "Overnight", "Eligible",
        "Manual Review", "Premium",
    ]]


def weekday_counts(flagged: pd.DataFrame) -> pd.DataFrame:
    """Count of flagged/eligible workdays per day of week, Mon-Sun ordered."""
    order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    if flagged.empty:
        return pd.DataFrame({"Eligible Workdays": [0] * 7}, index=order)
    wd = pd.to_datetime(flagged["workday"]).dt.strftime("%a")
    counts = wd.value_counts().reindex(order, fill_value=0)
    return pd.DataFrame({"Eligible Workdays": counts})


def top_employees_by_premium(flagged: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    if flagged.empty:
        return pd.DataFrame({"Premium": []})
    by_emp = flagged.groupby("employee")["premium_owed"].sum().sort_values(ascending=False).head(n)
    return by_emp.to_frame("Premium")
