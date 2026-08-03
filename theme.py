"""
theme.py
--------
Presentation layer only: the design system (CSS tokens + component styling)
and small HTML builders used by app.py.

This module contains NO business logic and NO data access - it only turns
already-computed values into markup. It sits alongside utils.py (display
formatting) for the same reason: to keep app.py focused on layout and
interaction rather than on styling minutiae.

Every value interpolated into HTML here is escaped, because employee names
and job codes originate from an uploaded file and must never be able to
inject markup into the page.
"""
from __future__ import annotations

from html import escape

# --------------------------------------------------------------------------
# Design tokens
# --------------------------------------------------------------------------
BRAND = "#2563EB"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root{
  --brand:#2563EB;
  --brand-strong:#1D4ED8;
  --brand-soft:#EFF4FF;
  --brand-ring:rgba(37,99,235,.18);

  --ink:#0F172A;
  --ink-2:#334155;
  --muted:#64748B;
  --faint:#94A3B8;

  --line:#E6EAF2;
  --line-soft:#F1F5F9;
  --surface:#FFFFFF;
  --canvas:#F7F9FC;

  --ok:#059669; --ok-soft:#ECFDF5;
  --warn:#B45309; --warn-soft:#FFFBEB;
  --crit:#DC2626; --crit-soft:#FEF2F2;
  --info:#0369A1; --info-soft:#F0F9FF;

  --r-sm:10px; --r:14px; --r-lg:18px; --r-xl:24px;
  --sh-1:0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.06);
  --sh-2:0 2px 4px rgba(16,24,40,.04), 0 8px 24px rgba(16,24,40,.07);
  --sh-3:0 12px 32px rgba(16,24,40,.10);
  --ease:cubic-bezier(.4,0,.2,1);
}

/* ---------- kill the Streamlit look ---------- */
#MainMenu, footer, header[data-testid="stHeader"]{display:none !important;}
[data-testid="stToolbar"]{display:none !important;}
[data-testid="stDecoration"]{display:none !important;}
[data-testid="stSidebar"], [data-testid="stSidebarNav"],
[data-testid="stSidebarCollapsedControl"]{display:none !important;}
[data-testid="stAppViewContainer"]{background:var(--canvas);}
[data-testid="stStatusWidget"]{display:none !important;}

html, body, [class*="css"], [data-testid="stAppViewContainer"]{
  font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
  color:var(--ink);
  -webkit-font-smoothing:antialiased;
}

.block-container{
  padding:2.25rem 2rem 4rem 2rem;
  max-width:1220px;
}
@media (max-width:820px){ .block-container{padding:1.25rem 1rem 3rem 1rem;} }

/* ---------- typography scale ---------- */
.t-display{font-size:38px;line-height:1.15;font-weight:800;letter-spacing:-.022em;color:var(--ink);margin:0;}
.t-h1{font-size:24px;line-height:1.25;font-weight:700;letter-spacing:-.015em;color:var(--ink);margin:0;}
.t-h2{font-size:17px;line-height:1.35;font-weight:650;letter-spacing:-.01em;color:var(--ink);margin:0;}
.t-body{font-size:15px;line-height:1.6;color:var(--ink-2);margin:0;}
.t-sub{font-size:15px;line-height:1.6;color:var(--muted);margin:0;}
.t-cap{font-size:12.5px;line-height:1.5;color:var(--faint);margin:0;}
.t-eyebrow{font-size:11.5px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--brand);margin:0;}

/* ---------- section heading ---------- */
.sec{display:flex;align-items:baseline;gap:12px;margin:6px 0 14px 0;}
.sec .bar{width:3px;height:17px;border-radius:2px;background:var(--brand);flex:0 0 auto;position:relative;top:2px;}

