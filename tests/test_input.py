"""Tests for the input module. TC numbers refer to SRS section 9.1."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "sample_data"))

from core.db import connection  # noqa: E402
from input_module import InputError, ingest_file, prepare_upload  # noqa: E402
from make_sample_data import build, write_pdf  # noqa: E402


@pytest.fixture(scope="module")
def sample():
    return build()


@pytest.fixture
def db(tmp_path):
    return tmp_path / "test.db"


def csv_bytes(df):
    return df.to_csv(index=False).encode()


def xlsx_bytes(df, tmp_path):
    p = tmp_path / "x.xlsx"
    df.to_excel(p, index=False)
    return p.read_bytes()


def pdf_bytes(df, tmp_path):
    p = tmp_path / "x.pdf"
    write_pdf(df, p)
    return p.read_bytes()


# ---------------------------------------------------------------- TC1
def test_tc1_reference_csv_loads_215_records(sample, db):
    r = ingest_file("ref.csv", csv_bytes(sample), db_path=db)
    assert r.summary.rows_out == 215
    with connection(db) as c:
        assert c.execute("SELECT row_count FROM upload").fetchone()[0] == 215
        assert c.execute("SELECT COUNT(*) FROM student").fetchone()[0] == 215
        assert c.execute("SELECT COUNT(*) FROM placement").fetchone()[0] == 215
        assert c.execute("SELECT COUNT(*) FROM placement WHERE status='Placed'").fetchone()[0] == 148


# ---------------------------------------------------------------- TC2
def test_tc2_xlsx_and_pdf_give_same_result_as_csv(sample, tmp_path):
    results = {}
    for name, data in {
        "a.csv": csv_bytes(sample),
        "a.xlsx": xlsx_bytes(sample, tmp_path),
        "a.pdf": pdf_bytes(sample, tmp_path),
    }.items():
        r = ingest_file(name, data, db_path=tmp_path / f"{name}.db")
        d = r.clean_df
        results[name] = (len(d), (d.status == "Placed").sum(), round(d.salary.mean(), 2), round(d.mba_p.mean(), 2))
    assert results["a.csv"] == results["a.xlsx"] == results["a.pdf"]
    assert results["a.csv"][0] == 215


# ---------------------------------------------------------------- TC3
def test_tc3_missing_status_column_gives_error(sample, db):
    bad = sample.drop(columns=["status"])
    with pytest.raises(InputError, match="status"):
        ingest_file("nostatus.csv", csv_bytes(bad), db_path=db)
    with connection(db) as c:  # nothing was stored
        assert c.execute("SELECT COUNT(*) FROM upload").fetchone()[0] == 0


# ---------------------------------------------------------------- TC4
def test_tc4_duplicates_removed_and_reported(sample, db):
    dup = pd.concat([sample, sample.iloc[:10]], ignore_index=True)
    r = ingest_file("dup.csv", csv_bytes(dup), db_path=db)
    assert r.summary.duplicates_removed == 10
    assert r.summary.rows_out == 215


# ---------------------------------------------------------------- FR2 checks
def test_unsupported_type_rejected():
    with pytest.raises(InputError, match="not a supported file type"):
        prepare_upload("data.txt", b"abc")


def test_oversize_rejected():
    with pytest.raises(InputError, match="maximum allowed size"):
        prepare_upload("big.csv", b"x" * (10 * 1024 * 1024 + 1))


def test_empty_file_rejected():
    with pytest.raises(InputError):
        prepare_upload("e.csv", b"")


def test_corrupt_xlsx_does_not_crash():
    with pytest.raises(InputError, match="could not be read"):
        prepare_upload("bad.xlsx", b"this is not a zip")


def test_pdf_without_table_rejected(tmp_path):
    from reportlab.pdfgen import canvas
    p = tmp_path / "t.pdf"
    c = canvas.Canvas(str(p)); c.drawString(100, 700, "just a sentence, no table"); c.save()
    with pytest.raises(InputError, match="selectable text"):
        prepare_upload("t.pdf", p.read_bytes())


# ---------------------------------------------------------------- FR3 / FR4
def test_column_matching_with_different_headers(sample, db):
    renamed = sample.rename(columns={"sl_no": "Student ID", "status": "Placement Status",
                                     "degree_t": "Branch", "mba_p": "MBA %", "workex": "Work Experience"})
    p = prepare_upload("r.csv", csv_bytes(renamed))
    m = p.detection.mapping
    assert m["status"] == "Placement Status" and m["degree_t"] == "Branch"
    assert m["source_id"] == "Student ID" and m["workex"] == "Work Experience"


def test_status_found_from_values_when_header_is_odd(sample):
    odd = sample.rename(columns={"status": "outcome_xyz"})
    p = prepare_upload("o.csv", csv_bytes(odd))
    assert p.detection.mapping["status"] == "outcome_xyz"
    assert p.detection.method["status"] == "values"


def test_user_can_correct_mapping(sample, db):
    odd = sample.rename(columns={"mba_p": "score_q"})
    p = prepare_upload("o.csv", csv_bytes(odd))
    assert p.detection.mapping["mba_p"] is None
    fixed = dict(p.detection.mapping, mba_p="score_q")
    from input_module import process_upload
    r = process_upload(p, fixed, db_path=db)
    assert "mba_p" in r.clean_df.columns


def test_same_column_twice_rejected(sample, db):
    from input_module import process_upload
    p = prepare_upload("o.csv", csv_bytes(sample))
    bad = dict(p.detection.mapping, ssc_p="hsc_p")
    with pytest.raises(InputError, match="more than one field"):
        process_upload(p, bad, db_path=db)


# ---------------------------------------------------------------- FR5 cleaning rules (SRS 4.4)
def test_out_of_range_percentage_rows_rejected(sample, db):
    bad = sample.copy()
    bad.loc[3, "ssc_p"] = 140
    bad.loc[4, "mba_p"] = -5
    r = ingest_file("b.csv", csv_bytes(bad), db_path=db)
    assert r.summary.dropped_out_of_range == {"ssc_p": 1, "mba_p": 1}
    assert r.summary.rows_out == 213


def test_missing_values_filled_median_and_mode(sample, db):
    m = sample.copy()
    m.loc[0:4, "etest_p"] = None
    m.loc[0:2, "specialisation"] = None
    r = ingest_file("m.csv", csv_bytes(m), db_path=db)
    d = r.clean_df
    assert d.etest_p.isna().sum() == 0 and d.specialisation.isna().sum() == 0
    assert r.summary.imputed["etest_p"] == 5 and r.summary.imputed["specialisation"] == 3
    expected_median = sample.etest_p.iloc[5:].median()
    assert d.etest_p.iloc[0] == pytest.approx(expected_median)


def test_salary_stays_blank_for_not_placed(sample, db):
    m = sample.copy()
    idx = m.index[m.status == "Not Placed"][0]
    m.loc[idx, "salary"] = 500000  # wrong data in the file
    r = ingest_file("s.csv", csv_bytes(m), db_path=db)
    assert r.summary.salary_cleared_not_placed == 1
    assert r.clean_df[r.clean_df.status == "Not Placed"].salary.isna().all()
    with connection(db) as c:
        n = c.execute("SELECT COUNT(*) FROM placement WHERE status='Not Placed' AND salary IS NOT NULL").fetchone()[0]
    assert n == 0


def test_status_spellings_normalised(sample, db):
    m = sample.copy()
    m["status"] = m["status"].map({"Placed": "yes", "Not Placed": "NOT PLACED"})
    r = ingest_file("v.csv", csv_bytes(m), db_path=db)
    assert set(r.clean_df.status) == {"Placed", "Not Placed"}


def test_rows_with_unreadable_status_dropped(sample, db):
    m = sample.copy()
    m.loc[0, "status"] = "maybe"
    m.loc[1, "status"] = None
    r = ingest_file("u.csv", csv_bytes(m), db_path=db)
    assert r.summary.dropped_bad_status == 2 and r.summary.rows_out == 213


def test_missing_optional_columns_reported_not_fatal(sample, db):
    m = sample.drop(columns=["etest_p", "workex", "salary"])
    r = ingest_file("n.csv", csv_bytes(m), db_path=db)
    assert any("skipped" in n for n in r.summary.notes)
    with connection(db) as c:
        assert c.execute("SELECT COUNT(*) FROM student WHERE etest_p IS NOT NULL").fetchone()[0] == 0


def test_small_file_notes_model_will_not_train(sample, db):
    r = ingest_file("small.csv", csv_bytes(sample.head(30)), db_path=db)
    assert any("at least 50" in n for n in r.summary.notes)


def test_file_without_ids_gets_sequential_ids(sample, db):
    r = ingest_file("noid.csv", csv_bytes(sample.drop(columns=["sl_no"])), db_path=db)
    assert list(r.clean_df.source_id[:3]) == ["1", "2", "3"]


# ---------------------------------------------------------------- FR6 storage
def test_two_uploads_are_kept_separately(sample, db):
    a = ingest_file("a.csv", csv_bytes(sample), db_path=db).upload_id
    b = ingest_file("b.csv", csv_bytes(sample.head(100)), db_path=db).upload_id
    assert a != b
    with connection(db) as c:
        assert c.execute("SELECT COUNT(*) FROM student WHERE upload_id=?", (a,)).fetchone()[0] == 215
        assert c.execute("SELECT COUNT(*) FROM student WHERE upload_id=?", (b,)).fetchone()[0] == 100


def test_srs_sample_queries_run_on_stored_data(sample, db):
    """The two SQL queries from SRS 6.3 must work against what the input module stores."""
    up = ingest_file("a.csv", csv_bytes(sample), db_path=db).upload_id
    with connection(db) as c:
        rows = c.execute("""
            SELECT s.degree_t AS branch, COUNT(*) AS students,
                   ROUND(100.0 * SUM(p.status = 'Placed') / COUNT(*), 2) AS placement_rate,
                   ROUND(AVG(p.salary), 0) AS avg_salary
            FROM student s JOIN placement p ON p.student_id = s.student_id
            WHERE s.upload_id = :u GROUP BY s.degree_t ORDER BY placement_rate DESC""", {"u": up}).fetchall()
        assert sum(r["students"] for r in rows) == 215
        one = c.execute("""
            SELECT s.*, p.status, p.salary FROM student s
            LEFT JOIN placement p ON p.student_id = s.student_id
            WHERE s.upload_id = :u AND (CAST(s.source_id AS TEXT) = :t OR s.roll_no = :t
                  OR s.student_name LIKE '%' || :t || '%') LIMIT 20""", {"u": up, "t": "1"}).fetchall()
    assert len(one) == 1 and one[0]["status"] == "Placed" and one[0]["salary"] == 270000
