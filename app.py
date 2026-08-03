"""
app.py
------
Streamlit front-end for the "Payroll Audit - Spread of Hours Analyzer"
(a demo built for the Connecteam Technical Product & Integration Specialist
home assignment - NOT an official Connecteam product; see the disclosure in
the hero and in Analysis Settings).

Flow: land -> upload (or load the bundled fictional sample) -> watch the real
pipeline run -> review the summary -> explore results across five views ->
export a 3-sheet payroll report.

All business logic lives in logic.py, export formatting in export.py,
insight text in insights.py, display formatting in utils.py, and the design
system in theme.py. This file is layout and interaction only - it computes
no payroll numbers of its own, it only arranges values that logic.py has
already produced.
"""
from __future__ import annotations

import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import rules
import theme
from export import build_excel
from insights import generate_insights
from logic import analyze, DEFAULT_PREMIUM_AMOUNT, DEFAULT_THRESHOLD_HOURS
from parser import TimesheetFormatError, load_with_raw
from rules import RuleConfig
from utils import build_daily_display_table, format_hhmm, format_money, format_span

st.set_page_config(
    page_title="Payroll Audit - Spread of Hours Analyzer",
    page_icon="🕐",
    layout="wide",
    initial_sidebar_state="collapsed",
)
theme.inject()

SAMPLE_PATH = Path(__file__).parent / "tests" / "sample_connecteam_timesheet.xlsx"

PIPELINE_STEPS = [
    "Validating file",
    "Reading shifts",
    "Calculating workday spans",
    "Detecting eligible workdays",
    "Building payroll report",
]

ss = st.session_state
ss.setdefault("stage", "landing")
ss.setdefault("source", None)
ss.setdefault("nonce", 0)
ss.setdefault("location", rules.DEFAULT_LOCATION)       # United States by default
ss.setdefault("us_jur", rules.NEW_YORK)                 # New York by default
ss.setdefault("rule_names", {})                         # rule key -> name
ss.setdefault("rule_vals", {})                          # rule key -> (threshold, premium)
ss.setdefault("currency", rules.DEFAULT_CURRENCY)       # Custom Rule only


def active_key() -> str:
    """The rule key implied by the selected work location (+ US jurisdiction)."""
    keys = rules.LOCATIONS[ss.location]["rules"]
    return ss.us_jur if ss.location == rules.US else keys[0]


def rule_values(key: str) -> tuple[float, float]:
    """Per-rule threshold/premium. The New York preset ships configured; every
    manual rule starts at zero so it cannot silently calculate before the user
    has actually set it up."""
    if key not in ss.rule_vals:
        ss.rule_vals[key] = ((rules.NY_THRESHOLD_HOURS, rules.NY_PREMIUM_AMOUNT)
                             if key == rules.NEW_YORK else (0.0, 0.0))
    return ss.rule_vals[key]


def current_rule() -> RuleConfig:
    """Assemble the selected rule from UI state. Carries values only - the
    calculation itself stays in logic.analyze(), shared by every location."""
    key = active_key()
    opt = rules.RULE_OPTIONS[key]
    th, pr = rule_values(key)
    name = ss.rule_names.get(key, opt["name"])
    currency = ss.currency if key == rules.CUSTOM else opt["currency"]
    return RuleConfig(key, name, float(th), float(pr), currency)


def reset_to_landing() -> None:
    ss.stage = "landing"
    ss.source = None
    ss.pop("raw", None)
    ss.pop("shifts", None)
    ss.nonce += 1