/* ---------- hero ---------- */
.hero{text-align:center;padding:24px 0 8px 0;}
.hero .mark{
  width:62px;height:62px;border-radius:18px;margin:0 auto 18px auto;
  background:linear-gradient(145deg,#2563EB,#1E40AF);
  display:flex;align-items:center;justify-content:center;font-size:29px;
  box-shadow:0 10px 24px rgba(37,99,235,.30);
}
.hero .t-display{margin-bottom:8px;}
.hero .lede{font-size:17px;line-height:1.55;color:var(--muted);max-width:520px;margin:0 auto;}
.hero .pill{
  display:inline-flex;align-items:center;gap:7px;margin-bottom:20px;
  background:var(--brand-soft);color:var(--brand-strong);
  border:1px solid rgba(37,99,235,.16);
  padding:5px 13px;border-radius:999px;font-size:12.5px;font-weight:600;
}

/* ---------- generic card ---------- */
.card{
  background:var(--surface);border:1px solid var(--line);border-radius:var(--r-lg);
  box-shadow:var(--sh-1);padding:20px 22px;
}

/* ---------- KPI grid ---------- */
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(186px,1fr));gap:14px;margin:2px 0 6px 0;}
.kpi{
  background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:17px 18px 15px 18px;box-shadow:var(--sh-1);
  transition:transform .18s var(--ease), box-shadow .18s var(--ease), border-color .18s var(--ease);
}
.kpi:hover{transform:translateY(-2px);box-shadow:var(--sh-2);border-color:#D7DEEC;}
.kpi .ico{
  width:34px;height:34px;border-radius:9px;display:flex;align-items:center;
  justify-content:center;font-size:16px;margin-bottom:11px;
  background:var(--brand-soft);border:1px solid rgba(37,99,235,.12);
}
.kpi .val{font-size:29px;font-weight:750;letter-spacing:-.02em;color:var(--ink);line-height:1.05;}
.kpi .lab{font-size:12.5px;font-weight:550;color:var(--muted);margin-top:5px;}
.kpi .trend{font-size:11.5px;color:var(--faint);margin-top:7px;}
.kpi.accent{background:linear-gradient(160deg,#F5F8FF,#FFFFFF 62%);border-color:rgba(37,99,235,.22);}
.kpi.accent .val{color:var(--brand-strong);}

/* ---------- insight cards ---------- */
.ins-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;}
.ins{
  background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:15px 16px;box-shadow:var(--sh-1);
  transition:transform .18s var(--ease), box-shadow .18s var(--ease);
}
.ins:hover{transform:translateY(-2px);box-shadow:var(--sh-2);}
.ins .k{font-size:11.5px;font-weight:600;color:var(--muted);display:flex;align-items:center;gap:6px;}
.ins .v{font-size:21px;font-weight:720;letter-spacing:-.015em;color:var(--ink);margin-top:7px;line-height:1.2;}
.ins .n{font-size:11.5px;color:var(--faint);margin-top:4px;}

/* ---------- steps (how it works) ---------- */
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;}
.step{
  background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:20px;box-shadow:var(--sh-1);position:relative;
  transition:transform .18s var(--ease), box-shadow .18s var(--ease);
}
.step:hover{transform:translateY(-2px);box-shadow:var(--sh-2);}
.step .n{
  position:absolute;top:14px;right:16px;font-size:12px;font-weight:750;color:#CBD5E1;
}
.step .ico{font-size:22px;margin-bottom:11px;display:block;}
.step .ttl{font-size:14.5px;font-weight:670;color:var(--ink);}
.step .txt{font-size:13px;line-height:1.55;color:var(--muted);margin-top:5px;}

/* ---------- badges ---------- */
.badge{
  display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:999px;
  font-size:11.5px;font-weight:650;letter-spacing:.01em;white-space:nowrap;
}
.badge .dot{width:6px;height:6px;border-radius:50%;background:currentColor;}
.badge.crit{background:var(--crit-soft);color:var(--crit);border:1px solid rgba(220,38,38,.18);}
.badge.warn{background:var(--warn-soft);color:var(--warn);border:1px solid rgba(180,83,9,.18);}
.badge.info{background:var(--info-soft);color:var(--info);border:1px solid rgba(3,105,161,.16);}
.badge.ok{background:var(--ok-soft);color:var(--ok);border:1px solid rgba(5,150,105,.18);}

/* ---------- empty state ---------- */
.empty{
  text-align:center;padding:52px 24px;background:var(--surface);
  border:1px dashed var(--line);border-radius:var(--r-lg);
}
.empty .ico{
  width:56px;height:56px;border-radius:16px;margin:0 auto 15px auto;
  display:flex;align-items:center;justify-content:center;font-size:25px;
  background:var(--brand-soft);border:1px solid rgba(37,99,235,.12);
}
.empty .ttl{font-size:16.5px;font-weight:680;color:var(--ink);}
.empty .txt{font-size:13.5px;color:var(--muted);margin-top:7px;max-width:420px;
  margin-left:auto;margin-right:auto;line-height:1.6;}

/* ---------- processing checklist ---------- */
.proc{max-width:520px;margin:34px auto;padding:26px 28px;background:var(--surface);
  border:1px solid var(--line);border-radius:var(--r-lg);box-shadow:var(--sh-2);}
.proc .hd{font-size:16px;font-weight:700;color:var(--ink);margin-bottom:3px;}
.proc .sb{font-size:13px;color:var(--muted);margin-bottom:18px;}
.prow{display:flex;align-items:center;gap:11px;padding:8px 0;font-size:14px;
  animation:fadeUp .32s var(--ease) both;}
.prow .mk{width:20px;height:20px;border-radius:50%;display:flex;align-items:center;
  justify-content:center;font-size:11px;font-weight:800;flex:0 0 auto;}
.prow.done .mk{background:var(--ok);color:#fff;}
.prow.done .lb{color:var(--ink-2);}
.prow.now .mk{background:var(--brand-soft);color:var(--brand);border:2px solid var(--brand);
  animation:pulse 1s ease-in-out infinite;}
.prow.now .lb{color:var(--ink);font-weight:600;}
.prow.wait .mk{background:#F1F5F9;color:#CBD5E1;border:1px solid var(--line);}
.prow.wait .lb{color:var(--faint);}
@keyframes pulse{0%,100%{box-shadow:0 0 0 0 var(--brand-ring);}50%{box-shadow:0 0 0 6px transparent;}}
@keyframes fadeUp{from{opacity:0;transform:translateY(5px);}to{opacity:1;transform:none;}}

/* ---------- success summary ---------- */
.done-card{
  background:linear-gradient(165deg,#F5F9FF 0%,#FFFFFF 55%);
  border:1px solid rgba(37,99,235,.20);border-radius:var(--r-xl);
  padding:30px 32px;box-shadow:var(--sh-3);animation:fadeUp .4s var(--ease) both;
}
.done-card .tick{
  width:46px;height:46px;border-radius:50%;background:var(--ok-soft);color:var(--ok);
  display:flex;align-items:center;justify-content:center;font-size:22px;
  border:1px solid rgba(5,150,105,.22);margin-bottom:14px;
}
.done-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));
  gap:12px;margin-top:22px;}
.done-cell{background:rgba(255,255,255,.8);border:1px solid var(--line);
  border-radius:var(--r);padding:14px 16px;}
.done-cell .v{font-size:25px;font-weight:750;color:var(--ink);letter-spacing:-.02em;}
.done-cell .l{font-size:12px;color:var(--muted);margin-top:3px;}
.done-cell.hi{background:linear-gradient(150deg,#2563EB,#1E40AF);border-color:transparent;}
.done-cell.hi .v, .done-cell.hi .l{color:#fff;}
.done-cell.hi .l{opacity:.86;}

/* ---------- shift timeline ---------- */
.tl-wrap{margin:6px 0 2px 0;}
.tl-track{position:relative;height:38px;background:var(--line-soft);
  border:1px solid var(--line);border-radius:10px;overflow:hidden;}
.tl-seg{position:absolute;top:5px;bottom:5px;border-radius:7px;
  background:linear-gradient(160deg,#3B82F6,#2563EB);
  box-shadow:0 2px 6px rgba(37,99,235,.28);
  display:flex;align-items:center;justify-content:center;
  color:#fff;font-size:11px;font-weight:650;overflow:hidden;
  transition:filter .18s var(--ease);}
.tl-seg:hover{filter:brightness(1.08);}
.tl-ends{display:flex;justify-content:space-between;margin-top:7px;
  font-size:11.5px;color:var(--muted);}
.tl-legend{display:flex;gap:16px;margin-top:11px;font-size:11.5px;color:var(--muted);
  flex-wrap:wrap;}
.tl-legend .li{display:flex;align-items:center;gap:6px;}
.tl-sw{width:11px;height:11px;border-radius:3px;}

/* ---------- fact rows (row details) ---------- */
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;}
.fact{background:var(--canvas);border:1px solid var(--line);border-radius:var(--r-sm);
  padding:12px 14px;}
.fact .l{font-size:11.5px;color:var(--muted);display:flex;align-items:center;gap:5px;}
.fact .v{font-size:17px;font-weight:700;color:var(--ink);margin-top:4px;letter-spacing:-.01em;}
.fact.hi{background:var(--brand-soft);border-color:rgba(37,99,235,.20);}
.fact.hi .v{color:var(--brand-strong);}

.reason{background:var(--warn-soft);border:1px solid rgba(180,83,9,.18);
  border-radius:var(--r-sm);padding:13px 15px;font-size:13.5px;line-height:1.6;
  color:#78350F;}

/* ---------- export sheet cards ---------- */
.sheets{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:13px;}
.sheet{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:17px 18px;box-shadow:var(--sh-1);transition:transform .18s var(--ease),box-shadow .18s var(--ease);}
.sheet:hover{transform:translateY(-2px);box-shadow:var(--sh-2);}
.sheet .tag{font-size:10.5px;font-weight:750;letter-spacing:.07em;color:var(--brand);
  text-transform:uppercase;}
.sheet .ttl{font-size:14.5px;font-weight:670;color:var(--ink);margin-top:6px;}
.sheet .txt{font-size:12.5px;line-height:1.6;color:var(--muted);margin-top:6px;}

/* ================= Streamlit widget restyling ================= */

/* File uploader -> big friendly dropzone */
[data-testid="stFileUploaderDropzone"]{
  background:var(--surface);
  border:2px dashed #C7D3E8;
  border-radius:var(--r-xl);
  min-height:200px;
  padding:34px 26px;
  display:flex;flex-direction:column;align-items:center;justify-content:center;
  text-align:center;gap:6px;
  box-shadow:var(--sh-1);
  transition:border-color .2s var(--ease),background .2s var(--ease),box-shadow .2s var(--ease),transform .2s var(--ease);
}
[data-testid="stFileUploaderDropzone"]:hover{
  border-color:var(--brand);background:#FBFCFF;
  box-shadow:0 10px 30px rgba(37,99,235,.10);transform:translateY(-1px);
}
[data-testid="stFileUploaderDropzone"]::before{
  content:"📄"; font-size:34px; line-height:1; margin-bottom:6px;
}
[data-testid="stFileUploaderDropzoneInstructions"]{
  color:var(--ink) !important;font-weight:600;font-size:15.5px;align-items:center;
}
[data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stFileUploaderDropzoneInstructions"] small{
  color:var(--muted) !important;font-weight:450;font-size:12.5px;
}
[data-testid="stFileUploaderDropzone"] button{
  border-radius:10px !important;border:1px solid var(--line) !important;
  background:var(--surface) !important;color:var(--ink) !important;font-weight:600 !important;
  padding:.5rem 1.15rem !important;margin-top:8px !important;
  transition:all .18s var(--ease) !important;
}
[data-testid="stFileUploaderDropzone"] button:hover{
  border-color:var(--brand) !important;color:var(--brand) !important;background:var(--brand-soft) !important;
}
[data-testid="stFileUploader"] label{display:none !important;}
[data-testid="stFileUploaderFile"]{font-size:13px;}

/* Buttons - both the wrapper and the button default to fit-content */
[data-testid="stButton"], [data-testid="stDownloadButton"]{width:100% !important;}
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-secondaryFormSubmit"]{width:100% !important;}
.stButton > button{
  border-radius:11px;font-weight:600;font-size:14.5px;padding:.62rem 1.25rem;
  border:1px solid var(--line);background:var(--surface);color:var(--ink-2);
  box-shadow:var(--sh-1);transition:all .18s var(--ease);width:100%;
}
.stButton > button:hover{
  border-color:var(--brand);color:var(--brand-strong);background:var(--brand-soft);
  transform:translateY(-1px);box-shadow:var(--sh-2);
}
.stButton > button:focus:not(:active){border-color:var(--brand);color:var(--brand-strong);}
.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"]{
  background:linear-gradient(150deg,#2563EB,#1D4ED8);border-color:transparent;color:#fff;
  box-shadow:0 6px 18px rgba(37,99,235,.28);
}
.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover{
  background:linear-gradient(150deg,#1D4ED8,#1E3A8A);color:#fff;
  box-shadow:0 10px 26px rgba(37,99,235,.34);transform:translateY(-1px);
}

/* Download button */
[data-testid="stDownloadButton"] > button{
  background:linear-gradient(150deg,#2563EB,#1D4ED8);color:#fff;border:none;
  border-radius:11px;font-weight:650;font-size:14.5px;padding:.7rem 1.4rem;
  box-shadow:0 6px 18px rgba(37,99,235,.28);transition:all .18s var(--ease);width:100%;
}
[data-testid="stDownloadButton"] > button:hover{
  transform:translateY(-1px);box-shadow:0 10px 26px rgba(37,99,235,.34);color:#fff;
}

/* Expander -> settings card */
[data-testid="stExpander"]{
  border:1px solid var(--line);border-radius:var(--r);background:var(--surface);
  box-shadow:var(--sh-1);overflow:hidden;
}
[data-testid="stExpander"] summary{
  font-weight:640;font-size:14.5px;color:var(--ink-2);padding:14px 18px;
  transition:background .18s var(--ease);
}
[data-testid="stExpander"] summary:hover{background:var(--brand-soft);color:var(--brand-strong);}
[data-testid="stExpander"] [data-testid="stExpanderDetails"]{padding:4px 18px 18px 18px;}

/* Tabs -> segmented control (Streamlit 1.60 uses [role=tablist] / [data-testid=stTab]) */
.stTabs [role="tablist"]{
  gap:4px;background:#EEF2F8;padding:5px;border-radius:13px;
  border:1px solid var(--line) !important;
  display:inline-flex;flex-wrap:wrap;
}
.stTabs [role="tablist"]::after, .stTabs [role="tablist"]::before{display:none !important;}
.stTabs [class*="tab-highlight"], .stTabs [class*="tab-border"]{display:none !important;}
[data-testid="stTab"]{
  height:38px;border-radius:9px;padding:0 15px;font-size:13.5px;font-weight:600;
  color:var(--muted);background:transparent;transition:all .18s var(--ease);
  border:none !important;
}
[data-testid="stTab"]:hover{color:var(--brand-strong);background:rgba(255,255,255,.7);}
[data-testid="stTab"][aria-selected="true"]{
  background:var(--surface) !important;color:var(--brand-strong) !important;
  box-shadow:var(--sh-1);
}
[data-testid="stTab"] p{font-weight:600 !important;font-size:13.5px !important;}
.stTabs [role="tabpanel"]{padding-top:20px;}

/* Inputs */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input{
  border-radius:10px;border:1px solid var(--line);font-size:14px;padding:.5rem .75rem;
  background:var(--surface);transition:border-color .18s var(--ease),box-shadow .18s var(--ease);
}
[data-testid="stTextInput"] input:focus, [data-testid="stNumberInput"] input:focus{
  border-color:var(--brand);box-shadow:0 0 0 3px var(--brand-ring);
}
[data-baseweb="select"] > div{
  border-radius:10px !important;border-color:var(--line) !important;font-size:14px;
  background:var(--surface) !important;
}
[data-baseweb="select"] > div:hover{border-color:var(--brand) !important;}
[data-testid="stWidgetLabel"] label, [data-testid="stWidgetLabel"] p{
  font-size:12.5px !important;font-weight:600 !important;color:var(--muted) !important;
}

/* Radio -> segmented control */
[data-testid="stRadio"] [role="radiogroup"]{
  gap:5px;background:#EEF2F8;padding:4px;border-radius:11px;
  border:1px solid var(--line);display:inline-flex;flex-wrap:wrap;
}
[data-testid="stRadio"] [role="radiogroup"] label{
  border-radius:8px;padding:6px 13px;font-size:13px;font-weight:600;color:var(--muted);
  transition:all .16s var(--ease);margin:0;cursor:pointer;
}
[data-testid="stRadio"] [role="radiogroup"] label:hover{background:rgba(255,255,255,.75);color:var(--brand-strong);}
[data-testid="stRadio"] [role="radiogroup"] label[data-checked="true"],
[data-testid="stRadio"] [role="radiogroup"] label:has(input:checked){
  background:var(--surface);color:var(--brand-strong);box-shadow:var(--sh-1);
}
[data-testid="stRadio"] [role="radiogroup"] label > div:first-child{display:none;}

/* Dataframe */
[data-testid="stDataFrame"]{
  border:1px solid var(--line);border-radius:var(--r);overflow:hidden;box-shadow:var(--sh-1);
  background:var(--surface);
}
[data-testid="stDataFrame"] [role="columnheader"]{
  background:#F8FAFD !important;font-weight:650 !important;font-size:12.5px !important;
  color:var(--ink-2) !important;letter-spacing:.01em;
}
[data-testid="stDataFrame"] [role="gridcell"]{font-size:13px;}

/* Alerts */
[data-testid="stAlert"]{border-radius:var(--r);border:1px solid var(--line);
  box-shadow:var(--sh-1);font-size:13.5px;}

/* Dividers + misc */
hr, [data-testid="stDivider"]{border-color:var(--line) !important;}
[data-testid="stSpinner"]{visibility:hidden;height:0;}

/* Vertical rhythm */
[data-testid="stVerticalBlock"]{gap:.85rem;}

/* Responsive: let Streamlit columns wrap instead of crushing */
@media (max-width:900px){
  [data-testid="stHorizontalBlock"]{flex-wrap:wrap !important;}
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]{
    min-width:100% !important;flex:1 1 100% !important;
  }
  .t-display{font-size:29px;}
  .hero .lede{font-size:15.5px;}
  [data-testid="stFileUploaderDropzone"]{min-height:168px;padding:26px 18px;}
  .stTabs [data-baseweb="tab-list"]{overflow-x:auto;}
  .stTabs [data-baseweb="tab"]{padding:0 11px;font-size:12.5px;}
}
@media (max-width:520px){
  .t-display{font-size:25px;}
  .kpi .val{font-size:25px;}
  .done-card{padding:22px 18px;}
}
</style>
"""


def _flag_css() -> str:
    """Render the bundled SVG flag assets into the Work Location selector.

    Real SVGs are used instead of emoji flags because Windows does not render
    regional-indicator characters at all - it falls back to the two-letter
    code ("us", "gb"). Each file is inlined as a data URI so the page stays
    self-contained, and positioned via ::before on the nth radio option.
    """
    import base64
    from pathlib import Path

    order = ["us.svg", "il.svg", "au.svg", "gb.svg"]   # selector order
    flags_dir = Path(__file__).parent / "assets" / "flags"
    out = [
        # Reserve room and vertically centre the label text for every option.
        '[class*="st-key-loc_pick"] [role="radiogroup"] label{'
        'display:inline-flex;align-items:center;gap:8px;}'
    ]
    for i, fname in enumerate(order, start=1):
        f = flags_dir / fname
        if not f.exists():
            continue
        b64 = base64.b64encode(f.read_bytes()).decode("ascii")
        out.append(
            f'[class*="st-key-loc_pick"] [role="radiogroup"] '
            f'label:nth-of-type({i})::before{{'
            f'content:"";width:22px;height:15px;flex:0 0 auto;'
            f'border-radius:2px;border:1px solid rgba(15,23,42,.14);'
            f'background-image:url("data:image/svg+xml;base64,{b64}");'
            f'background-size:cover;background-position:center;}}'
        )
    # The Custom Rule option is not a country - give it a gear glyph instead.
    out.append(
        '[class*="st-key-loc_pick"] [role="radiogroup"] label:nth-of-type(5)::before{'
        'content:"\\2699";width:22px;height:15px;flex:0 0 auto;display:flex;'
        'align-items:center;justify-content:center;font-size:14px;color:#64748B;}'
    )
    return "<style>" + "".join(out) + "</style>"


def inject() -> None:
    """Inject the design system. Called once, at the top of app.py."""
    import streamlit as st
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(_flag_css(), unsafe_allow_html=True)


# --------------------------------------------------------------------------
# HTML builders - pure string helpers over already-computed values
# --------------------------------------------------------------------------
def section(title: str, sub: str = "") -> str:
    tail = f"<span class='t-sub' style='font-size:13px'>{escape(sub)}</span>" if sub else ""
    return (
        f"<div class='sec'><span class='bar'></span>"
        f"<span class='t-h1' style='font-size:19px'>{escape(title)}</span>{tail}</div>"
    )


def kpi_grid(cards: list[dict]) -> str:
    out = []
    for c in cards:
        trend = f"<div class='trend'>{escape(str(c.get('trend', '')))}</div>" if c.get("trend") else ""
        cls = "kpi accent" if c.get("accent") else "kpi"
        out.append(
            f"<div class='{cls}'><div class='ico'>{c['icon']}</div>"
            f"<div class='val'>{escape(str(c['value']))}</div>"
            f"<div class='lab'>{escape(str(c['label']))}</div>{trend}</div>"
        )
    return f"<div class='kpi-grid'>{''.join(out)}</div>"


def insight_grid(cards: list[dict]) -> str:
    out = []
    for c in cards:
        note = f"<div class='n'>{escape(str(c.get('note', '')))}</div>" if c.get("note") else ""
        out.append(
            f"<div class='ins'><div class='k'>{c.get('icon','')} {escape(str(c['label']))}</div>"
            f"<div class='v'>{escape(str(c['value']))}</div>{note}</div>"
        )
    return f"<div class='ins-grid'>{''.join(out)}</div>"


def steps_grid(items: list[dict]) -> str:
    out = []
    for i, s in enumerate(items, start=1):
        out.append(
            f"<div class='step'><span class='n'>0{i}</span>"
            f"<span class='ico'>{s['icon']}</span>"
            f"<div class='ttl'>{escape(s['title'])}</div>"
            f"<div class='txt'>{escape(s['text'])}</div></div>"
        )
    return f"<div class='steps'>{''.join(out)}</div>"


def badge(kind: str, text: str) -> str:
    return f"<span class='badge {kind}'><span class='dot'></span>{escape(text)}</span>"


def empty_state(icon: str, title: str, text: str) -> str:
    return (
        f"<div class='empty'><div class='ico'>{icon}</div>"
        f"<div class='ttl'>{escape(title)}</div>"
        f"<div class='txt'>{escape(text)}</div></div>"
    )


def checklist(steps: list[str], done_upto: int) -> str:
    """Processing checklist. done_upto = number of completed steps."""
    rows = []
    for i, s in enumerate(steps):
        if i < done_upto:
            state, mark = "done", "✓"
        elif i == done_upto:
            state, mark = "now", "•"
        else:
            state, mark = "wait", ""
        rows.append(
            f"<div class='prow {state}'><span class='mk'>{mark}</span>"
            f"<span class='lb'>{escape(s)}</span></div>"
        )
    return (
        "<div class='proc'><div class='hd'>Analyzing timesheet</div>"
        "<div class='sb'>Running the payroll audit pipeline on your file.</div>"
        f"{''.join(rows)}</div>"
    )


def timeline(segments: list[dict], start_label: str, end_label: str) -> str:
    """
    segments: [{'left': %, 'width': %, 'label': str, 'title': str}]
    Positions are computed by the caller from real clock times.
    """
    segs = "".join(
        f"<div class='tl-seg' style='left:{s['left']:.4f}%;width:{s['width']:.4f}%' "
        f"title='{escape(s['title'])}'>{escape(s['label'])}</div>"
        for s in segments
    )
    return (
        f"<div class='tl-wrap'><div class='tl-track'>{segs}</div>"
        f"<div class='tl-ends'><span>{escape(start_label)}</span>"
        f"<span>{escape(end_label)}</span></div>"
        "<div class='tl-legend'>"
        "<span class='li'><span class='tl-sw' style='background:linear-gradient(160deg,#3B82F6,#2563EB)'></span>Clocked shift</span>"
        "<span class='li'><span class='tl-sw' style='background:#F1F5F9;border:1px solid #E6EAF2'></span>Unpaid gap (still counts toward span)</span>"
        "</div></div>"
    )


def facts(items: list[dict]) -> str:
    out = []
    for f in items:
        cls = "fact hi" if f.get("hi") else "fact"
        out.append(
            f"<div class='{cls}'><div class='l'>{f.get('icon','')} {escape(str(f['label']))}</div>"
            f"<div class='v'>{escape(str(f['value']))}</div></div>"
        )
    return f"<div class='facts'>{''.join(out)}</div>"


def sheet_cards(items: list[dict]) -> str:
    out = []
    for i, s in enumerate(items, start=1):
        out.append(
            f"<div class='sheet'><div class='tag'>Sheet {i}</div>"
            f"<div class='ttl'>{escape(s['title'])}</div>"
            f"<div class='txt'>{escape(s['text'])}</div></div>"
        )
    return f"<div class='sheets'>{''.join(out)}</div>"
