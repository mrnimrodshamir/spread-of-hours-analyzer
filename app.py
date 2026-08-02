"""
app.py
------
Streamlit dashboard for the "Payroll Audit - Spread of Hours Analyzer"
(a demo built for the Connecteam Technical Product & Integration Specialist
home assignment - NOT an official Connecteam product; see the sidebar and
README for that disclosure).

Upload a Connecteam Timesheet Overview export (.xlsx or .csv), review
flagged workdays across a KPI dashboard, drill into individual days, review
data quality issues, and export a fully-annotated 3-sheet Payroll Report.

All business logic lives in logic.py, export formatting in export.py,
insight text in insights.py, and display formatting in utils.py. This file
is layout and interaction only.
"""
from __future__ import annotations

import time

import pandas as pd
import streamlit as st

from export import build_excel
from insights import generate_insights
from logic import analyze, DEFAULT_PREMIUM_AMOUNT, DEFAULT_THRESHOLD_HOURS
from parser import TimesheetFormatError, load_with_raw
from utils import build_daily_display_table, format_hhmm, format_span, top_employees_by_premium, weekday_counts

st.set_page_config(page_title="Payroll Audit - Spread of Hours Analyzer", page_icon="🕐", layout="wide")

st.markdown("""
<style>
div[data-testid="stMetric"] {
    background: #F7F9FC;
    border: 1px solid #E3E8F0;
    border-radius: 10px;
    padding: 14px 16px 10px 16px;
}
div[data-testid="stMetricValue"] { color: #1F4E78; }
</style>
""", unsafe_allow_html=True)

# ============================================================ Branding header
header_l, header_r = st.columns([0.08, 0.92])
with header_l:
    st.markdown(
        "<div style='background:#1F4E78;border-radius:12px;width:56px;height:56px;"
        "display:flex;align-items:center;justify-content:center;font-size:28px;'>🕐</div>",
        unsafe_allow_html=True,
    )
with header_r:
    st.markdown(
        "<div style='line-height:1.15'><span style='font-size:26px;font-weight:700;color:#1F2937;'>"
        "Payroll Audit</span><br><span style='font-size:15px;color:#6B7280;'>Spread of Hours Analyzer</span></div>",
        unsafe_allow_html=True,
    )
st.caption(
    "⚡ **Built for Connecteam Home Assignment** — a demo tool created for the Technical Product "
    "& Integration Specialist assignment. This is **not** an official Connecteam product and does "
    "not use Connecteam's logo or branding."
)
st.markdown(
    "Upload a Connecteam Timesheet export to identify workdays eligible for **Spread of Hours** premium."
)

with st.sidebar:
    st.header("Settings")
    threshold_hours = st.number_input(
        "Spread of Hours threshold (hrs)",
        min_value=0.0, max_value=24.0, value=DEFAULT_THRESHOLD_HOURS, step=0.5,
        help="A workday is flagged when its span strictly exceeds this value. "
             "NY State's Spread of Hours rule uses 10 hours.",
    )
    premium_amount = st.number_input(
        "Premium per flagged day ($)",
        min_value=0.0, value=DEFAULT_PREMIUM_AMOUNT, step=0.50, format="%.2f",
        help="Flat premium owed for each day whose span exceeds the threshold.",
    )
    st.divider()
    st.markdown(
        "**How eligibility is determined**\n\n"
        "Eligibility is based on *Daily Span* only (first clock-in to last "
        "clock-out), never on Worked Hours. A split shift with a long gap "
        "can be eligible even with few worked hours; conversely, a long "
        "single shift's worked hours equal its span."
    )
    st.divider()
    st.markdown(
        "**⚠️ Employee identity limitation**\n\n"
        "This export has no unique employee ID — only First/Last name. "
        "Employees are grouped by full name. A **production** implementation "
        "should group by the Connecteam **User ID** (or another immutable ID) "
        "exposed by the API instead of a name parsed from an export."
    )
    st.divider()
    st.caption("🔒 Uploaded data is processed locally within this app session and is not stored or sent anywhere else.")

