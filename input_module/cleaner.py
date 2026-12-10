"""FR5: clean the data by the rules in SRS section 4.4 and report every change."""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from core.config import STATUS_NOT_PLACED, STATUS_PLACED, MIN_RECORDS_FOR_MODEL

from .column_mapper import (
    FIELD_LABELS, NOT_PLACED_WORDS, NUMERIC_FIELDS, NUMERIC_INPUT_FIELDS,
    PERCENT_FIELDS, PLACED_WORDS, TEXT_INPUT_FIELDS, norm,
)
from .errors import InputError


@dataclass
class CleanSummary:
    rows_in: int = 0
    rows_out: int = 0
    duplicates_removed: int = 0
    dropped_bad_status: int = 0
    dropped_out_of_range: dict = field(default_factory=dict)   # field -> rows
    imputed: dict = field(default_factory=dict)                # field -> values filled
    salary_cleared_not_placed: int = 0
    placed_without_salary: int = 0
    columns_used: list = field(default_factory=list)
    columns_ignored: list = field(default_factory=list)        # in file, not matched
    fields_absent: list = field(default_factory=list)          # study factors not in file
    notes: list = field(default_factory=list)

    def as_table(self) -> pd.DataFrame:
        """A 'what changed' table for the UI (FR5: show a summary of changes)."""
        rows = [
            ("Rows read from file", self.rows_in),
            ("Duplicate rows removed", self.duplicates_removed),
            ("Rows removed: missing/unknown placement status", self.dropped_bad_status),
        ]
        for f, n in self.dropped_out_of_range.items():
            rows.append((f"Rows removed: {f} outside valid range", n))
        for f, n in self.imputed.items():
            rows.append((f"Missing values filled: {f}", n))
        rows += [
            ("Salary cleared for 'Not Placed' students", self.salary_cleared_not_placed),
            ("Placed students with no salary recorded (left blank)", self.placed_without_salary),
            ("Rows stored", self.rows_out),
        ]
        return pd.DataFrame(rows, columns=["Step", "Count"])


