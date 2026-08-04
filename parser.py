"""
parser.py
---------
Reads a Connecteam "Timesheet Overview" export (.xlsx or .csv) and
normalizes it into a clean, typed DataFrame of individual shift rows, while
also keeping the untouched original rows available (needed to build the
"Original Timesheet" export sheet, which must reproduce every original
column).

This module does I/O and column-mapping only. All spread-of-hours business
logic lives in logic.py, kept separate on purpose so the calculation can be
unit-tested without touching a file on disk.

Schema note: column names below were verified against a real Connecteam
"Timeclock Timesheet Overview" export. A small set of aliases is kept for
each field in case Connecteam renames a column in a future export version
(e.g. locale differences, "Hourly rate (USD)" vs "Hourly rate"), so the
parser degrades gracefully instead of hard-failing on a rename.
"""
from __future__ import annotations

import os

import pandas as pd

# Canonical field -> list of column names we accept, in priority order.
# The exact real headers are listed first; fallbacks follow.
COLUMN_ALIASES: dict[str, list[str]] = {
    "first_name": ["First name", "First Name"],
    "last_name": ["Last name", "Last Name"],
    "type": ["Type"],
    "start_date": ["Start Date"],
    "in_time": ["In"],
    "end_date": ["End Date"],
    "out_time": ["Out"],
    "hourly_rate": ["Hourly rate (USD)", "Hourly rate"],
    "job_code": ["Job code", "Job Code"],
}

REQUIRED_FIELDS = ["first_name", "last_name", "start_date", "in_time", "end_date", "out_time"]

SUPPORTED_EXTENSIONS = (".xlsx", ".csv")


class TimesheetFormatError(ValueError):
    """Raised when the uploaded file is missing columns we can't work with, is
    empty, uses an unsupported format, or otherwise can't be parsed."""


def _resolve_columns(columns: list[str]) -> dict[str, str]:
    """Map canonical field names to the actual column name present in the file."""
    resolved: dict[str, str] = {}
    normalized = {str(c).strip().lower(): c for c in columns}
    for field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            key = alias.strip().lower()
            if key in normalized:
                resolved[field] = normalized[key]
                break
    return resolved


def _get_filename(file) -> str:
    """Best-effort filename for extension sniffing, works for both a path
    string and a Streamlit UploadedFile (which exposes .name)."""
    if hasattr(file, "name"):
        return str(file.name)
    return str(file)


def _read_any(file) -> pd.DataFrame:
    """Read either .xlsx or .csv into a raw string-typed DataFrame."""
    name = _get_filename(file)
    ext = os.path.splitext(name)[1].lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise TimesheetFormatError(
            f"Unsupported file type '{ext or 'unknown'}'. Please upload a "
            f".xlsx or .csv Connecteam Timesheet Overview export."
        )

    try:
        if ext == ".csv":
            # Reset a stream-like upload back to the start if needed
            if hasattr(file, "seek"):
                file.seek(0)
            raw = pd.read_csv(file, dtype=str)
        else:
            raw = pd.read_excel(file, sheet_name=0, dtype=str)
    except Exception as e:
        raise TimesheetFormatError(
            f"This file could not be read as a valid {ext} spreadsheet ({e})."
        ) from e

    return raw