# ============================================================ Upload / landing
uploaded = st.file_uploader(
    "Upload Timesheet", type=["xlsx", "csv"],
    help="Supported formats: .xlsx and .csv Connecteam Timesheet Overview exports.",
)

if uploaded is None:
    st.info(
        "⬆️ Upload a **.xlsx** or **.csv** file to get started, or try the fictional sample file in "
        "`tests/sample_connecteam_timesheet.xlsx` (all names in that file are made up for this demo)."
    )
    st.stop()

# ============================================================ Processing sequence
progress_box = st.status("Processing timesheet…", expanded=True)
steps = [
    "Validating file structure",
    "Reading shift records",
    "Calculating workday spans",
    "Identifying eligible workdays",
    "Preparing payroll report",
]
try:
    for step in steps:
        progress_box.write(f"• {step}")
        time.sleep(0.12)  # brief, so it reads as real progress without an artificial delay
    raw, shifts = load_with_raw(uploaded)
except TimesheetFormatError as e:
    progress_box.update(label="File could not be processed", state="error")
    st.error(str(e))
    st.stop()
except Exception as e:
    progress_box.update(label="File could not be processed", state="error")
    st.error(f"Couldn't read this file: {e}")
    st.stop()

if shifts.empty:
    progress_box.update(label="No data found", state="error")
    st.warning("This file has no employee rows to analyze.")
    st.stop()

progress_box.update(label="✅ Analysis complete", state="complete", expanded=False)

result = analyze(shifts, threshold_hours=threshold_hours, premium_amount=premium_amount)
daily = result.daily

if result.manual_review.shape[0] > 0:
    n = result.manual_review.shape[0]
    st.warning(
        f"⚠️ **{n} workday{'s' if n != 1 else ''} flagged for manual review** — "
        f"overlapping shifts were found under the same employee name, which is "
        f"physically impossible for one person. This likely means two different "
        f"employees share a name. See the **Data Issues** tab for details, and "
        f"see the sidebar note on using a stable employee ID in production."
    )

# ============================================================ KPI cards
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Employees Analyzed", shifts["employee"].nunique())
k2.metric("Workdays Analyzed", len(daily))
k3.metric("Eligible Workdays", int(daily["flagged"].sum()) if not daily.empty else 0)
k4.metric("Total Premium", f"${result.total_premium_owed:,.2f}")
k5.metric("Rows Requiring Manual Review", int(result.manual_review.shape[0]))

st.divider()

tab_overview, tab_eligible, tab_all, tab_issues, tab_export = st.tabs(
    ["📊 Overview", "🟢 Eligible Workdays", "📋 All Workdays", "⚠️ Data Issues", "⬇️ Export"]
)

# ============================================================ Overview tab
with tab_overview:
    col_chart1, col_chart2, col_insights = st.columns([1, 1, 1])
    with col_chart1:
        st.subheader("Eligible Workdays by Day of Week")
        st.bar_chart(weekday_counts(result.flagged))
    with col_chart2:
        st.subheader("Top Employees by Premium")
        top = top_employees_by_premium(result.flagged)
        if top.empty:
            st.caption("No eligible workdays yet.")
        else:
            st.bar_chart(top)
    with col_insights:
        st.subheader("💡 Payroll Insights")
        st.caption("Deterministic summary computed directly from this file — not an AI/LLM call.")
        for line in generate_insights(result):
            st.markdown(f"- {line}")

