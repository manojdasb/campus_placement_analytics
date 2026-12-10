"""Placement analytics dashboard for the selected cleaned dataset."""

import pandas as pd
import streamlit as st

import core.db as db
from analytics.data import load_students

st.set_page_config(page_title="Placement dashboard", page_icon="📊", layout="wide")
st.title("Placement dashboard", anchor=False)
st.caption("Explore placement outcomes and academic factors in the selected dataset.")

uploads = db.list_uploads()
upload_id = st.session_state.get("active_upload_id") or db.get_latest_upload_id()
if upload_id is None:
    st.info("Upload a placement dataset to see its analytics.")
    st.page_link("pages/1_Upload_Data.py", label="Go to upload data", icon=":material/upload_file:")
    st.stop()

if not any(upload["upload_id"] == upload_id for upload in uploads):
    upload_id = db.get_latest_upload_id()
    st.session_state["active_upload_id"] = upload_id
if upload_id is None:
    st.info("Upload a placement dataset to see its analytics.")
    st.page_link("pages/1_Upload_Data.py", label="Go to upload data", icon=":material/upload_file:")
    st.stop()

current_upload = next(upload for upload in uploads if upload["upload_id"] == upload_id)
st.caption(f"Dataset: **{current_upload['file_name']}** · {current_upload['row_count']:,} students")

students = load_students(str(db.DB_PATH), upload_id)
if students.empty:
    st.warning("This dataset has no cleaned student records.")
    st.stop()


def choices(column: str) -> list[str]:
    if column not in students:
        return []
    return sorted(students[column].dropna().astype(str).unique(), key=str.casefold)


filter_columns = st.columns(3)
with filter_columns[0]:
    degree_filter = st.multiselect(
        "Degree field", choices("degree_t"), key=f"dashboard_degree_{upload_id}"
    )
with filter_columns[1]:
    specialisation_filter = st.multiselect(
        "Specialisation", choices("specialisation"), key=f"dashboard_specialisation_{upload_id}"
    )
with filter_columns[2]:
    workex_filter = st.multiselect(
        "Work experience", choices("workex"), key=f"dashboard_workex_{upload_id}"
    )

filtered = students.copy()
if degree_filter:
    filtered = filtered[filtered["degree_t"].astype(str).isin(degree_filter)]
if specialisation_filter:
    filtered = filtered[filtered["specialisation"].astype(str).isin(specialisation_filter)]
if workex_filter:
    filtered = filtered[filtered["workex"].astype(str).isin(workex_filter)]

if filtered.empty:
    st.info("No students match these filters. Adjust or clear a filter to continue.")
    st.stop()

placed = filtered[filtered["status"] == "Placed"]
placement_rate = 100 * len(placed) / len(filtered)
average_salary = placed["salary"].dropna().mean()

with st.container(horizontal=True):
    st.metric("Students", f"{len(filtered):,}", border=True)
    st.metric("Placed", f"{len(placed):,}", border=True)
    st.metric("Placement rate", f"{placement_rate:.1f}%", border=True)
    st.metric(
        "Average salary (placed)",
        f"{average_salary:,.0f}" if pd.notna(average_salary) else "Not available",
        border=True,
    )

score_fields = {
    "ssc_p": "SSC %",
    "hsc_p": "HSC %",
    "degree_p": "Degree %",
    "etest_p": "Employability test %",
    "mba_p": "MBA %",
}
available_scores = [
    (column, label)
    for column, label in score_fields.items()
    if column in filtered and filtered[column].notna().any()
]
missing = [
    label
    for column, label in score_fields.items()
    if column not in filtered or not filtered[column].notna().any()
]
if missing:
    st.info("No data available for: " + ", ".join(missing) + ". Related comparisons are omitted.")

status_counts = (
    filtered["status"].value_counts().rename_axis("status").reset_index(name="students")
)

first_row, second_row = st.columns(2)
with first_row:
    with st.container(border=True):
        st.subheader("Placement outcomes")
        status_data = status_counts
        st.echarts_chart(
            {
                "tooltip": {"trigger": "item"},
                "legend": {"bottom": 0},
                "dataset": {"source": status_data},
                "series": [
                    {
                        "type": "pie",
                        "radius": ["42%", "72%"],
                        "encode": {"itemName": "status", "value": "students"},
                        "label": {"formatter": "{b}: {d}%"},
                    }
                ],
            },
            height=330,
            alt=f"Placement outcomes: {len(placed)} placed and {len(filtered) - len(placed)} not placed",
        )

