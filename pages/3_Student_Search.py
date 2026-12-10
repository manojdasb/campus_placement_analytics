"""Student search and individual placement analytics."""

import pandas as pd
import streamlit as st

import core.db as db
from analytics.data import load_students, search_students

st.set_page_config(page_title="Student search", page_icon="🔎", layout="wide")
st.title("Student search", anchor=False)
st.caption("Search by student name, student ID, or roll number to view an individual profile.")

uploads = db.list_uploads()
upload_id = st.session_state.get("active_upload_id") or db.get_latest_upload_id()
if upload_id is None:
    st.info("Upload a placement dataset before searching for students.")
    st.page_link("pages/1_Upload_Data.py", label="Go to upload data", icon=":material/upload_file:")
    st.stop()

if not any(upload["upload_id"] == upload_id for upload in uploads):
    upload_id = db.get_latest_upload_id()
    st.session_state["active_upload_id"] = upload_id
if upload_id is None:
    st.info("Upload a placement dataset before searching for students.")
    st.page_link("pages/1_Upload_Data.py", label="Go to upload data", icon=":material/upload_file:")
    st.stop()

current_upload = next(upload for upload in uploads if upload["upload_id"] == upload_id)
st.caption(f"Dataset: **{current_upload['file_name']}** · {current_upload['row_count']:,} students")

term = st.text_input(
    "Search students",
    type="search",
    placeholder="Type a name, student ID, or roll number",
    key="student_search_term",
)
if not term.strip():
    st.info("Enter at least part of a name, student ID, or roll number to search.")
    st.stop()

matches = search_students(str(db.DB_PATH), upload_id, term)
if matches.empty:
    st.warning("No students matched that search. Try another name or ID.")
    st.stop()

if len(matches) == 100:
    st.caption("Showing up to 100 matches. Add more characters to narrow the results.")


def student_label(row: pd.Series) -> str:
    name = str(row["student_name"]).strip() if pd.notna(row["student_name"]) else "Name unavailable"
    source_id = str(row["source_id"]).strip() if pd.notna(row["source_id"]) else "ID unavailable"
    return f"{name} · ID {source_id}"


selected_student_id = st.selectbox(
    "Matching students",
    options=matches["student_id"].tolist(),
    format_func=lambda student_id: student_label(
        matches.loc[matches["student_id"] == student_id].iloc[0]
    ),
    key="selected_student_id",
)
student = matches.loc[matches["student_id"] == selected_student_id].iloc[0]
cohort = load_students(str(db.DB_PATH), upload_id)
placed_cohort = cohort[cohort["status"] == "Placed"]
cohort_rate = 100 * len(placed_cohort) / len(cohort) if len(cohort) else 0

st.subheader(student_label(student))
metric_columns = st.columns(4)
metric_columns[0].metric("Placement status", student["status"])
salary = student["salary"]
metric_columns[1].metric(
    "Recorded salary",
    f"{salary:,.0f}" if pd.notna(salary) else "Not recorded",
)
metric_columns[2].metric("Dataset placement rate", f"{cohort_rate:.1f}%")
metric_columns[3].metric("Students in dataset", f"{len(cohort):,}")

profile_fields = {
    "Roll number": "roll_no",
    "Gender": "gender",
    "Degree field": "degree_t",
    "Specialisation": "specialisation",
    "Work experience": "workex",
    "Skills": "skills",
}
profile = pd.DataFrame(
    [
        {"Profile detail": label, "Value": student[column]}
        for label, column in profile_fields.items()
        if column in student.index and pd.notna(student[column])
    ]
)
if not profile.empty:
    st.dataframe(profile, hide_index=True, alt="Selected student's profile details")

score_labels = {
    "ssc_p": "SSC %",
    "hsc_p": "HSC %",
    "degree_p": "Degree %",
    "etest_p": "Employability test %",
    "mba_p": "MBA %",
}
comparison_rows = []
for column, label in score_labels.items():
    if column not in cohort or not cohort[column].notna().any():
        continue
    value = student[column]
    if pd.isna(value):
        continue
    comparison_rows.append(
        {
            "Measure": label,
            "Student score": float(value),
            "Dataset median": float(cohort[column].median()),
        }
    )

st.subheader("Academic scores compared with the dataset")
if comparison_rows:
    comparison = pd.DataFrame(comparison_rows)
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "legend": {},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "name": "Score"},
            "dataset": {"source": comparison},
            "series": [
                {
                    "type": "bar",
                    "name": "Student score",
                    "encode": {"x": "Measure", "y": "Student score"},
                },
                {
                    "type": "bar",
                    "name": "Dataset median",
                    "encode": {"x": "Measure", "y": "Dataset median"},
                },
            ],
        },
        height=380,
        alt=f"Academic scores for {student_label(student)} compared with the selected dataset median",
    )
    st.dataframe(comparison, hide_index=True, alt="Student scores and dataset median comparison")
else:
    st.info("No academic score values are available for this student.")
