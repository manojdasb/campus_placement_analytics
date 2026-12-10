"""Read cleaned placement records from SQLite for analytics pages."""

from pathlib import Path

import pandas as pd
import streamlit as st

import core.db as db

STUDENT_COLUMNS = (
    "student_id",
    "upload_id",
    "source_id",
    "roll_no",
    "student_name",
    "gender",
    "ssc_p",
    "hsc_p",
    "degree_p",
    "degree_t",
    "mba_p",
    "specialisation",
    "workex",
    "etest_p",
    "cgpa",
    "internships",
    "skills",
    "status",
    "salary",
)

STUDENT_SELECT = """
    SELECT s.student_id, s.upload_id, s.source_id, s.roll_no, s.student_name,
           s.gender, s.ssc_p, s.hsc_p, s.degree_p, s.degree_t, s.mba_p,
           s.specialisation, s.workex, s.etest_p, s.cgpa, s.internships,
           s.skills, p.status, p.salary
    FROM student s
    JOIN placement p ON p.student_id = s.student_id
"""


@st.cache_data(ttl=300, show_spinner=False)
def load_students(database_path: str, upload_id: int) -> pd.DataFrame:
    """Load one upload's cleaned student and placement records."""
    with db.connection(Path(database_path)) as conn:
        rows = conn.execute(
            STUDENT_SELECT + " WHERE s.upload_id = :upload_id ORDER BY s.student_id",
            {"upload_id": upload_id},
        ).fetchall()
    return pd.DataFrame([dict(row) for row in rows], columns=STUDENT_COLUMNS)


def _literal_contains_pattern(term: str) -> str:
    """Build a SQLite LIKE pattern where typed wildcard characters are literal."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@st.cache_data(ttl=60, show_spinner=False)
def search_students(
    database_path: str, upload_id: int, term: str, limit: int = 100
) -> pd.DataFrame:
    """Search a single upload by student name, source ID, or roll number."""
    pattern = _literal_contains_pattern(term.strip())
    with db.connection(Path(database_path)) as conn:
        rows = conn.execute(
            STUDENT_SELECT
            + """
            WHERE s.upload_id = :upload_id
              AND (
                  COALESCE(s.student_name, '') LIKE :pattern ESCAPE '\\'
                  OR COALESCE(s.source_id, '') LIKE :pattern ESCAPE '\\'
                  OR COALESCE(s.roll_no, '') LIKE :pattern ESCAPE '\\'
              )
            ORDER BY lower(COALESCE(s.student_name, '')), s.student_id
            LIMIT :limit
            """,
            {"upload_id": upload_id, "pattern": pattern, "limit": limit},
        ).fetchall()
    return pd.DataFrame([dict(row) for row in rows], columns=STUDENT_COLUMNS)