with second_row:
    with st.container(border=True):
        st.subheader("Placement rate by degree field")
        if "degree_t" in filtered and filtered["degree_t"].notna().any():
            rate_data = (
                filtered.dropna(subset=["degree_t"])
                .groupby("degree_t", as_index=False)
                .agg(
                    students=("status", "size"),
                    placed=("status", lambda values: values.eq("Placed").sum()),
                )
            )
            rate_data["placement_rate"] = 100 * rate_data["placed"] / rate_data["students"]
            rate_data = rate_data.sort_values("placement_rate", ascending=True)
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis"},
                    "xAxis": {"type": "value", "max": 100, "axisLabel": {"formatter": "{value}%"}},
                    "yAxis": {"type": "category", "inverse": True},
                    "dataset": {"source": rate_data},
                    "series": [
                        {
                            "type": "bar",
                            "encode": {"x": "placement_rate", "y": "degree_t"},
                        }
                    ],
                },
                height=max(300, 70 + 42 * len(rate_data)),
                alt="Placement rate by degree field",
            )
        else:
            st.info("Degree-field data is not available for this dataset.")

st.subheader("Academic results by placement outcome")
if available_scores and filtered["status"].nunique() > 0:
    means = filtered.groupby("status")[[column for column, _ in available_scores]].mean()
    means.columns = [label for _, label in available_scores]
    means.index.name = "Placement status"
    means = means.reset_index()
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "legend": {},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "name": "Average score"},
            "dataset": {"source": means},
            "series": [
                {
                    "type": "bar",
                    "name": label,
                    "encode": {"x": "Placement status", "y": label},
                }
                for _, label in available_scores
            ],
        },
        height=360,
        alt="Average academic scores compared between placed and not placed students",
    )
else:
    st.info("Academic score columns are missing or contain no usable values.")

st.subheader("Placement factors")
factor_labels = {
    "degree_t": "Degree field",
    "specialisation": "Specialisation",
    "workex": "Work experience",
    "gender": "Gender",
}
factor_rows = []
for column, label in factor_labels.items():
    if column not in filtered or not filtered[column].notna().any():
        continue
    grouped = (
        filtered.dropna(subset=[column])
        .groupby(column)["status"]
        .agg(students="size", placed=lambda values: values.eq("Placed").sum())
        .reset_index()
    )
    grouped = grouped[grouped["students"] >= 5]
    for row in grouped.itertuples(index=False):
        factor_rows.append(
            {
                "Factor": f"{label}: {row[0]}",
                "Students": int(row.students),
                "Placement rate": round(100 * row.placed / row.students, 1),
            }
        )

if factor_rows:
    factor_data = pd.DataFrame(factor_rows).sort_values("Placement rate")
    st.caption("Descriptive comparison only; groups with fewer than five students are omitted.")
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "xAxis": {"type": "value", "max": 100, "axisLabel": {"formatter": "{value}%"}},
            "yAxis": {"type": "category", "inverse": True},
            "dataset": {"source": factor_data},
            "series": [
                {
                    "type": "bar",
                    "encode": {"x": "Placement rate", "y": "Factor"},
                }
            ],
        },
        height=max(300, 70 + 32 * len(factor_data)),
        alt="Descriptive placement-rate comparisons across degree, specialization, work experience, and gender groups",
    )
else:
    st.info("There are not enough usable factor values to compare placement rates.")

st.subheader("Salary by degree field")
salary_data = filtered.dropna(subset=["salary", "degree_t"])
if not salary_data.empty:
    salary_data = (
        salary_data[salary_data["status"] == "Placed"]
        .groupby("degree_t", as_index=False)
        .agg(average_salary=("salary", "mean"), students=("salary", "size"))
        .sort_values("average_salary")
    )
    if not salary_data.empty:
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "xAxis": {"type": "value"},
                "yAxis": {"type": "category", "inverse": True},
                "dataset": {"source": salary_data},
                "series": [
                    {
                        "type": "bar",
                        "encode": {"x": "average_salary", "y": "degree_t"},
                    }
                ],
            },
            height=max(280, 70 + 38 * len(salary_data)),
            alt="Average recorded salary among placed students by degree field",
        )
    else:
        st.info("Salary values are not available for placed students in this dataset.")
else:
    st.info("Salary or degree-field data is not available for this dataset.")

with st.expander("View filtered student records"):
    display_columns = [
        column
        for column in (
            "source_id",
            "student_name",
            "roll_no",
            "degree_t",
            "specialisation",
            "workex",
            "status",
            "salary",
        )
        if column in filtered and filtered[column].notna().any()
    ]
    records = filtered[display_columns].rename(
        columns={
            "source_id": "Student ID",
            "student_name": "Name",
            "roll_no": "Roll number",
            "degree_t": "Degree field",
            "specialisation": "Specialisation",
            "workex": "Work experience",
            "status": "Placement status",
            "salary": "Salary",
        }
    )
    st.dataframe(records, hide_index=True, alt="Filtered student placement records")
    st.download_button(
        "Download filtered records",
        records.to_csv(index=False).encode("utf-8"),
        file_name="placement_records.csv",
        mime="text/csv",
        icon=":material/download:",
    )
