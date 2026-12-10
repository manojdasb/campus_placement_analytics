---
title: Campus Placement Analytics
emoji: 🎓
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
---

# Campus Placement Data Analytics System

## Who builds what

| Part | Owner | Folder / files |
| --- | --- | --- |
| **Input** (upload, validate, read CSV/XLSX/PDF, column matching, cleaning, store in DB) FR1-FR6 | Manoj | `input_module/`, `pages/1_Upload_Data.py`, `core/` |
| **Analytics dashboard** (KPIs, charts, factor comparisons, filters, and CSV export) FR7-FR15 | `analytics/`, `pages/2_Dashboard.py` |
| **Student search + individual profile** FR16-FR18 | `analytics/data.py`, `pages/3_Student_Search.py` |

Run: `pip install -r requirements.txt` then `streamlit run app.py`.
Test: `python -m pytest tests -q`. Sample file: `python sample_data/make_sample_data.py`.

---

## Handoff contract (for the dashboard / search agent)

**1. Get the data from SQLite, never from the uploaded file.**

```python
from core.db import connection, list_uploads, get_latest_upload_id

upload_id = st.session_state.get("active_upload_id") or get_latest_upload_id()
if upload_id is None:
    st.info("Please upload data first."); st.stop()

with connection() as conn:
    rows = conn.execute("SELECT ... WHERE s.upload_id = :u", {"u": upload_id}).fetchall()
```

`st.session_state["active_upload_id"]` is set by the Upload page (and by its "Dataset used by the dashboard" picker).
**Every query must filter by `upload_id`** - several uploads can live in the same database.

**2. Tables** (SRS 4.3, created automatically by `core/db.py`). Cleaned data is already in them:

| Table | Notes |
| --- | --- |
| `upload` | one row per file |
| `student` | one row per student: `student_id` (global PK), `upload_id`, **`source_id`**, `roll_no`, `student_name`, `gender`, `ssc_p`, `hsc_p`, `degree_p`, `degree_t`, `mba_p`, `specialisation`, `workex`, `etest_p`, + `cgpa`, `internships`, `skills` |
| `placement` | `student_id` (PK/FK), `status` = `'Placed'` or `'Not Placed'` exactly, `salary` (NULL unless placed) |
| `model_run`, `prediction` | created empty - **yours to fill** (FR12-FR14) |

**3. Two deliberate differences from the SRS - please read.**

- **`student.source_id` (new).** The SRS makes `sl_no` the "student ID", but `student_id` has to be unique across *all* uploads, so a second file with `sl_no = 1` would collide. So `student_id` is an internal auto number and the file's own ID is stored in `source_id` (text). **For FR16 search "by student ID", match `source_id`, not `student_id`.**
  In the SRS 6.6 query use `CAST(s.source_id AS TEXT) = :term` instead of `CAST(s.student_id AS TEXT) = :term`. TC10 (ID 1 -> Placed, 270000) then works; this is tested.
  Display `source_id` to the user as "Student ID".
- **`cgpa`, `internships`, `skills` (new nullable columns).** SRS 4.2 says to use direct columns if the file has them. They are NULL when absent.

**4. Columns can be missing.** If the file lacked a column, its DB column is all NULL. Per SRS 5.1, skip that KPI/chart and tell the user.
Test with `SELECT COUNT(etest_p) ...` (COUNT ignores NULLs) and don't draw charts for a column that has 0.
`workex` and `gender` use fixed labels: `'Yes'/'No'` and `'M'/'F'`.

**5. Data is already clean** (SRS 4.4): no duplicates, percentages in 0-100, inputs filled (median / most frequent), salary only for placed students. Don't re-clean; just query.

**6. Other rules from the SRS to keep in mind:** no model if < 50 rows or one status value (`core.config.MIN_RECORDS_FOR_MODEL`); exclude `salary` and `gender` from model inputs; keep model/analysis code in its own module (NFR7).

**7. Pages.** Streamlit orders the sidebar by filename. Upload is `1_`. Use `2_Dashboard.py`, `3_Student_Search.py`, `4_Prediction.py`.

---

## What the input module does (`input_module/`)

| File | Step | SRS |
| --- | --- | --- |
| `validator.py` | type (CSV/XLSX/PDF), size <= 10 MB, status column present | FR2 |
| `reader.py` | read CSV (auto encoding/delimiter), XLSX (first sheet with data), text-PDF tables; scanned PDFs give a clear error | FR1 |
| `column_mapper.py` | match columns to fields by name -> similar name -> values (status only); classify column types | FR3 |
| `cleaner.py` | 4.4 cleaning rules + summary of every change + notes (e.g. "model won't train") | FR5 |
| `loader.py` | save `upload`, `student`, `placement` in one transaction (all rows or none) | FR6 |
| `pipeline.py` | `prepare_upload()` -> user corrects mapping (FR4, in the UI) -> `process_upload()` | - |

Cleaning decisions the SRS left open:
- A row with a percentage outside 0-100 (CGPA: 0-10) is **removed** and counted in the summary.
- A row whose placement status is missing or unreadable is **removed** (cannot guess the target). `yes/placed/selected` and `no/not placed/unplaced` spellings are accepted.
- Salary given for a Not Placed student is **cleared**; a Placed student with no salary stays blank (never guessed).

## SRS test cases covered by `tests/`
TC1, TC2, TC3, TC4 directly. The SRS 6.3 SQL queries and TC10/TC11-style lookups are also run against stored data.

# campus_placement_analytics