def clean(df: pd.DataFrame, mapping: dict) -> tuple[pd.DataFrame, CleanSummary]:
    """Return (clean DataFrame with canonical column names, summary of changes)."""
    s = CleanSummary(rows_in=len(df))

    # 1. duplicates (on the raw rows, before renaming)
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    s.duplicates_removed = before - len(df)

    # 2. keep only matched columns, under their canonical names
    used = {fld: col for fld, col in mapping.items() if col}
    s.columns_used = list(used.values())
    s.columns_ignored = [c for c in df.columns if c not in used.values()]
    s.fields_absent = [FIELD_LABELS[f] for f in mapping if not mapping[f]
                       if f not in ("source_id", "roll_no", "student_name", "gender", "ssc_p", "hsc_p",
                                    "cgpa", "internships", "skills")]
    d = pd.DataFrame({fld: df[col] for fld, col in used.items()})
    d = d.apply(lambda c: c.map(lambda v: v.strip() if isinstance(v, str) else v))
    d = d.replace({"": np.nan, "nan": np.nan, "NaN": np.nan, "NA": np.nan, "N/A": np.nan, "null": np.nan})

    # 3. placement status -> 'Placed' / 'Not Placed'; rows we cannot read are dropped
    d["status"] = d["status"].map(_status)
    bad = d["status"].isna()
    s.dropped_bad_status = int(bad.sum())
    d = d[~bad].reset_index(drop=True)

    # 4. numbers: strip commas/currency, coerce; text that is not a number becomes missing
    for f in NUMERIC_FIELDS:
        if f in d:
            d[f] = pd.to_numeric(d[f].astype(str).str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")

    # 5. percentages must be 0-100 (CGPA 0-10); rows that break this are rejected
    for f in PERCENT_FIELDS + ["cgpa"]:
        if f in d:
            hi = 10 if f == "cgpa" else 100
            out = d[f].notna() & ((d[f] < 0) | (d[f] > hi))
            if out.any():
                s.dropped_out_of_range[f] = int(out.sum())
                d = d[~out].reset_index(drop=True)

    # 6. tidy text fields
    if "gender" in d:
        d["gender"] = d["gender"].map(_gender)
    if "workex" in d:
        d["workex"] = d["workex"].map(_yes_no)

    # 7. salary only exists for placed students (SRS 2.5, 4.4)
    if "salary" in d:
        d.loc[d["salary"] <= 0, "salary"] = np.nan
        not_placed_with_salary = (d["status"] == STATUS_NOT_PLACED) & d["salary"].notna()
        s.salary_cleared_not_placed = int(not_placed_with_salary.sum())
        d.loc[d["status"] == STATUS_NOT_PLACED, "salary"] = np.nan
        s.placed_without_salary = int(((d["status"] == STATUS_PLACED) & d["salary"].isna()).sum())

    # 8. fill missing inputs: median for numbers, most frequent for text. Never touch IDs, names, status, salary.
    for f in NUMERIC_INPUT_FIELDS:
        if f in d and d[f].isna().any() and d[f].notna().any():
            n = int(d[f].isna().sum())
            d[f] = d[f].fillna(d[f].median())
            s.imputed[f] = n
    for f in TEXT_INPUT_FIELDS:
        if f in d and d[f].isna().any() and d[f].notna().any():
            n = int(d[f].isna().sum())
            d[f] = d[f].fillna(d[f].mode().iloc[0])
            s.imputed[f] = n

    # 9. IDs
    d["source_id"] = _source_ids(d.get("source_id"), len(d))
    for f in ("roll_no", "student_name"):
        if f in d:
            d[f] = d[f].map(lambda v: None if pd.isna(v) else str(v))

    if d.empty:
        raise InputError("No usable rows are left after cleaning. Check the placement status column and the value ranges.")

    s.rows_out = len(d)
    s.notes = _notes(d, s)
    return d, s


# ---------------------------------------------------------------- helpers

def _status(v):
    if pd.isna(v):
        return np.nan
    n = norm(v)
    if n in PLACED_WORDS:
        return STATUS_PLACED
    if n in NOT_PLACED_WORDS:
        return STATUS_NOT_PLACED
    return np.nan


def _gender(v):
    if pd.isna(v):
        return v
    n = norm(v)
    if n in ("m", "male", "man", "boy"):
        return "M"
    if n in ("f", "female", "woman", "girl"):
        return "F"
    return str(v).strip().title()


def _yes_no(v):
    if pd.isna(v):
        return v
    n = norm(v)
    if n in ("yes", "y", "true", "1"):
        return "Yes"
    if n in ("no", "n", "false", "0"):
        return "No"
    return np.nan  # unreadable -> filled with most frequent value later


def _source_ids(col, n):
    if col is None:
        return [str(i) for i in range(1, n + 1)]

    def fmt(v):
        if pd.isna(v):
            return None
        try:
            f = float(v)
            return str(int(f)) if f == int(f) else str(v)
        except (TypeError, ValueError):
            return str(v)

    ids = [fmt(v) for v in col]
    nxt = 1
    taken = {i for i in ids if i}
    for k, v in enumerate(ids):  # fill blanks with unused numbers
        if v is None:
            while str(nxt) in taken:
                nxt += 1
            ids[k] = str(nxt)
            taken.add(str(nxt))
    return ids


def _notes(d, s: CleanSummary) -> list:
    notes = []
    if s.fields_absent:
        notes.append("Not found in the file, so the related KPIs and charts will be skipped: "
                     + ", ".join(s.fields_absent) + ".")
    if len(set(d["source_id"])) < len(d):
        notes.append("Some student IDs in the file repeat. Search by ID may return more than one student.")
    if len(d) < MIN_RECORDS_FOR_MODEL:
        notes.append(f"Only {len(d)} records - the prediction model needs at least {MIN_RECORDS_FOR_MODEL}, so it will not be trained.")
    elif d["status"].nunique() < 2:
        notes.append("Only one placement status is present, so the prediction model cannot be trained.")
    return notes