# ============================================================ Analysis Settings
def render_settings(context: str) -> None:
    """Everything that used to live in the permanent sidebar, on demand."""
    with st.expander("⚙️  Analysis Settings", expanded=False):
        st.markdown(
            "<p class='t-eyebrow' style='margin-bottom:8px'>Work Location</p>",
            unsafe_allow_html=True,
        )
        loc_keys = list(rules.LOCATIONS.keys())
        loc_labels = [rules.LOCATIONS[k]["label"] for k in loc_keys]
        picked_loc = st.radio(
            "Work Location", loc_labels,
            index=loc_keys.index(ss.location) if ss.location in loc_keys else 0,
            horizontal=True, key=f"loc_pick_{context}", label_visibility="collapsed",
        )
        ss.location = loc_keys[loc_labels.index(picked_loc)]

        # The United States is the only location with more than one rule.
        if ss.location == rules.US:
            jur_keys = rules.LOCATIONS[rules.US]["rules"]
            jur_labels = [rules.JURISDICTION_LABELS[k] for k in jur_keys]
            picked_jur = st.radio(
                "Jurisdiction", jur_labels,
                index=jur_keys.index(ss.us_jur) if ss.us_jur in jur_keys else 0,
                horizontal=True, key=f"jur_pick_{context}",
            )
            ss.us_jur = jur_keys[jur_labels.index(picked_jur)]

        key = active_key()
        opt = rules.RULE_OPTIONS[key]
        manual = rules.is_manual(key)
        th0, pr0 = rule_values(key)

        if manual:
            # Widget keys are per-rule and deliberately NOT the durable key:
            # Streamlit discards state for widgets it did not render last run,
            # so a widget keyed on the stored value would blank out whenever
            # the user switches locations and comes back.
            ss.rule_names[key] = st.text_input(
                opt["manual"], value=ss.rule_names.get(key, opt["name"]),
                key=f"rname_{key}_{context}",
                help="Recorded on the dashboard badge and in the Excel report.",
            )

        c1, c2, c3 = st.columns(3)
        with c1:
            th = st.number_input(
                "Daily Span Threshold (hrs)", min_value=0.0, max_value=24.0, step=0.5,
                value=float(th0), key=f"th_{key}_{context}",
                help="A workday is flagged when its span strictly exceeds this value. "
                     "New York's Spread of Hours rule uses 10 hours.",
            )
        with c2:
            pr = st.number_input(
                "Premium Amount", min_value=0.0, step=0.50, format="%.2f",
                value=float(pr0), key=f"pr_{key}_{context}",
                help="Flat premium owed for each day whose span exceeds the threshold.",
            )
        with c3:
            if key == rules.CUSTOM:
                codes = list(rules.CURRENCIES.keys())
                ss.currency = st.selectbox(
                    "Currency", codes,
                    index=codes.index(ss.currency) if ss.currency in codes else 0,
                    key=f"cur_{context}",
                )
            else:
                st.markdown(
                    "<div style='padding-top:26px'><span class='badge info'>"
                    f"<span class='dot'></span>Currency: {opt['currency']}</span></div>",
                    unsafe_allow_html=True,
                )
        ss.rule_vals[key] = (th, pr)

        rule = current_rule()
        chips = [theme.badge("info", rule.status)]
        if rule.modified_from_preset:
            chips.append(theme.badge("warn", "Modified from preset"))
        if not rule.is_configured:
            chips.append(theme.badge("crit", "Configuration Required"))
        st.markdown("<div style='margin-top:8px;display:flex;gap:8px;flex-wrap:wrap'>"
                    + "".join(chips) + "</div>", unsafe_allow_html=True)
        with st.expander("About this rule", expanded=False):
            st.markdown(
                f"<div class='t-h2'>{opt['about_title']}</div>"
                f"<p class='t-body' style='margin-top:8px'>{opt['about_text']}</p>"
                + (f"<p class='t-cap' style='margin-top:10px'>{opt['about_note']}</p>"
                   if opt["about_note"] else ""),
                unsafe_allow_html=True,
            )

        # The results header and KPI cards read current_rule() ABOVE this
        # function's call site, so a change made here would otherwise only
        # show up on the user's next interaction. Rerun once so the badge,
        # currency and totals all reflect the new rule immediately.
        sig = (ss.location, ss.us_jur, ss.currency,
               ss.rule_names.get(key, ""), float(th), float(pr))
        if ss.get("_rule_sig") is not None and ss["_rule_sig"] != sig:
            ss["_rule_sig"] = sig
            st.rerun()
        ss["_rule_sig"] = sig

        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        st.markdown(
            "<div style='height:6px'></div>"
            + theme.insight_grid([
                {"icon": "📐", "label": "How eligibility works",
                 "value": "Daily Span only",
                 "note": "First clock-in to last clock-out - never Worked Hours. A split "
                         "shift with a long gap can qualify on few worked hours."},
                {"icon": "🪪", "label": "Employee identity limitation",
                 "value": "Name-based",
                 "note": "This export has no unique employee ID. Production should group "
                         "by the Connecteam User ID, not a parsed name."},
                {"icon": "🔒", "label": "Privacy",
                 "value": "Processed in session",
                 "note": "Uploaded data stays in this app session. Nothing is stored or "
                         "sent anywhere else."},
            ]),
            unsafe_allow_html=True,
        )