# ============================================================ Eligible Workdays tab
with tab_eligible:
    st.subheader("Eligible Workdays")
    flagged = result.flagged

    if flagged.empty:
        st.success("No days exceed the Spread of Hours threshold.")
    else:
        fc1, fc2, fc3 = st.columns([2, 1, 1])
        with fc1:
            search = st.text_input("Search employee", key="eligible_search", placeholder="Type a name…")
        with fc2:
            emp_options = ["All Employees"] + sorted(flagged["employee"].unique().tolist())
            emp_filter = st.selectbox("Employee", emp_options, key="eligible_emp_filter")
        with fc3:
            date_options = ["All Dates"] + sorted(flagged["workday"].astype(str).unique().tolist())
            date_filter = st.selectbox("Date", date_options, key="eligible_date_filter")

        view = flagged.copy()
        if search:
            view = view[view["employee"].str.contains(search, case=False, na=False)]
        if emp_filter != "All Employees":
            view = view[view["employee"] == emp_filter]
        if date_filter != "All Dates":
            view = view[view["workday"].astype(str) == date_filter]

        display = build_daily_display_table(view).reset_index(drop=True)
        event = st.dataframe(
            display, use_container_width=True, hide_index=True,
            on_select="rerun", selection_mode="single-row", key="eligible_table",
        )

        selected_rows = event.selection.rows if event and event.selection else []
        if selected_rows:
            sel = view.reset_index(drop=True).iloc[selected_rows[0]]
            with st.container(border=True):
                st.markdown(f"### {sel['employee']} • {sel['workday']}")
                d1, d2, d3, d4, d5 = st.columns(5)
                d1.metric("First In", format_hhmm(sel["first_in"]))
                d2.metric("Last Out", format_hhmm(sel["last_out"]))
                d3.metric("Worked Hours", f"{sel['worked_hours']:.2f}")
                d4.metric("Daily Span", f"{sel['span_hours']:.2f}")
                d5.metric("Threshold", f"{threshold_hours:.2f}")
                st.metric("Premium Owed", f"${sel['premium_owed']:,.2f}")

                st.markdown("**Shifts that day**")
                day_shifts = shifts[
                    (shifts["employee"] == sel["employee"])
                    & (shifts["start_date"] == sel["workday"])
                    & (shifts["has_clock_times"])
                ].sort_values("in_dt")
                shift_view = pd.DataFrame({
                    "In": day_shifts["in_dt"].apply(format_hhmm),
                    "Out": day_shifts["out_dt"].apply(format_hhmm),
                    "Duration (h)": (
                        (day_shifts["out_dt"] - day_shifts["in_dt"]).dt.total_seconds() / 3600
                    ).round(2),
                    "Job": day_shifts["job_code"],
                })
                st.dataframe(shift_view, use_container_width=True, hide_index=True)

                st.markdown("**Reason**")
                st.write(
                    f"Daily span of {format_span(sel['span_hours'])} exceeded the "
                    f"{threshold_hours:.2f}h threshold "
                    f"(First In: {format_hhmm(sel['first_in'])}, Last Out: {format_hhmm(sel['last_out'])})."
                )
                if sel["manual_review"]:
                    st.warning(sel["manual_review_reason"])

# ============================================================ All Workdays tab
with tab_all:
    st.subheader("All Workdays (eligible and not)")
    if daily.empty:
        st.info("No workdays to show.")
    else:
        st.dataframe(build_daily_display_table(daily), use_container_width=True, hide_index=True)

