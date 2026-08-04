"""
Uploads a representative subset of the QA fixtures through the REAL running
Streamlit app in a real browser (not the pipeline functions directly), and
reads the KPI numbers off the rendered page. Covers the highest-risk
categories: baseline, overnight, PTO (the relabeled status), duplicate
names (manual review), header-only (crash risk), CSV, the fixed date-format
bug, a large export, and unicode/special-character names.
"""
import os
import sys
from playwright.sync_api import sync_playwright, expect

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "http://localhost:8501"

CASES = [
    "01_standard_one_employee_one_shift.xlsx",
    "03_overnight_shifts.xlsx",
    "04_pto_sick_vacation.xlsx",
    "08_duplicate_full_names.xlsx",
    "11_header_only.xlsx",
    "12_csv_export.csv",
    "16_text_formatted_datetime.xlsx",
    "17_large_monthly_export.xlsx",
    "19_non_english_names.xlsx",
    "20_special_characters.xlsx",
]


def kpi(pg, label):
    try:
        card = pg.get_by_text(label, exact=True).first
        card.wait_for(state="visible", timeout=5000)
        val = card.locator("xpath=preceding-sibling::div[contains(@class,'v')]").first
        return val.inner_text().strip()
    except Exception:
        return None


def run_one(pw, fname):
    path = os.path.join(HERE, fname)
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1600, "height": 1000})
    result = {"fixture": fname}
    try:
        pg.goto(URL, wait_until="networkidle", timeout=60000)
        pg.wait_for_selector("text=Try Sample Data", timeout=60000)
        pg.set_input_files('input[type="file"]', path)
        pg.wait_for_timeout(800)

        body_before = pg.inner_text("body")
        if "This file" in body_before and ("missing" in body_before.lower() or "could not" in body_before.lower()):
            result["ui_error_shown"] = True
            result["ui_error_text"] = [l for l in body_before.splitlines() if "This file" in l][:1]
            b.close()
            return result

        pg.wait_for_selector("text=Analysis completed", timeout=60000)
        pg.wait_for_timeout(500)
        body = pg.inner_text("body")
        # crash guard: Streamlit renders "Traceback" for an unhandled exception
        result["crashed"] = "Traceback" in body
        result["view_results_present"] = "View Results" in body

        pg.get_by_role("button", name="View Results  →").click()
        pg.wait_for_timeout(1200)
        body2 = pg.inner_text("body")
        result["crashed_after_dashboard"] = "Traceback" in body2

        for label in ["Employees Analyzed", "Workdays Analyzed", "Eligible Workdays",
                      "Estimated Payroll Impact", "Manual Reviews"]:
            result[label] = kpi(pg, label)

        # Export tab -> real download through the UI
        pg.get_by_role("tab", name="Export", exact=True).click()
        pg.wait_for_timeout(1000)
        dl_btn = pg.locator('[data-testid="stDownloadButton"] button').first
        dl_btn.wait_for(state="visible", timeout=15000)
        with pg.expect_download(timeout=30000) as dl:
            dl_btn.click()
        out_path = os.path.join(HERE, f"ui_download_{fname}.xlsx")
        dl.value.save_as(out_path)
        result["ui_export_ok"] = os.path.getsize(out_path) > 2000
        result["ui_export_bytes"] = os.path.getsize(out_path)

    except Exception as e:
        result["exception"] = str(e)[:300]
    finally:
        b.close()
    return result


def main():
    with sync_playwright() as pw:
        for fname in CASES:
            r = run_one(pw, fname)
            print(r)


if __name__ == "__main__":
    main()
