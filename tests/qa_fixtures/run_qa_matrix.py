"""
Runs every QA fixture through the REAL pipeline (parser.load_with_raw ->
logic.analyze -> export.build_excel) and prints a machine-readable report:
per fixture, row counts, employee/workday/eligible/manual-review counts,
overnight count, whether the Excel export succeeded, whether original row
count was preserved, whether any premium looks double-counted, and any
exception raised (never allowed to crash the whole run - a crash on one
fixture is itself a finding, not a script failure).

This is the data-gathering step for the QA matrix in the production report;
it does not assert anything itself (test_qa_matrix.py does that).
"""
import glob
import json
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from parser import load_with_raw, TimesheetFormatError
from logic import analyze
from export import build_excel
import openpyxl
import io

HERE = os.path.dirname(os.path.abspath(__file__))


def run_one(path):
    name = os.path.basename(path)
    rec = {"fixture": name, "format": os.path.splitext(name)[1][1:]}
    try:
        raw, shifts = load_with_raw(path)
        rec["raw_rows"] = int(raw.shape[0])
        rec["raw_cols"] = int(raw.shape[1])
        rec["shift_rows"] = int(shifts.shape[0])

        result = analyze(shifts)
        daily = result.daily
        rec["employees"] = int(shifts["employee"].nunique()) if not shifts.empty else 0
        rec["workdays"] = int(len(daily))
        rec["eligible"] = int(daily["flagged"].sum()) if not daily.empty else 0
        rec["manual_review"] = int(result.manual_review.shape[0])
        rec["overnight_workdays"] = int(daily["overnight"].sum()) if not daily.empty else 0
        rec["total_premium"] = float(result.total_premium_owed)
        rec["incomplete_rows"] = int(result.incomplete.shape[0])
        rec["issue_rows"] = int(result.issues.shape[0])

        xbytes = build_excel(raw, shifts, result)
        rec["export_ok"] = True
        rec["export_bytes"] = len(xbytes)

        wb = openpyxl.load_workbook(io.BytesIO(xbytes))
        rec["sheets"] = wb.sheetnames

        ws1 = wb["Original Timesheet"]
        orig_data_rows = ws1.max_row - 1  # minus header
        rec["original_rows_preserved"] = (orig_data_rows == rec["raw_rows"])
        rec["sheet1_data_rows"] = orig_data_rows

        # premium double-count check: sum of "Premium Amount" column on
        # sheet 1 must equal result.total_premium_owed (each eligible
        # workday's premium appears on exactly one original row).
        header = [c.value for c in ws1[1]]
        if "Premium Amount" in header:
            pi = header.index("Premium Amount") + 1
            s1_premium_sum = sum(
                ws1.cell(row=r, column=pi).value or 0
                for r in range(2, ws1.max_row + 1)
                if isinstance(ws1.cell(row=r, column=pi).value, (int, float))
            )
            rec["sheet1_premium_sum"] = round(s1_premium_sum, 2)
            rec["premium_matches"] = abs(s1_premium_sum - rec["total_premium"]) < 0.01
        else:
            rec["sheet1_premium_sum"] = None
            rec["premium_matches"] = None

        ws2 = wb["Eligible Workdays"]
        rec["sheet2_rows"] = ws2.max_row
        ws3 = wb["All Workdays"]
        rec["sheet3_rows"] = ws3.max_row

        rec["error"] = None
        rec["error_type"] = None

    except TimesheetFormatError as e:
        rec["error"] = str(e)
        rec["error_type"] = "TimesheetFormatError (handled)"
    except Exception as e:
        rec["error"] = f"{e}\n{traceback.format_exc()}"
        rec["error_type"] = f"UNHANDLED {type(e).__name__}"

    return rec


def main():
    files = sorted(glob.glob(os.path.join(HERE, "*.xlsx")) +
                   glob.glob(os.path.join(HERE, "*.csv")))
    results = [run_one(f) for f in files]
    out = os.path.join(HERE, "qa_results.json")
    json.dump(results, open(out, "w", encoding="utf-8"), indent=2, default=str)
    print(f"Ran {len(results)} fixtures -> {out}\n")
    for r in results:
        status = "OK" if not r.get("error") else f"ERROR: {r['error_type']}"
        print(f"{r['fixture']:42s} raw={r.get('raw_rows','?'):>4} "
              f"emp={r.get('employees','?'):>3} wd={r.get('workdays','?'):>3} "
              f"elig={r.get('eligible','?'):>3} mrev={r.get('manual_review','?'):>3} "
              f"on={r.get('overnight_workdays','?'):>3} prem={r.get('total_premium','?'):>7} "
              f"origOK={r.get('original_rows_preserved','?'):>5} "
              f"premOK={r.get('premium_matches','?'):>5}  {status}")


if __name__ == "__main__":
    main()