# ============================================================ Landing
if ss.stage == "landing":
    st.markdown(
        "<div class='hero'>"
        "<div class='mark'>🕐</div>"
        "<div class='pill'>⚡ Demo built for the Connecteam home assignment</div>"
        "<h1 class='t-display'>Spread of Hours Analyzer</h1>"
        "<p class='t-eyebrow' style='margin-top:9px'>Payroll Audit Tool</p>"
        "<p class='lede' style='margin-top:14px'>Identify workdays eligible for a "
        "Spread of Hours premium in seconds - straight from a Connecteam timesheet export.</p>"
        "</div>",
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height:22px'></div>", unsafe_allow_html=True)

    pad_l, mid, pad_r = st.columns([1, 2.4, 1])
    with mid:
        uploaded = st.file_uploader(
            "Upload Timesheet", type=["xlsx", "csv"], key=f"uploader_{ss.nonce}",
            help="Connecteam Timesheet Overview export (.xlsx or .csv).",
        )
        st.markdown(
            "<p class='t-cap' style='text-align:center;margin-top:-2px'>"
            "Supports XLSX and CSV &nbsp;·&nbsp; up to 200MB</p>",
            unsafe_allow_html=True,
        )

        if uploaded is not None:
            ss.source = ("upload", uploaded)
            ss.stage = "processing"
            st.rerun()

        st.markdown(
            "<div style='display:flex;align-items:center;gap:14px;margin:20px 0 14px 0'>"
            "<div style='flex:1;height:1px;background:#E6EAF2'></div>"
            "<span class='t-cap'>or</span>"
            "<div style='flex:1;height:1px;background:#E6EAF2'></div></div>",
            unsafe_allow_html=True,
        )

        if st.button("🧪  Try Sample Data", key="try_sample"):
            if SAMPLE_PATH.exists():
                ss.source = ("sample", str(SAMPLE_PATH))
                ss.stage = "processing"
                st.rerun()
            else:
                st.error("The bundled sample file could not be found.")
        st.markdown(
            "<p class='t-cap' style='text-align:center;margin-top:2px'>"
            "Loads a fictional timesheet - every name in it is made up.</p>",
            unsafe_allow_html=True,
        )

        st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
        render_settings("landing")

    st.markdown("<div style='height:40px'></div>", unsafe_allow_html=True)
    st.markdown(theme.section("How does it work?"), unsafe_allow_html=True)
    st.markdown(
        theme.steps_grid([
            {"icon": "📤", "title": "Upload",
             "text": "Drop in a Connecteam Timesheet Overview export. Nothing leaves this session."},
            {"icon": "⚙️", "title": "Analyze",
             "text": "Every workday is rebuilt from its shifts, then measured first clock-in to last clock-out."},
            {"icon": "📊", "title": "Export",
             "text": "Review flagged days and download an annotated 3-sheet payroll report."},
        ]),
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p class='t-cap' style='text-align:center;margin-top:34px'>"
        "Not an official Connecteam product · does not use Connecteam's logo or branding</p>",
        unsafe_allow_html=True,
    )
    st.stop()


# ============================================================ Processing
if ss.stage == "processing":
    holder = st.empty()
    kind, payload = ss.source

    try:
        # Each rendered step wraps the real work that follows it.
        holder.markdown(theme.checklist(PIPELINE_STEPS, 0), unsafe_allow_html=True)
        time.sleep(0.18)

        holder.markdown(theme.checklist(PIPELINE_STEPS, 1), unsafe_allow_html=True)
        raw, shifts = load_with_raw(payload)          # parse + schema validation
        time.sleep(0.18)

        holder.markdown(theme.checklist(PIPELINE_STEPS, 2), unsafe_allow_html=True)
        _probe_rule = current_rule()
        probe = analyze(shifts, threshold_hours=_probe_rule.threshold_hours or 10.0,
                        premium_amount=_probe_rule.premium_amount)
        time.sleep(0.18)

        holder.markdown(theme.checklist(PIPELINE_STEPS, 3), unsafe_allow_html=True)
        _ = probe.flagged                              # eligibility resolved
        time.sleep(0.18)

        holder.markdown(theme.checklist(PIPELINE_STEPS, 4), unsafe_allow_html=True)
        _ = build_excel(raw, shifts, probe)            # report assembled
        time.sleep(0.18)

        holder.markdown(theme.checklist(PIPELINE_STEPS, len(PIPELINE_STEPS)), unsafe_allow_html=True)
        time.sleep(0.25)
    except TimesheetFormatError as e:
        holder.empty()
        st.error(str(e))
        if st.button("← Back", key="err_back"):
            reset_to_landing()
            st.rerun()
        st.stop()
    except Exception as e:  # noqa: BLE001 - surfaced to the user verbatim
        holder.empty()
        st.error(f"Couldn't read this file: {e}")
        if st.button("← Back", key="err_back2"):
            reset_to_landing()
            st.rerun()
        st.stop()

    if shifts.empty:
        holder.empty()
        st.markdown(
            theme.empty_state("📭", "No employee rows to analyze",
                              "This file parsed correctly but contains no shift records."),
            unsafe_allow_html=True,
        )
        if st.button("← Try another file", key="empty_back"):
            reset_to_landing()
            st.rerun()
        st.stop()

    ss.raw, ss.shifts = raw, shifts
    ss.stage = "summary"
    holder.empty()
    st.rerun()


# ============================================================ Shared state
raw: pd.DataFrame = ss.raw
shifts: pd.DataFrame = ss.shifts
rule = current_rule()
threshold_hours: float = rule.threshold_hours
premium_amount: float = rule.premium_amount
currency: str = rule.currency

if not rule.is_configured:
    # A manual jurisdiction with no rule set must NOT produce a number - an
    # empty threshold would flag every workday and read as a legal finding.
    st.markdown(
        "<div style='display:flex;align-items:center;gap:13px;margin-bottom:14px'>"
        "<div style='width:42px;height:42px;border-radius:12px;flex:0 0 auto;"
        "background:linear-gradient(145deg,#2563EB,#1E40AF);display:flex;align-items:center;"
        "justify-content:center;font-size:20px'>🕐</div>"
        "<div><div class='t-h1' style='font-size:21px'>Payroll Audit</div>"
        "<div class='t-cap'>Spread of Hours Analyzer</div></div>"
        f"<span class='badge crit' style='margin-left:6px'><span class='dot'></span>"
        f"Configuration Required</span></div>",
        unsafe_allow_html=True,
    )
    render_settings("results")
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    st.markdown(
        theme.empty_state(
            "⚙️", "Configuration Required",
            f"{rule.work_location} uses a manually configured rule "
            f"({rule.status}). Open Analysis Settings and set a rule name and a "
            "daily span threshold above 0 before results can be calculated.",
        ),
        unsafe_allow_html=True,
    )
    if st.button("＋  New analysis", key="new_unconfigured"):
        reset_to_landing()
        st.rerun()
    st.stop()

result = analyze(shifts, threshold_hours=threshold_hours, premium_amount=premium_amount)
daily = result.daily
n_employees = int(shifts["employee"].nunique())
n_workdays = len(daily)
n_eligible = int(daily["flagged"].sum()) if not daily.empty else 0
n_review = int(result.manual_review.shape[0])


# ============================================================ Summary
if ss.stage == "summary":
    pad_l, mid, pad_r = st.columns([1, 3, 1])
    with mid:
        st.markdown(
            "<div class='done-card'>"
            "<div class='tick'>✓</div>"
            "<h2 class='t-h1'>Analysis completed</h2>"
            "<p class='t-sub' style='margin-top:6px'>Your timesheet has been audited "
            "against the Spread of Hours rule.</p>"
            "<div class='done-grid'>"
            f"<div class='done-cell'><div class='v'>{n_employees}</div><div class='l'>Employees</div></div>"
            f"<div class='done-cell'><div class='v'>{n_workdays}</div><div class='l'>Workdays</div></div>"
            f"<div class='done-cell'><div class='v'>{n_eligible}</div><div class='l'>Eligible Workdays</div></div>"
            f"<div class='done-cell hi'><div class='v'>{rule.symbol}{result.total_premium_owed:,.0f}</div>"
            "<div class='l'>Estimated Payroll Impact</div></div>"
            "</div></div>",
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
        b1, b2 = st.columns([2, 1])
        with b1:
            if st.button("View Results  →", key="view_results", type="primary"):
                ss.stage = "results"
                st.rerun()
        with b2:
            if st.button("New analysis", key="new_from_summary"):
                reset_to_landing()
                st.rerun()
    st.stop()


# ============================================================ Results header
head_l, head_r = st.columns([3, 1])
with head_l:
    st.markdown(
        "<div style='display:flex;align-items:center;gap:13px'>"
        "<div style='width:42px;height:42px;border-radius:12px;flex:0 0 auto;"
        "background:linear-gradient(145deg,#2563EB,#1E40AF);display:flex;align-items:center;"
        "justify-content:center;font-size:20px;box-shadow:0 6px 16px rgba(37,99,235,.28)'>🕐</div>"
        "<div><div class='t-h1' style='font-size:21px'>Payroll Audit</div>"
        "<div class='t-cap'>Spread of Hours Analyzer</div></div>"
        f"<span class='badge info' style='margin-left:6px'><span class='dot'></span>"
        f"{rule.badge}</span>"
        + (theme.badge("warn", "Modified from preset") if rule.modified_from_preset else "")
        + "</div>",
        unsafe_allow_html=True,
    )
with head_r:
    if st.button("＋  New analysis", key="new_analysis"):
        reset_to_landing()
        st.rerun()

st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
render_settings("results")
st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

if n_review > 0:
    st.markdown(
        f"<div class='card' style='border-color:rgba(180,83,9,.28);background:#FFFBEB'>"
        f"<div style='display:flex;gap:11px;align-items:flex-start'>"
        f"<span style='font-size:18px;line-height:1.2'>⚠️</span><div>"
        f"<div class='t-h2' style='color:#78350F'>{n_review} workday"
        f"{'s' if n_review != 1 else ''} flagged for manual review</div>"
        f"<div class='t-body' style='color:#92400E;font-size:13.5px;margin-top:4px'>"
        "Overlapping shifts were found under the same employee name, which is physically "
        "impossible for one person - most likely two different employees share a name. "
        "See the Data Issues view.</div></div></div></div>",
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

# ============================================================ KPI cards
st.markdown(
    theme.kpi_grid([
        {"icon": "👥", "value": n_employees, "label": "Employees Analyzed",
         "trend": f"{len(shifts):,} shift records"},
        {"icon": "🗓️", "value": n_workdays, "label": "Workdays Analyzed",
         "trend": "Grouped by employee and date"},
        {"icon": "🟢", "value": n_eligible, "label": "Eligible Workdays",
         "trend": f"Span over {threshold_hours:g}h threshold"},
        {"icon": "💵", "value": format_money(result.total_premium_owed, currency),
         "label": "Estimated Payroll Impact",
         "trend": f"{format_money(premium_amount, currency)} per flagged day", "accent": True},
        {"icon": "🔍", "value": n_review, "label": "Manual Reviews",
         "trend": "Identity conflicts to confirm"},
    ]),
    unsafe_allow_html=True,
)

st.markdown("<div style='height:22px'></div>", unsafe_allow_html=True)

tab_overview, tab_eligible, tab_all, tab_issues, tab_export = st.tabs(
    ["Overview", "Eligible Workdays", "All Workdays", "Data Issues", "Export"]
)

# ============================================================ Overview
with tab_overview:
    ins_cards = []
    if not daily.empty:
        max_span = daily["span_hours"].max()
        ins_cards.append({"icon": "⏱️", "label": "Largest Daily Span",
                          "value": format_span(max_span),
                          "note": "First clock-in to last clock-out"})
    flagged_all = result.flagged
    if not flagged_all.empty:
        by_emp = flagged_all.groupby("employee")["premium_owed"].sum().sort_values(ascending=False)
        top_val = by_emp.iloc[0]
        tied = by_emp[by_emp == top_val]
        if len(tied) > 1:
            # A flat premium means employees with the same number of flagged days
            # tie exactly. Naming one would imply a ranking that does not exist.
            ins_cards.append({"icon": "🥇", "label": "Highest Premium Employee",
                              "value": f"{len(tied)} employees tied",
                              "note": f"each owed {format_money(top_val, currency)} - the premium is a flat rate"})
        else:
            days = int((flagged_all["employee"] == by_emp.index[0]).sum())
            ins_cards.append({"icon": "🥇", "label": "Highest Premium Employee",
                              "value": str(by_emp.index[0]),
                              "note": f"{format_money(top_val, currency)} across {days} day(s)"})
    ins_cards.append({"icon": "🔍", "label": "Manual Reviews", "value": n_review,
                      "note": "Overlapping shifts under one name"})
    ins_cards.append({"icon": "💵", "label": "Estimated Payroll Impact",
                      "value": format_money(result.total_premium_owed, currency),
                      "note": f"{n_eligible} eligible workday(s)"})

    st.markdown(theme.section("Payroll insights", "Computed directly from this file - not an AI call"),
                unsafe_allow_html=True)
    st.markdown(theme.insight_grid(ins_cards), unsafe_allow_html=True)

    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)

    c_left, c_right = st.columns([1.65, 1])

    with c_left:
        st.markdown(theme.section("Worked hours vs daily span",
                                  "Why a day qualifies - gap, not workload"), unsafe_allow_html=True)
        if daily.empty:
            st.markdown(theme.empty_state("📈", "Nothing to chart",
                                          "No workdays were produced from this file."),
                        unsafe_allow_html=True)
        else:
            top_days = daily.nlargest(min(10, len(daily)), "span_hours").copy()
            top_days["Workday"] = (
                top_days["employee"].astype(str) + "  ·  " + top_days["workday"].astype(str)
            )
            base = alt.Chart(top_days).encode(
                y=alt.Y("Workday:N", sort="-x", title=None,
                        axis=alt.Axis(labelLimit=190, labelFontSize=11, labelColor="#475569")),
            )
            span_bar = base.mark_bar(size=17, cornerRadius=5, color="#DBE5F7").encode(
                x=alt.X("span_hours:Q", title="Hours",
                        axis=alt.Axis(grid=True, gridColor="#EEF2F8", labelColor="#94A3B8",
                                      titleColor="#94A3B8", titleFontSize=11)),
                tooltip=[alt.Tooltip("Workday:N", title="Workday"),
                         alt.Tooltip("span_hours:Q", title="Daily span (h)", format=".2f"),
                         alt.Tooltip("worked_hours:Q", title="Worked (h)", format=".2f")],
            )
            worked_bar = base.mark_bar(size=17, cornerRadius=5, color="#2563EB").encode(
                x=alt.X("worked_hours:Q", title=""),
                tooltip=[alt.Tooltip("Workday:N", title="Workday"),
                         alt.Tooltip("worked_hours:Q", title="Worked (h)", format=".2f")],
            )
            threshold_line = alt.Chart(pd.DataFrame({"t": [threshold_hours]})).mark_rule(
                color="#DC2626", strokeDash=[5, 4], size=1.5
            ).encode(x="t:Q")
            st.altair_chart(
                (span_bar + worked_bar + threshold_line).properties(
                    height=max(210, 34 * len(top_days)), width="container"
                ).configure_view(stroke=None)
            )
            st.markdown(
                "<p class='t-cap'>Light bar = daily span · solid blue = hours actually worked · "
                "red dashed line = threshold. The gap between them is unpaid break time, which "
                "still counts toward the span.</p>",
                unsafe_allow_html=True,
            )

    with c_right:
        st.markdown(theme.section("Eligible vs normal"), unsafe_allow_html=True)
        if daily.empty:
            st.markdown(theme.empty_state("🥧", "No workdays", "Nothing to summarize yet."),
                        unsafe_allow_html=True)
        else:
            split = pd.DataFrame({
                "Status": ["Eligible", "Normal"],
                "Workdays": [n_eligible, max(n_workdays - n_eligible, 0)],
            })
            donut = alt.Chart(split).mark_arc(innerRadius=58, cornerRadius=5, stroke="#fff",
                                              strokeWidth=2).encode(
                theta=alt.Theta("Workdays:Q", stack=True),
                color=alt.Color("Status:N",
                                scale=alt.Scale(domain=["Eligible", "Normal"],
                                                range=["#2563EB", "#E2E8F0"]),
                                legend=alt.Legend(orient="bottom", title=None,
                                                  labelColor="#475569", labelFontSize=12)),
                tooltip=["Status:N", "Workdays:Q"],
            ).properties(height=250, width="container").configure_view(stroke=None)
            st.altair_chart(donut)
            pct = (n_eligible / n_workdays * 100) if n_workdays else 0
            st.markdown(
                f"<p class='t-cap' style='text-align:center;margin-top:-6px'>"
                f"{pct:.0f}% of analyzed workdays qualify for a premium.</p>",
                unsafe_allow_html=True,
            )

    with st.expander("📄  Full narrative summary"):
        for line in generate_insights(result):
            st.markdown(f"- {line}")

# ============================================================ Eligible Workdays
with tab_eligible:
    flagged = result.flagged
    st.markdown(theme.section("Eligible workdays",
                              "Days whose span exceeded the threshold"), unsafe_allow_html=True)

    if flagged.empty:
        st.markdown(
            theme.empty_state("✅", "No Eligible Workdays",
                              "Everything looks good. No workdays exceeded the configured threshold."),
            unsafe_allow_html=True,
        )
    else:
        fc1, fc2, fc3 = st.columns([2, 1, 1])
        with fc1:
            search = st.text_input("Search employee", key="eligible_search",
                                   placeholder="Type a name…")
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

        if view.empty:
            st.markdown(
                theme.empty_state("🔎", "No matches",
                                  "No eligible workday matches these filters. Try clearing them."),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<p class='t-cap' style='margin:2px 0 8px 0'>Showing {len(view)} of "
                f"{len(flagged)} eligible workdays · tick the box at the left of a row "
                f"to investigate it</p>",
                unsafe_allow_html=True,
            )
            display = build_daily_display_table(view, currency).reset_index(drop=True)
            event = st.dataframe(
                display, use_container_width=True, hide_index=True,
                on_select="rerun", selection_mode="single-row", key="eligible_table",
            )

            selected_rows = event.selection.rows if event and event.selection else []
            if not selected_rows:
                st.markdown(
                    "<p class='t-cap' style='text-align:center;padding:14px 0'>"
                    "▲ Tick the checkbox at the left of any row above to open its "
                    "full breakdown.</p>",
                    unsafe_allow_html=True,
                )
            else:
                sel = view.reset_index(drop=True).iloc[selected_rows[0]]
                st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

                with st.container(border=True):
                    st.markdown(
                        "<div style='display:flex;align-items:center;gap:11px;flex-wrap:wrap'>"
                        "<span style='font-size:20px'>🧾</span>"
                        f"<span class='t-h1' style='font-size:19px'>{sel['employee']}</span>"
                        f"<span class='badge info'><span class='dot'></span>{sel['workday']}</span>"
                        + (theme.badge("info", "🌙 Overnight shift")
                           if sel.get("overnight", False) else "")
                        + (theme.badge("warn", "Manual review") if sel["manual_review"] else "")
                        + "</div>",
                        unsafe_allow_html=True,
                    )

                    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
                    st.markdown(
                        theme.facts([
                            {"icon": "🕓", "label": "First Start", "value": format_hhmm(sel["first_in"])},
                            {"icon": "🕗", "label": "Final End", "value": format_hhmm(sel["last_out"])},
                            {"icon": "🌙", "label": "Overnight",
                             "value": "Yes" if sel.get("overnight", False) else "No"},
                            {"icon": "⚙️", "label": "Worked Hours", "value": format_span(sel["worked_hours"])},
                            {"icon": "📐", "label": "Daily Span", "value": format_span(sel["span_hours"]), "hi": True},
                            {"icon": "🎚️", "label": "Threshold", "value": f"{threshold_hours:g}h"},
                            {"icon": "💵", "label": "Premium", "value": format_money(sel["premium_owed"], currency), "hi": True},
                        ]),
                        unsafe_allow_html=True,
                    )

                    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
                    st.markdown(theme.section("Shift timeline"), unsafe_allow_html=True)

                    day_shifts = shifts[
                        (shifts["employee"] == sel["employee"])
                        & (shifts["start_date"] == sel["workday"])
                        & (shifts["has_clock_times"])
                    ].sort_values("in_dt")

                    total_s = (sel["last_out"] - sel["first_in"]).total_seconds()
                    segs = []
                    if total_s > 0:
                        for i, (_, r) in enumerate(day_shifts.iterrows(), start=1):
                            left = (r["in_dt"] - sel["first_in"]).total_seconds() / total_s * 100
                            width = (r["out_dt"] - r["in_dt"]).total_seconds() / total_s * 100
                            dur = (r["out_dt"] - r["in_dt"]).total_seconds() / 3600
                            segs.append({
                                "left": max(0.0, left),
                                "width": max(1.2, min(width, 100 - max(0.0, left))),
                                "label": f"Shift {i}",
                                "title": f"Shift {i}: {format_hhmm(r['in_dt'])} → "
                                         f"{format_hhmm(r['out_dt'])} ({format_span(dur)})",
                            })
                    st.markdown(
                        theme.timeline(segs, format_hhmm(sel["first_in"]), format_hhmm(sel["last_out"])),
                        unsafe_allow_html=True,
                    )

                    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
                    shift_view = pd.DataFrame({
                        "Shift": [f"Shift {i}" for i in range(1, len(day_shifts) + 1)],
                        "In": day_shifts["in_dt"].apply(format_hhmm).tolist(),
                        "Out": day_shifts["out_dt"].apply(format_hhmm).tolist(),
                        "Duration": [
                            format_span(v) for v in
                            ((day_shifts["out_dt"] - day_shifts["in_dt"]).dt.total_seconds() / 3600)
                        ],
                        "Job": day_shifts["job_code"].tolist(),
                    })
                    st.dataframe(shift_view, use_container_width=True, hide_index=True)

                    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
                    st.markdown(
                        f"<div class='reason'><b>Why this day qualifies</b><br>"
                        f"The daily span of {format_span(sel['span_hours'])} exceeded the "
                        f"{threshold_hours:g}h threshold "
                        f"(first in {format_hhmm(sel['first_in'])}, last out "
                        f"{format_hhmm(sel['last_out'])}). Eligibility is decided by span, "
                        f"not by the {format_span(sel['worked_hours'])} actually worked.</div>",
                        unsafe_allow_html=True,
                    )
                    if sel["manual_review"]:
                        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
                        st.warning(sel["manual_review_reason"])

# ============================================================ All Workdays
with tab_all:
    st.markdown(theme.section("All workdays", "Eligible and normal, side by side"),
                unsafe_allow_html=True)
    if daily.empty:
        st.markdown(
            theme.empty_state("🗓️", "No workdays to show",
                              "This file produced no complete workdays to analyze."),
            unsafe_allow_html=True,
        )
    else:
        only_eligible = st.toggle("Show eligible only", value=False, key="all_toggle")
        table = daily[daily["flagged"]] if only_eligible else daily
        if table.empty:
            st.markdown(
                theme.empty_state("✅", "No Eligible Workdays",
                                  "Everything looks good. No workdays exceeded the threshold."),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<p class='t-cap' style='margin:2px 0 8px 0'>{len(table)} workday(s) · "
                "click any column header to sort</p>",
                unsafe_allow_html=True,
            )
            st.dataframe(build_daily_display_table(table, currency), use_container_width=True, hide_index=True)

# ============================================================ Data Issues
with tab_issues:
    st.markdown(theme.section("Data issues", "Every problematic row is surfaced, never silently dropped"),
                unsafe_allow_html=True)

    incomplete_count = len(result.incomplete)
    invalid_rows = (
        result.issues[result.issues["issue"].isin(["Invalid Date", "Invalid Time"])]
        if not result.issues.empty else result.issues
    )
    invalid_count = len(invalid_rows)
    total_issues = incomplete_count + invalid_count + n_review

    if total_issues == 0:
        st.markdown(
            theme.empty_state("🎉", "No Data Issues",
                              "Great. No validation issues were found in this timesheet."),
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            theme.kpi_grid([
                {"icon": "🛑", "value": n_review, "label": "Critical",
                 "trend": "Identity conflict - payroll may be misattributed"},
                {"icon": "⚠️", "value": incomplete_count, "label": "Review",
                 "trend": "Missing clock time - day cannot be assessed"},
                {"icon": "ℹ️", "value": invalid_count, "label": "Information",
                 "trend": "Malformed rows excluded from analysis"},
            ]),
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)

        issue_type = st.radio(
            "Filter", ["All Issues", "Critical", "Review", "Information"],
            horizontal=True, key="issue_filter", label_visibility="collapsed",
        )

        def _recommended_action(issue: str) -> str:
            return {
                "Missing Clock In": "Confirm the actual clock-in time with the employee/manager and correct the source record.",
                "Missing Clock Out": "Confirm the actual clock-out time with the employee/manager and correct the source record.",
                "Invalid Date": "Verify the Start/End Date values in the source system; the date could not be parsed.",
                "Invalid Time": "Verify clock-in/clock-out order in the source system - Out was not after In.",
            }.get(issue, "Review the source record manually.")

        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

        if issue_type in ("All Issues", "Critical") and not result.manual_review.empty:
            st.markdown(
                theme.badge("crit", "Critical") +
                "<span class='t-h2' style='margin-left:9px'>Possible duplicate employee names</span>",
                unsafe_allow_html=True,
            )
            st.markdown(
                "<p class='t-cap' style='margin:5px 0 9px 0'>Overlapping shifts under one name - "
                "one person cannot work two shifts at once. Premium may be attributed to the wrong "
                "person. Use the Connecteam User ID in production.</p>",
                unsafe_allow_html=True,
            )
            mr = result.manual_review[
                ["employee", "workday", "first_in", "last_out", "manual_review_reason"]
            ].copy()
            mr["Recommended Action"] = "Confirm employee identity manually; consider requiring a unique ID per employee."
            st.dataframe(
                mr.rename(columns={
                    "employee": "Employee", "workday": "Date", "first_in": "First In",
                    "last_out": "Last Out", "manual_review_reason": "Details",
                })[["Employee", "Date", "First In", "Last Out", "Details", "Recommended Action"]],
                use_container_width=True, hide_index=True,
            )
            st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)

        if issue_type in ("All Issues", "Review") and not result.incomplete.empty:
            st.markdown(
                theme.badge("warn", "Review") +
                "<span class='t-h2' style='margin-left:9px'>Missing clock time</span>",
                unsafe_allow_html=True,
            )
            st.markdown(
                "<p class='t-cap' style='margin:5px 0 9px 0'>These rows are excluded until the "
                "missing time is supplied - a premium could be missed.</p>",
                unsafe_allow_html=True,
            )
            cols = ["employee", "type", "start_date", "in_dt", "end_date", "out_dt"]
            mc = result.incomplete[cols].rename(columns={
                "employee": "Employee", "type": "Type", "start_date": "Date",
                "in_dt": "In", "end_date": "End Date", "out_dt": "Out",
            })
            mc["Issue Type"] = mc.apply(
                lambda r: "Missing Clock Out" if pd.notna(r["In"]) else "Missing Clock In", axis=1)
            mc["Details"] = mc.apply(
                lambda r: f"In: {r['In']}" if pd.notna(r["In"]) else f"Out: {r['Out']}", axis=1)
            mc["Recommended Action"] = mc["Issue Type"].apply(_recommended_action)
            st.dataframe(mc[["Employee", "Date", "Issue Type", "Details", "Recommended Action"]],
                         use_container_width=True, hide_index=True)
            st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)

        if issue_type in ("All Issues", "Information") and invalid_count > 0:
            st.markdown(
                theme.badge("info", "Information") +
                "<span class='t-h2' style='margin-left:9px'>Invalid date / time</span>",
                unsafe_allow_html=True,
            )
            st.markdown(
                "<p class='t-cap' style='margin:5px 0 9px 0'>Malformed rows that could not be "
                "parsed and were excluded from the analysis.</p>",
                unsafe_allow_html=True,
            )
            iv = invalid_rows.rename(columns={
                "employee": "Employee", "start_date": "Date",
                "issue": "Issue Type", "details": "Details",
            })
            iv["Recommended Action"] = iv["Issue Type"].apply(_recommended_action)
            st.dataframe(iv[["Employee", "Date", "Issue Type", "Details", "Recommended Action"]],
                         use_container_width=True, hide_index=True)