def load_with_raw(file) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load a Connecteam timesheet export (path, file-like object, or Streamlit
    UploadedFile; .xlsx or .csv) and return BOTH:
        raw    - the original sheet, columns stripped of whitespace,
                 otherwise completely untouched (same rows, same order, same
                 original column names/values). Used to build the "Original
                 Timesheet" export sheet.
        shifts - the normalized DataFrame (see load_timesheet docstring),
                 with a `source_row` column giving each shift row's index
                 into `raw`, so computed results can be joined back onto
                 original rows for export.

    Raises TimesheetFormatError if:
        - the file extension isn't .xlsx/.csv
        - the file can't be parsed as a spreadsheet at all
        - the file is completely empty (no header row)
        - the file has a header row but is missing required columns
          (this also covers the "header-only, zero data rows" case, which
          is NOT an error - a valid header with zero data rows parses fine
          and simply produces zero results downstream)
    """
    raw = _read_any(file)

    if raw.shape[1] == 0:
        raise TimesheetFormatError(
            "This file appears to be empty - no columns were found. "
            "Expected a Connecteam Timesheet Overview export."
        )

    raw.columns = [str(c).strip() for c in raw.columns]
    raw = raw.reset_index(drop=True)

    colmap = _resolve_columns(list(raw.columns))
    missing = [f for f in REQUIRED_FIELDS if f not in colmap]
    if missing:
        raise TimesheetFormatError(
            "This file is missing required column(s): "
            + ", ".join(missing)
            + ". Expected a Connecteam Timesheet Overview export."
        )

    df = pd.DataFrame()
    df["source_row"] = raw.index
    df["first_name"] = raw[colmap["first_name"]].fillna("").str.strip()
    df["last_name"] = raw[colmap["last_name"]].fillna("").str.strip()
    df["employee"] = (df["first_name"] + " " + df["last_name"]).str.strip()
    df["type"] = raw[colmap["type"]].fillna("").str.strip() if "type" in colmap else ""

    df["hourly_rate"] = (
        pd.to_numeric(raw[colmap["hourly_rate"]], errors="coerce")
        if "hourly_rate" in colmap else pd.NA
    )
    df["job_code"] = raw[colmap["job_code"]].fillna("") if "job_code" in colmap else ""

    # Parse Start Date / End Date as dates. format="mixed" is required here:
    # without it, pandas infers ONE format from the column's early values and
    # applies it to every row, so a file with more than one valid date
    # format (e.g. "2026-09-22" on one row, "September 23, 2026" on another -
    # both real Connecteam-exportable formats) silently turns the later rows
    # into NaT instead of parsing them. _combine_date_time and _time_of_day
    # below already pass format="mixed" for the same reason; this call site
    # was missed, found via QA fixture 16_text_formatted_datetime.
    start_date_raw = raw[colmap["start_date"]]
    end_date_raw = raw[colmap["end_date"]]
    start_dt = pd.to_datetime(start_date_raw, errors="coerce", format="mixed")
    end_dt = pd.to_datetime(end_date_raw, errors="coerce", format="mixed")
    df["start_date"] = start_dt.dt.date
    df["end_date"] = end_dt.dt.date

    # Parse In/Out as times, then combine with their respective dates.
    # Connecteam exports "In"/"Out" as time-of-day strings (e.g. "9:00 AM").
    in_time_raw = raw[colmap["in_time"]]
    out_time_raw = raw[colmap["out_time"]]

    df["in_dt"] = _combine_date_time(df["start_date"], in_time_raw)
    df["out_dt"] = _combine_date_time(df["end_date"], out_time_raw)

    # A row has usable clock data only if both timestamps parsed successfully.
    df["has_clock_times"] = df["in_dt"].notna() & df["out_dt"].notna()

    # ---- overnight / ambiguity flags -------------------------------------
    # These are DERIVED from the source's own dates. Nothing here infers or
    # rolls a date forward: an overnight shift is recognised only because the
    # export gave an End Date later than the Start Date.
    df["overnight"] = df["has_clock_times"] & (
        df["out_dt"].dt.normalize() > df["in_dt"].dt.normalize()
    )

    # End Date is missing AND the clock-out time-of-day precedes the clock-in.
    # This *looks* like an overnight shift but the source never says so, so it
    # is surfaced for manual review rather than silently rolled to the next day.
    in_tod = _time_of_day(in_time_raw)
    out_tod = _time_of_day(out_time_raw)
    df["ambiguous_overnight"] = (
        end_dt.isna() & in_tod.notna() & out_tod.notna() & (out_tod < in_tod)
    )

    # The source contradicts itself: the shift ends on a date before it starts.
    df["invalid_date_range"] = start_dt.notna() & end_dt.notna() & (end_dt < start_dt)

    # Drop rows with no employee name at all (e.g. trailing fully-blank rows
    # some exports include) from the shifts frame used for calculation, but
    # `source_row` still lets those original rows be found in `raw` if needed.
    df = df[df["employee"].str.len() > 0].reset_index(drop=True)

    return raw, df


def load_timesheet(file) -> pd.DataFrame:
    """
    Convenience wrapper for callers (and tests) that only need the
    normalized shifts DataFrame, not the raw original sheet.

    Output columns:
        source_row (int, index into the original file's rows),
        first_name, last_name, employee, type,
        start_date (date), in_dt (datetime or NaT),
        end_date (date), out_dt (datetime or NaT),
        hourly_rate, job_code, has_clock_times (bool)
    """
    _, shifts = load_with_raw(file)
    return shifts


def _time_of_day(time_series: pd.Series) -> pd.Series:
    """Parse a clock-time column on its own (no date), used only to compare
    In vs Out as times-of-day when the source gives no End Date. All values
    land on the same arbitrary default date, so the comparison is purely
    time-of-day. Blank -> NaT."""
    s = time_series.fillna("").astype(str).str.strip()
    blank = s.eq("") | s.str.lower().eq("nat")
    parsed = pd.to_datetime(s, errors="coerce", format="mixed")
    return parsed.mask(blank)


def _combine_date_time(date_series: pd.Series, time_series: pd.Series) -> pd.Series:
    """
    Combine a date column with a time-of-day column into full datetimes.
    Handles blanks/unparseable values gracefully by returning NaT for that row,
    rather than raising - a single bad row (e.g. a PTO row with no clock time)
    should not break the whole file.

    Important: a blank time string must NOT silently parse as midnight (which
    is what `pd.to_datetime("2026-07-14 ")` would otherwise produce) - a blank
    time means "no clock event", which must surface as NaT / has_clock_times=False,
    not as a fabricated 00:00 timestamp.
    """
    time_str = time_series.fillna("").astype(str).str.strip()
    date_str = date_series.astype(str)
    blank_time = time_str.eq("") | time_str.str.lower().eq("nat")
    combined = date_str + " " + time_str
    parsed = pd.to_datetime(combined, errors="coerce", format="mixed")
    parsed = parsed.mask(blank_time)
    return parsed
