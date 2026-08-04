# QA pass — realistic Connecteam export variants

Scope: prove the parser, analysis, UI, and Excel export are robust across
realistic Connecteam file variants, not just the one synthetic demo fixture.
No new product features were added.

Tooling (all under `tests/qa_fixtures/`, kept as permanent regression tooling):
- `generate_qa_fixtures.py` — builds all 20 fixtures from the real column schema
- `run_qa_matrix.py` — drives every fixture through `parser → logic → export` directly and reports counts, Excel structure, and premium-double-count checks
- `ui_spot_check.py` — drives a representative subset through the **real running Streamlit app** in a real browser (upload → KPIs → Export tab → real download)

## Bugs found and fixed

### 1. `parser.py` — mixed date-text formats in one column silently dropped rows

**Root cause:** `pd.to_datetime(start_date_raw, errors="coerce")` was called
**without** `format="mixed"`. Pandas infers a single date format from a
column's early values and applies it to every row; a file mixing
`"2026-09-22"` (ISO) with `"September 23, 2026"` (long-form) — both things a
real Connecteam export or a manually-edited copy can contain — parsed the
first format fine and silently turned the second into `NaT`. The row then
vanished from analysis with no error surfaced anywhere. Two other call
sites in the same file (`_combine_date_time`, `_time_of_day`) already used
`format="mixed"` for exactly this reason; this one call site was missed.

**Fix:** added `format="mixed"` to both the `start_dt` and `end_dt` calls.

**Regression test:** `tests/test_parser.py::test_mixed_date_text_formats_in_one_column` (4 checks) — a two-row file mixing both formats; asserts both rows parse and the long-form date value is correct.

### 2. `export.py` — PTO/Sick/Vacation rows labeled identically to a real data error

**Root cause:** `_validation_status()` labeled **every** row with no clock
times as `"Missing Clock Time"`, regardless of whether the row had a `Type`
(PTO/Sick/Vacation — no clock event *by design*) or a blank `Type` (a
genuine data problem). `logic.classify_issues()` already draws this exact
distinction and does not flag Type-tagged rows as issues — the export
column contradicted the app's own Data Issues view, so a payroll reviewer
opening the workbook would see "Missing Clock Time" on a correct PTO row
and could waste time chasing a non-existent problem.

**Fix:** rows with a non-blank `Type` now get `"Time Off / No Clock Event
(<Type>)"`; a genuinely blank-Type missing-clock-time row still gets
`"Missing Clock Time"`.

**Regression test:** `tests/test_export.py::test_pto_row_status_distinct_from_missing_clock_time` (3 checks) — one PTO row, one genuine missing-clock-time row; asserts they get different, correctly-worded statuses.

## QA matrix

All 20 fixtures were run through `parser.load_with_raw → logic.analyze → export.build_excel` directly, and 10 representative fixtures (covering every distinct risk category) were additionally driven through the real running Streamlit app via a real browser — real file upload, real rendered KPIs, real Export-tab download. UI-level numbers matched the pipeline-level numbers exactly in every case tested.