# ============================================================ Export
with tab_export:
    st.markdown(theme.section("Export payroll report",
                              "An annotated workbook your payroll team can act on"),
                unsafe_allow_html=True)

    st.markdown(
        theme.sheet_cards([
            {"title": "Original Timesheet",
             "text": "Every original row and column, untouched, plus computed columns. Eligible "
                     "rows highlighted green, manual-review rows amber. The premium appears once "
                     "per eligible workday so it can never be double-summed."},
            {"title": "Eligible Workdays",
             "text": "One row per eligible workday, with a summary totals block covering workdays "
                     "analyzed, eligible workdays and total premium owed."},
            {"title": "All Workdays",
             "text": "One row per workday - eligible and not - with the same totals block, for "
                     "reconciliation against the source export."},
        ]),
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    m1, m2 = st.columns([1, 1])
    with m1:
        st.markdown(
            theme.facts([
                {"icon": "📄", "label": "Sheets", "value": "3"},
                {"icon": "🟢", "label": "Eligible rows", "value": n_eligible},
                {"icon": "💵", "label": "Total premium", "value": format_money(result.total_premium_owed, currency), "hi": True},
            ]),
            unsafe_allow_html=True,
        )
    with m2:
        excel_bytes = build_excel(raw, shifts, result, rule=rule)
        st.download_button(
            "⬇️  Download Payroll Report (.xlsx)",
            data=excel_bytes,
            file_name="payroll_audit_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        st.markdown(
            "<p class='t-cap' style='text-align:center;margin-top:8px'>"
            "Employee identity in this export is name-based · a production export "
            "should key off the Connecteam User ID.</p>",
            unsafe_allow_html=True,
        )
