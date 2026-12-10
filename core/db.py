"""SQLite connection and schema (SRS section 4.3).

Every module (input, analytics, model, dashboard) gets its connection from here.
The schema follows the SRS, with two small additions that are marked below.
"""
import sqlite3
from contextlib import contextmanager

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS upload (
    upload_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name   TEXT NOT NULL,
    file_type   TEXT NOT NULL,
    uploaded_on TEXT NOT NULL,
    row_count   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS student (
    student_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    upload_id      INTEGER NOT NULL REFERENCES upload(upload_id) ON DELETE CASCADE,
    source_id      TEXT,      -- ADDITION: the ID written in the file (e.g. sl_no)
    roll_no        TEXT,
    student_name   TEXT,
    gender         TEXT,
    ssc_p          REAL,
    hsc_p          REAL,
    degree_p       REAL,
    degree_t       TEXT,
    mba_p          REAL,
    specialisation TEXT,
    workex         TEXT,
    etest_p        REAL,
    cgpa           REAL,      -- ADDITION: direct column, only if the file has it
    internships    REAL,      -- ADDITION: direct column, only if the file has it
    skills         TEXT       -- ADDITION: direct column, only if the file has it
);

CREATE TABLE IF NOT EXISTS placement (
    student_id INTEGER PRIMARY KEY REFERENCES student(student_id) ON DELETE CASCADE,
    status     TEXT NOT NULL CHECK (status IN ('Placed', 'Not Placed')),
    salary     REAL
);

CREATE TABLE IF NOT EXISTS model_run (
    model_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    upload_id  INTEGER NOT NULL REFERENCES upload(upload_id) ON DELETE CASCADE,
    algorithm  TEXT,
    accuracy   REAL,
    precision  REAL,
    recall     REAL,
    f1_score   REAL
);

CREATE TABLE IF NOT EXISTS prediction (
    prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id      INTEGER NOT NULL REFERENCES model_run(model_id) ON DELETE CASCADE,
    input_values  TEXT,
    result        TEXT,
    probability   REAL
);

CREATE INDEX IF NOT EXISTS idx_student_upload ON student(upload_id);
CREATE INDEX IF NOT EXISTS idx_student_roll   ON student(roll_no);
CREATE INDEX IF NOT EXISTS idx_student_name   ON student(student_name);
"""


def get_connection(db_path=None) -> sqlite3.Connection:
    """Open a connection (rows behave like dicts). Creates the schema if missing."""
    path = db_path or DB_PATH
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


@contextmanager
def connection(db_path=None):
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---- Small helpers the analytics / dashboard agent can reuse -----------------

def list_uploads(db_path=None):
    """All uploads, newest first (list of dicts)."""
    with connection(db_path) as c:
        rows = c.execute("SELECT * FROM upload ORDER BY upload_id DESC").fetchall()
    return [dict(r) for r in rows]


def get_latest_upload_id(db_path=None):
    """The most recent upload_id, or None if nothing has been uploaded yet."""
    with connection(db_path) as c:
        row = c.execute("SELECT MAX(upload_id) AS m FROM upload").fetchone()
    return row["m"]


def delete_upload(upload_id: int, db_path=None) -> None:
    """Remove an upload and everything linked to it (administrator task)."""
    with connection(db_path) as c:
        c.execute("DELETE FROM upload WHERE upload_id = ?", (upload_id,))
