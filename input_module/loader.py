"""FR6: store the cleaned data in the database (upload, student, placement tables)."""
from datetime import datetime

import pandas as pd

from core.db import connection

STUDENT_COLS = ["roll_no", "student_name", "gender", "ssc_p", "hsc_p", "degree_p", "degree_t",
                "mba_p", "specialisation", "workex", "etest_p", "cgpa", "internships", "skills"]


def store(df: pd.DataFrame, file_name: str, file_type: str, db_path=None) -> int:
    """Write one upload in a single transaction (all rows or none). Returns the new upload_id."""
    with connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO upload (file_name, file_type, uploaded_on, row_count) VALUES (?,?,?,?)",
            (file_name, file_type, datetime.now().isoformat(timespec="seconds"), len(df)),
        )
        upload_id = cur.lastrowid

        first_id = (conn.execute("SELECT COALESCE(MAX(student_id), 0) FROM student").fetchone()[0]) + 1
        student_rows, placement_rows = [], []
        for offset, rec in enumerate(df.to_dict("records")):
            sid = first_id + offset
            student_rows.append(
                (sid, upload_id, rec["source_id"], *[_py(rec.get(c)) for c in STUDENT_COLS])
            )
            placement_rows.append((sid, rec["status"], _py(rec.get("salary"))))

        conn.executemany(
            f"INSERT INTO student (student_id, upload_id, source_id, {', '.join(STUDENT_COLS)}) "
            f"VALUES ({', '.join('?' * (3 + len(STUDENT_COLS)))})",
            student_rows,
        )
        conn.executemany("INSERT INTO placement (student_id, status, salary) VALUES (?,?,?)", placement_rows)
    return upload_id


def _py(v):
    """Convert pandas/numpy values to plain Python (NaN -> None) so SQLite stores NULL."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    return v.item() if hasattr(v, "item") else v
