"""
insights.py
-----------
Generates the short bullet-point summary shown in the dashboard's "Insights"
panel. These are deterministic, computed directly from the analysis result -
NOT an LLM call. Kept as plain string templates over already-computed
numbers so they're fast, reproducible, and don't need any API key or network
access.
"""
from __future__ import annotations

import pandas as pd

from logic import SpreadOfHoursResult


def generate_insights(result: SpreadOfHoursResult) -> list[str]:
    daily = result.daily
    insights: list[str] = []

    if daily.empty:
        return ["No workdays were found to analyze in this file."]

    flagged = result.flagged
    flagged_count = len(flagged)

    if flagged_count == 0:
        insights.append("No workdays exceeded the Spread of Hours threshold.")
    else:
        insights.append(
            f"{flagged_count} workday{'s' if flagged_count != 1 else ''} "
            f"require{'s' if flagged_count == 1 else ''} a Spread of Hours premium."
        )
        insights.append(f"Estimated payroll impact: ${result.total_premium_owed:,.2f}")

        by_employee = (
            flagged.groupby("employee")["premium_owed"].sum().sort_values(ascending=False)
        )
        total = by_employee.sum()
        if total > 0 and len(by_employee) >= 1:
            top_n = min(2, len(by_employee))
            top_share = by_employee.head(top_n).sum() / total * 100
            insights.append(
                f"{top_n} employee{'s' if top_n != 1 else ''} account for "
                f"{top_share:.0f}% of all premiums."
            )

    incomplete_count = len(result.incomplete)
    if incomplete_count > 0:
        insights.append(
            f"{incomplete_count} record{'s' if incomplete_count != 1 else ''} "
            f"require manual review due to missing clock-in/clock-out times."
        )

    review_count = int(daily["manual_review"].sum()) if "manual_review" in daily.columns else 0
    if review_count > 0:
        insights.append(
            f"{review_count} workday{'s' if review_count != 1 else ''} flagged for manual "
            f"review - overlapping shifts under the same name suggest two different "
            f"employees may share that name."
        )

    if not daily.empty and "worked_hours" in daily.columns:
        gap = (daily["span_hours"] - daily["worked_hours"]).max()
        if pd.notna(gap) and gap > 0:
            insights.append(
                f"The largest gap between worked hours and daily span was {gap:.1f} hours "
                f"(e.g. a long unpaid break between split shifts)."
            )

    return insights
