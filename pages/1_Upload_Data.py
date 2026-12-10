"""Upload page (FR1, FR2, FR4, FR5, FR6): the input half of the system.

Flow: choose file -> checks -> preview -> confirm column matches -> clean & save -> summary.
When it finishes it sets st.session_state["active_upload_id"] for the dashboard pages.
"""
import streamlit as st

from core.config import ALLOWED_EXTENSIONS, MAX_UPLOAD_MB
from core.db import list_uploads
from input_module import InputError, prepare_upload, process_upload
from input_module.column_mapper import FIELD_LABELS

st.set_page_config(page_title="Upload Data", page_icon="📤", layout="wide")
st.title("📤 Upload placement data")
st.caption(
    f"Accepted: CSV, XLSX, or text-based PDF (no scanned images). Maximum {MAX_UPLOAD_MB} MB. "
    "One row per student, with a column showing Placed / Not Placed."
)

NONE = "— not in file —"

uploaded = st.file_uploader("Choose a file", type=[e.lstrip(".") for e in ALLOWED_EXTENSIONS])

if uploaded is not None:
    data = uploaded.getvalue()
    key = (uploaded.name, len(data))

    # Read the file once per upload, not on every click
    if st.session_state.get("prepared_key") != key:
        st.session_state.pop("prepared", None)
        st.session_state.pop("prepare_error", None)
        try:
            with st.spinner("Reading file..."):
                st.session_state["prepared"] = prepare_upload(uploaded.name, data)
        except InputError as e:
            st.session_state["prepare_error"] = str(e)
        st.session_state["prepared_key"] = key

    if st.session_state.get("prepare_error"):
        st.error(st.session_state["prepare_error"])
        st.stop()

    prepared = st.session_state["prepared"]
    det = prepared.detection

    st.subheader("1. Preview")
    st.write(f"**{prepared.file_name}** · {len(prepared.raw):,} rows · {len(prepared.raw.columns)} columns")
    st.dataframe(
        prepared.raw.head(10),
        alt="Preview of the first ten rows of the uploaded placement data",
    )

    st.subheader("2. Check the column matches")
    st.caption("The system matched your columns automatically. Change any that look wrong, then continue.")
    options = [NONE] + list(prepared.raw.columns)

    with st.form("mapping_form"):
        chosen = {}
        cols = st.columns(2)
        for i, (fld, label) in enumerate(FIELD_LABELS.items()):
            current = det.mapping.get(fld)
            how = det.method.get(fld)
            with cols[i % 2]:
                chosen[fld] = st.selectbox(
                    label,
                    options,
                    index=options.index(current) if current else 0,
                    help=f"Matched by {how}" if how else "No match found automatically",
                    key=f"map_{fld}",
                )
        go = st.form_submit_button("Clean and save to database", type="primary")

    if go:
        mapping = {f: (None if v == NONE else v) for f, v in chosen.items()}
        try:
            with st.spinner("Cleaning and saving..."):
                result = process_upload(prepared, mapping)
        except InputError as e:
            st.error(str(e))
            st.stop()

        st.session_state["active_upload_id"] = result.upload_id
        st.session_state["last_summary"] = (result.upload_id, result.summary, result.clean_df.head(10))

if "last_summary" in st.session_state:
    upload_id, summary, head = st.session_state["last_summary"]
    st.success(f"Saved {summary.rows_out:,} students to the database (upload #{upload_id}).")

    st.subheader("3. What was changed")
    st.dataframe(summary.as_table(), hide_index=True, alt="Summary of upload cleaning and preprocessing")
    for note in summary.notes:
        st.warning(note)
    if summary.columns_ignored:
        st.caption("Columns not used: " + ", ".join(summary.columns_ignored))
    with st.expander("Cleaned data (first 10 rows)"):
        st.dataframe(head, alt="First ten rows of cleaned student placement data")
    st.success("Your data is ready. Open the placement dashboard or student search from the sidebar.")
    st.page_link("pages/2_Dashboard.py", label="Open placement dashboard", icon=":material/analytics:")
    st.page_link("pages/3_Student_Search.py", label="Search students", icon=":material/person_search:")

st.divider()
st.subheader("Stored datasets")
uploads = list_uploads()
if not uploads:
    st.caption("Nothing stored yet.")
else:
    st.dataframe(uploads, hide_index=True, alt="Previously uploaded placement datasets")
    ids = [u["upload_id"] for u in uploads]
    default = st.session_state.get("active_upload_id", ids[0])
    st.session_state["active_upload_id"] = st.selectbox(
        "Dataset used by the dashboard", ids, index=ids.index(default) if default in ids else 0,
        format_func=lambda i: next(f"#{u['upload_id']} · {u['file_name']} · {u['row_count']} students" for u in uploads if u["upload_id"] == i),
    )