# ============================================================ Data Issues tab
with tab_issues:
    st.subheader("Data Issues")
    st.caption("Every problematic row is surfaced here — never silently discarded from the file.")

    incomplete_count = len(result.incomplete)
    other_issue_count = len(result.issues)
    review_count = result.manual_review.shape[0]
    total_issues = incomplete_count + other_issue_count + review_count

    issue_type = st.radio(
        "Filter", ["All Issues", "Missing Clock Time", "Invalid Date / Time", "Manual Review"],
        horizontal=True, key="issue_filter",
    )
    st.caption(
        f"{total_issues} total issue(s): {incomplete_count} missing clock time, "
        f"{other_issue_count} invalid date/time, {review_count} manual review"
    )

    def _recommended_action(issue: str) -> str:
        return {
            "Missing Clock In": "Confirm the actual clock-in time with the employee/manager and correct the source record.",
            "Missing Clock Out": "Confirm the actual clock-out time with the employee/manager and correct the source record.",
            "Invalid Date": "Verify the Start/End Date values in the source system; the date could not be parsed.",
            "Invalid Time": "Verify clock-in/clock-out order in the source system - Out was not after In.",
        }.get(issue, "Review the source record manually.")

    if issue_type in ("All Issues", "Missing Clock Time") and not result.incomplete.empty:
        st.markdown("#### ⏱️ Missing Clock Time")
        cols = ["employee", "type", "start_date", "in_dt", "end_date", "out_dt"]
        mc = result.incomplete[cols].rename(columns={
            "employee": "Employee", "type": "Type", "start_date": "Date",
            "in_dt": "In", "end_date": "End Date", "out_dt": "Out",
        })
        mc["Issue Type"] = mc.apply(lambda r: "Missing Clock Out" if pd.notna(r["In"]) else "Missing Clock In", axis=1)
        mc["Details"] = mc.apply(lambda r: f"In: {r['In']}" if pd.notna(r["In"]) else f"Out: {r['Out']}", axis=1)
        mc["Recommended Action"] = mc["Issue Type"].apply(_recommended_action)
        st.dataframe(mc[["Employee", "Date", "Issue Type", "Details", "Recommended Action"]],
                     use_container_width=True, hide_index=True)

    if issue_type in ("All Issues", "Invalid Date / Time") and not result.issues.empty:
        other = result.issues[result.issues["issue"].isin(["Invalid Date", "Invalid Time"])]
        if not other.empty:
            st.markdown("#### 🚫 Invalid Date / Time")
            iv = other.rename(columns={"employee": "Employee", "start_date": "Date", "issue": "Issue Type", "details": "Details"})
            iv["Recommended Action"] = iv["Issue Type"].apply(_recommended_action)
            st.dataframe(iv[["Employee", "Date", "Issue Type", "Details", "Recommended Action"]],
                         use_container_width=True, hide_index=True)

    if issue_type in ("All Issues", "Manual Review") and not result.manual_review.empty:
        st.markdown("#### 🟡 Manual Review — Possible Duplicate Employee Names")
        st.caption(
            "Overlapping shifts under the same name — one person cannot work "
            "two shifts at once. This most likely means two different "
            "employees share a name. Use the Connecteam User ID in production "
            "to avoid this."
        )
        mr = result.manual_review[["employee", "workday", "first_in", "last_out", "manual_review_reason"]].copy()
        mr["Recommended Action"] = "Confirm employee identity manually; consider requiring a unique ID per employee."
        st.dataframe(
            mr.rename(columns={
                "employee": "Employee", "workday": "Date", "first_in": "First In",
                "last_out": "Last Out", "manual_review_reason": "Details",
            })[["Employee", "Date", "First In", "Last Out", "Details", "Recommended Action"]],
            use_container_width=True, hide_index=True,
        )

    if total_issues == 0:
        st.success("No data issues found.")

# ============================================================ Export tab
with tab_export:
    st.subheader("Export results")
    st.markdown(
        "Download a **Payroll Report** workbook with **3 sheets**:\n"
        "1. **Original Timesheet** — every original row, plus computed columns "
        "(Spread Workday, Worked Hours, Daily Span, Eligible, Premium Amount, "
        "Validation Status, Review Note). Rows belonging to an eligible workday are "
        "highlighted green; the Premium Amount appears only once per eligible "
        "workday, on its first row, so it can never be double-summed.\n"
        "2. **Eligible Workdays** — one row per eligible workday only, with summary totals.\n"
        "3. **All Workdays** — one row per workday, eligible and not, with summary totals."
    )
    st.caption(
        "⚠️ Reminder: employee identity in this export is name-based (see "
        "sidebar). A production export should key off the Connecteam User ID."
    )
    excel_bytes = build_excel(raw, shifts, result)
    st.download_button(
        "⬇️ Download Payroll Report (.xlsx)",
        data=excel_bytes,
        file_name="payroll_audit_report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
