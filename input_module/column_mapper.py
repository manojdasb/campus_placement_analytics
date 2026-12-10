"""FR3: identify each column's type and match it to a study factor.

Matching is rule based (no ML): normalised-name lookup in a synonym table, then a
fuzzy name match, then (for the status column only) a look at the values.
"""
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import pandas as pd

# canonical field -> accepted header spellings (written in normalised form: lowercase, a-z0-9 only)
SYNONYMS = {
    "source_id": ["slno", "sno", "srno", "serialno", "serial", "studentid", "id", "studentno"],
    "roll_no": ["rollno", "roll", "rollnumber", "regno", "registrationno", "enrollmentno", "enrolmentno"],
    "student_name": ["studentname", "name", "fullname", "candidatename"],
    "gender": ["gender", "sex"],
    "ssc_p": ["sscp", "sscpercentage", "tenthpercentage", "10thpercentage", "class10", "secondarypercentage"],
    "hsc_p": ["hscp", "hscpercentage", "twelfthpercentage", "12thpercentage", "class12", "highersecondarypercentage"],
    "degree_p": ["degreep", "degreepercentage", "ugpercentage", "graduationpercentage", "ugpercent"],
    "degree_t": ["degreet", "degreetype", "degree", "branch", "department", "stream", "degreefield"],
    "mba_p": ["mbap", "mbapercentage", "pgpercentage", "mbapercent"],
    "specialisation": ["specialisation", "specialization", "mbaspecialisation", "mbaspecialization", "spec"],
    "workex": ["workex", "workexperience", "experience", "priorexperience"],
    "etest_p": ["etestp", "etestpercentage", "employabilitytest", "employabilitytestpercentage",
                "testscore", "aptitudescore", "etest"],
    "cgpa": ["cgpa", "gpa"],
    "internships": ["internships", "internship", "noofinternships", "numberofinternships"],
    "skills": ["skills", "skill", "technicalskills", "skillset"],
    "status": ["status", "placementstatus", "placed", "placement", "placementresult"],
    "salary": ["salary", "package", "ctc", "lpa", "annualsalary", "salarypackage"],
}

NUMERIC_FIELDS = ["ssc_p", "hsc_p", "degree_p", "mba_p", "etest_p", "cgpa", "internships", "salary"]
PERCENT_FIELDS = ["ssc_p", "hsc_p", "degree_p", "mba_p", "etest_p"]
TEXT_INPUT_FIELDS = ["gender", "degree_t", "specialisation", "workex", "skills"]
NUMERIC_INPUT_FIELDS = ["ssc_p", "hsc_p", "degree_p", "mba_p", "etest_p", "cgpa", "internships"]

# Friendly labels for the correction screen (FR4)
FIELD_LABELS = {
    "source_id": "Student ID / serial number",
    "roll_no": "Roll number",
    "student_name": "Student name",
    "gender": "Gender",
    "ssc_p": "10th / SSC percentage",
    "hsc_p": "12th / HSC percentage",
    "degree_p": "Degree percentage (CGPA factor)",
    "degree_t": "Degree field / branch",
    "mba_p": "MBA percentage (CGPA factor)",
    "specialisation": "Specialisation",
    "workex": "Work experience (internship factor)",
    "etest_p": "Employability test % (skills factor)",
    "cgpa": "CGPA (direct column)",
    "internships": "Internships (direct column)",
    "skills": "Skills (direct column)",
    "status": "Placement status  [required]",
    "salary": "Salary",
}

# Status words -> canonical label.  Shared with the cleaner.
PLACED_WORDS = {"placed", "yes", "y", "1", "true", "selected", "hired", "p"}
NOT_PLACED_WORDS = {"notplaced", "unplaced", "no", "n", "0", "false", "notselected", "rejected", "np"}


def norm(text) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


@dataclass
class MappingResult:
    mapping: dict                      # canonical field -> source column (or None)
    method: dict = field(default_factory=dict)   # canonical field -> 'name' | 'similar name' | 'values'
    column_types: dict = field(default_factory=dict)  # source column -> 'numeric' | 'category' | 'text'
    unmatched_columns: list = field(default_factory=list)

    @property
    def missing_fields(self):
        return [f for f, c in self.mapping.items() if c is None]


def detect_columns(df: pd.DataFrame) -> MappingResult:
    """Match file columns to canonical fields and classify every column's type."""
    mapping = {f: None for f in SYNONYMS}
    method = {}
    used = set()
    normed = {c: norm(c) for c in df.columns}

    # pass 1: exact normalised-name match
    for fld, names in SYNONYMS.items():
        for col, n in normed.items():
            if col not in used and n in names:
                mapping[fld], method[fld] = col, "name"
                used.add(col)
                break

    # pass 2: fuzzy name match for what is still open
    for fld, names in SYNONYMS.items():
        if mapping[fld] is not None:
            continue
        best, best_score = None, 0.0
        for col, n in normed.items():
            if col in used or not n:
                continue
            score = max(SequenceMatcher(None, n, s).ratio() for s in names)
            if score > best_score:
                best, best_score = col, score
        if best is not None and best_score >= 0.85:
            mapping[fld], method[fld] = best, "similar name"
            used.add(best)

    # pass 3: status can often be recognised from its values alone
    if mapping["status"] is None:
        for col in df.columns:
            if col in used:
                continue
            vals = {norm(v) for v in df[col].dropna().unique()}
            if len(vals) >= 2 and vals <= (PLACED_WORDS | NOT_PLACED_WORDS) \
                    and vals & PLACED_WORDS and vals & NOT_PLACED_WORDS:
                mapping["status"], method["status"] = col, "values"
                used.add(col)
                break

    types = {c: _column_type(df[c]) for c in df.columns}
    return MappingResult(
        mapping=mapping,
        method=method,
        column_types=types,
        unmatched_columns=[c for c in df.columns if c not in used],
    )


def _column_type(series: pd.Series) -> str:
    s = series.dropna()
    if s.empty:
        return "text"
    numeric = pd.to_numeric(s.astype(str).str.replace(r"[,\s]", "", regex=True), errors="coerce")
    if numeric.notna().mean() >= 0.9:
        return "numeric"
    return "category" if s.nunique() <= max(10, 0.05 * len(s)) else "text"