| # | Fixture | Format | Raw rows | Employees | Workdays | Eligible | Manual review | Overnight WDs | Premium | Original rows preserved | Premium double-count check | Result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Standard, one employee one shift | xlsx | 1 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 2 | Multiple employees, split shifts | xlsx | 4 | 2 | 2 | 1 | 0 | 0 | $17.00 | ✅ | ✅ | **PASS** |
| 3 | Overnight shifts | xlsx | 2 | 2 | 2 | 1 | 0 | 2 | $17.00 | ✅ | ✅ | **PASS** |
| 4 | PTO / Sick / Vacation rows | xlsx | 4 | 2 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** (after fix) |
| 5 | Missing Clock In | xlsx | 2 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 6 | Missing Clock Out | xlsx | 2 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 7 | Blank rows (interior) | xlsx | 4 | 2 | 2 | 1 | 0 | 0 | $17.00 | ✅ | ✅ | **PASS** |
| 8 | Duplicate full names (overlap + non-overlap) | xlsx | 4 | 1 | 2 | 1 | 1 | 0 | $17.00 | ✅ | ✅ | **PASS** |
| 9 | Reordered columns | xlsx | 1 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 10 | Additional unknown columns | xlsx | 1 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 11 | Header-only export | xlsx | 0 | 0 | 0 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** (clean empty state in UI, no crash) |
| 12 | CSV export | csv | 1 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 13 | Multiple worksheets (decoy sheet 2) | xlsx | 1 | 1 | 1 | 1 | 0 | 0 | $17.00 | ✅ | ✅ | **PASS** |
| 14 | Different worksheet name | xlsx | 1 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 15 | Excel-native date/time cell types | xlsx | 1 | 1 | 1 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** |
| 16 | Text-formatted date/time (mixed formats) | xlsx | 2 | 2 | 2 | 0 | 0 | 0 | $0.00 | ✅ | ✅ | **PASS** (after fix — was 1 workday, bug #1) |
| 17 | Large monthly export (550 rows, 25 employees) | xlsx | 550 | 25 | 550 | 110 | 0 | 0 | $1,870.00 | ✅ | ✅ | **PASS** |
| 18 | Mixed valid + invalid records | xlsx | 7* | 5 | 2 | 1 | 0 | 0 | $17.00 | ✅ | ✅ | **PASS** |
| 19 | Non-English employee names | xlsx | 5 | 5 | 5 | 1 | 0 | 0 | $17.00 | ✅ | ✅ | **PASS** |
| 20 | Special characters (names/jobs/locations) | xlsx | 3 | 3 | 3 | 1 | 0 | 0 | $17.00 | ✅ | ✅ | **PASS** |

\* Fixture 18 was authored with 8 data rows including one fully-blank trailing row. `pandas.read_excel` silently drops a fully-blank **trailing** row before the file reaches the parser (confirmed: it is a pandas/openpyxl engine behavior, not app code — see Notes). Interior blank rows are preserved exactly, proven by fixture 7. Documented, not a bug.

**No exceptions were raised by any fixture.** No crash, in the pipeline or in the UI, on any of the 20 files.

### Notable per-fixture notes

- **#4 PTO/Sick/Vacation:** 3 no-clock-time rows correctly excluded from span calculation and correctly **not** flagged as data issues (`issue_rows=0`), matching `classify_issues()`'s documented intent. Export label bug fixed (see above).
- **#8 Duplicate names:** the overlapping-shift day is flagged for manual review with a clear reason string; the *non-overlapping* same-name day on a different date is correctly **not** flagged — proves the detector triggers on physical overlap, not merely on the name repeating.
- **#13 Multiple worksheets:** the parser reads `sheet_name=0` positionally; the decoy "Summary Pivot" second sheet is correctly ignored regardless of its content.
- **#14 Different worksheet name:** tab name `"Export_2026_09_20 FINAL v3"` has no effect on parsing — confirms the sheet-name independence.
- **#15 Excel-native date/time cells:** native `datetime.date`/`datetime.time` cell objects (not strings) round-trip correctly through `pd.read_excel(dtype=str)` + `format="mixed"`.
- **#17 Large export:** 550 rows / 25 employees processed with no performance issues observed; exactly `550/5 = 110` eligible days and `110 × $17 = $1,870.00` — confirms no drift at scale.
- **#19 / #20 Unicode & special characters:** Hebrew, Arabic, Cyrillic, Chinese, accented Latin, apostrophes, hyphens, emoji, and curly quotes all verified byte-for-byte intact through the full `parser → logic → export → openpyxl` round trip, including inside the manual-review Review Note text.
- **Premium double-count check:** for every fixture, the sum of the `Premium Amount` column on the "Original Timesheet" sheet (which shows a premium only on each eligible workday's *first* source row) exactly equals `result.total_premium_owed`. Verified programmatically for all 20 fixtures, including the 550-row file.

## Files changed

- `parser.py` — added `format="mixed"` to the Start/End Date parsing (bug #1 fix)
- `export.py` — `_validation_status()` now distinguishes Type-tagged time-off rows from genuine missing-clock-time rows (bug #2 fix)
- `tests/test_parser.py` — added `test_mixed_date_text_formats_in_one_column` (+4 checks)
- `tests/test_export.py` — added `test_pto_row_status_distinct_from_missing_clock_time` (+3 checks)
- `tests/qa_fixtures/` — new: fixture generator, pipeline QA runner, UI spot-check script, and the 20 fixture files themselves (kept as permanent regression fixtures, not one-off scratch files)

No existing test was weakened, skipped, or altered. All existing assertions preserved verbatim.

## Test count

| Suite | Before this pass | After this pass |
|---|---|---|
| test_logic.py | 34 | 34 |
| test_parser.py | 13 | **17** |
| test_export.py | 22 | **25** |
| test_rules.py | 44 | 44 |
| test_overnight.py | 60 | 60 |
| test_jurisdictions.py | 112 | 112 |
| test_app_smoke.py | 16 | 16 |
| **Total** | **301** | **308** |

All 308/308 checks pass.

## Remaining unsupported / untested export variations

Out of scope for this pass, worth flagging for production hardening:

- **`.xls` (legacy binary Excel)** — parser only accepts `.xlsx`/`.csv`; a `.xls` upload gets a clear `TimesheetFormatError`, which is correct behavior, but Connecteam itself does not export `.xls` so this is low risk.
- **Non-UTF-8 CSV encodings** (e.g. Windows-1255 for Hebrew, Windows-1252 for accented Latin) — `pd.read_csv` defaults to UTF-8; a CSV exported by Excel on a non-English Windows locale can be Latin-1/CP1255-encoded and would raise a decode error rather than a friendly `TimesheetFormatError`. Not tested here — CSV fixture used UTF-8 only.
- **Formula-injection-style leading characters in names/notes** (`=`, `+`, `-`, `@` as the first character of a cell) — a known spreadsheet-export risk class (Excel may interpret such a cell as a formula when reopened). Not exercised by this pass; worth a dedicated fixture and an explicit sanitization decision (escape vs. reject vs. accept-as-is) before this tool is used with real, less-trusted payroll data.
- **Extremely large exports** (10,000+ rows) — only tested to 550 rows; no performance/memory ceiling was measured.
- **Concurrent/duplicate `source_row` edge cases from merged cells or multi-header exports** — not represented in any fixture; Connecteam's real export format doesn't use merged cells, so this is speculative risk, not observed risk.
- **Time zone / DST boundary shifts** — all fixtures use naive local times; a shift crossing a DST transition was not tested.

## Recommendation for production hardening

1. **Add explicit CSV encoding detection/fallback** (try UTF-8, fall back to `cp1252`/`latin-1` with a warning) before this tool is used outside a controlled demo context — this is the most likely real-world failure mode given the non-English-names fixture passed only because the CSV path wasn't exercised with non-UTF-8 bytes.
2. **Decide and document a policy for formula-injection-style characters** in exported cells (Excel can auto-execute a leading `=`/`+`/`-`/`@` on reopen) — currently unaddressed.
3. Keep `tests/qa_fixtures/` in the repo and wire `run_qa_matrix.py` into CI as a smoke gate — it catches exactly the class of bug found here (a correct-looking column that silently produces `NaT` for *some* valid inputs) that unit tests against a single synthetic fixture cannot.
4. Consider a soft row-count ceiling (e.g. a warning above ~5,000 rows) if this tool is ever exposed to unattended/scheduled uploads, since no memory/perf ceiling has been established.
