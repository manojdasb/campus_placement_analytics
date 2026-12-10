"""Tests for dataset-scoped analytics data access and pages."""

import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "sample_data"))

import core.db as db  # noqa: E402
from analytics.data import load_students, search_students  # noqa: E402
from input_module import ingest_file  # noqa: E402
from make_sample_data import build  # noqa: E402


def csv_bytes(frame):
    return frame.to_csv(index=False).encode("utf-8")


def test_search_is_upload_scoped_and_treats_like_wildcards_literally(tmp_path):
    first = build().head(3).copy()
    first["student_name"] = ["Ada Lovelace", "A%da Person", "Other Student"]
    first["roll_no"] = ["R-1", "R-2", "R-3"]
    first_upload = ingest_file("first.csv", csv_bytes(first), db_path=tmp_path / "data.db")

    second = first.iloc[[0]].copy()
    second["student_name"] = "Ada Other"
    second_upload = ingest_file("second.csv", csv_bytes(second), db_path=tmp_path / "data.db")
    database_path = str(tmp_path / "data.db")

    matches = search_students(database_path, first_upload.upload_id, "ada")
    assert matches["student_name"].tolist() == ["Ada Lovelace"]
    assert search_students(database_path, first_upload.upload_id, "A%")["student_name"].tolist() == [
        "A%da Person"
    ]
    assert search_students(database_path, second_upload.upload_id, "ada")["student_name"].tolist() == [
        "Ada Other"
    ]
    assert search_students(database_path, first_upload.upload_id, "R-2")["source_id"].tolist() == [
        "2"
    ]


def test_analytics_pages_render_for_uploaded_data(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "ui.db")
    data = build()
    data["student_name"] = [f"Student {number}" for number in range(1, len(data) + 1)]
    upload = ingest_file("students.csv", csv_bytes(data), db_path=db.DB_PATH)
    st_data = load_students(str(db.DB_PATH), upload.upload_id)
    assert len(st_data) == 215

    dashboard = AppTest.from_file(str(ROOT / "pages" / "2_Dashboard.py")).run()
    assert not dashboard.exception
    assert [metric.label for metric in dashboard.metric] == [
        "Students",
        "Placed",
        "Placement rate",
        "Average salary (placed)",
    ]
    assert len(dashboard.echarts_chart) >= 4

    search = AppTest.from_file(str(ROOT / "pages" / "3_Student_Search.py")).run()
    search.text_input(key="student_search_term").set_value("Student 12").run()
    assert not search.exception
    assert any("Student 12" in heading.value for heading in search.subheader)
    assert len(search.echarts_chart) == 1
