"""Campus Placement Data Analytics System - entry point.

Run:  streamlit run app.py
Streamlit builds the sidebar menu from the files in pages/ (alphabetical by number prefix).
"""
import streamlit as st

from core.db import list_uploads

st.set_page_config(page_title="Campus Placement Analytics", page_icon="🎓", layout="wide")

st.title("🎓 Campus Placement Data Analytics System")
st.write("Upload a placement file, and the system cleans it, stores it, and prepares the analysis.")

st.page_link("pages/1_Upload_Data.py", label="Upload placement data", icon=":material/upload_file:")
st.page_link("pages/2_Dashboard.py", label="Placement dashboard", icon=":material/analytics:")
st.page_link("pages/3_Student_Search.py", label="Student search", icon=":material/person_search:")

uploads = list_uploads()
active = st.session_state.get("active_upload_id")
if uploads:
    st.subheader("Current dataset")
    current = next((u for u in uploads if u["upload_id"] == active), uploads[0])
    st.session_state.setdefault("active_upload_id", current["upload_id"])
    c1, c2, c3 = st.columns(3)
    c1.metric("File", current["file_name"])
    c2.metric("Students", current["row_count"])
    c3.metric("Uploaded", current["uploaded_on"].replace("T", " "))
    st.page_link("pages/2_Dashboard.py", label="Open placement dashboard", icon=":material/analytics:")
    st.page_link("pages/3_Student_Search.py", label="Find a student", icon=":material/person_search:")
else:
    st.info("No data yet. Open **Upload Data** from the sidebar to begin.")
