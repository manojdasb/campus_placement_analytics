# 🎓 Campus Placement Analytics

<p align="center">
  <strong>Turn placement spreadsheets into clear, interactive insights.</strong><br>
  Upload student outcome data, explore cohort trends, and look up individual student profiles.
</p>

<p align="center">
  <a href="https://campusplacementanalytics-dcw7z2iq3nnrpqugdqjc8d.streamlit.app/"><strong>🚀 Open the live app</strong></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/manojdasb/campus_placement_analytics"><strong>Browse the source</strong></a>
</p>

<p align="center">
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white">
  <img alt="Streamlit" src="https://img.shields.io/badge/Built%20with-Streamlit-FF4B4B?logo=streamlit&logoColor=white">
  <img alt="SQLite" src="https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white">
  <a href="https://campusplacementanalytics-dcw7z2iq3nnrpqugdqjc8d.streamlit.app/"><img alt="Live demo" src="https://img.shields.io/badge/Demo-Live-brightgreen?logo=streamlit&logoColor=white"></a>
</p>

---

## See it in action

**[Launch Campus Placement Analytics →](https://campusplacementanalytics-dcw7z2iq3nnrpqugdqjc8d.streamlit.app/)**

Upload a placement dataset to explore it. The repository includes sample CSV, Excel, and PDF files under [`sample_data/`](sample_data/) for trying the workflow.

## What you can do

### 📥 Bring your placement data
- Upload **CSV**, **Excel (`.xlsx`)**, or **text-based PDF** files up to 10 MB.
- Preview the data and review automatically suggested column matches before saving.
- Validate and clean records, with a summary of changes and any rows that were excluded.

### 📊 Explore cohort outcomes
- See student counts, placements, placement rate, and average salary for placed students.
- Filter by degree field, specialisation, and work experience.
- Compare outcomes across degree fields and academic measures.
- Review salary comparisons and export dashboard data as CSV.
- Missing columns are handled gracefully; unavailable comparisons are omitted.

### 🔎 Find a student
- Search by name, student ID, or roll number.
- View placement status, recorded salary, profile details, and academic scores.
- Compare a student's available scores with the selected cohort median.

## How it works

```mermaid
flowchart LR
    A[CSV / XLSX / text PDF] --> B[Preview and map columns]
    B --> C[Validate and clean]
    C --> D[(SQLite database)]
    D --> E[Interactive dashboard]
    D --> F[Student search and profiles]
```

1. Select a placement file and check the detected columns.
2. Confirm or adjust the column mapping.
3. Clean and save the records.
4. Explore the selected dataset in the dashboard or search for a student.

Each upload is kept as a separate dataset so you can switch between uploads without mixing their records.

## Run it locally

Requires **Python 3.11 or newer**.

```powershell
git clone https://github.com/manojdasb/campus_placement_analytics.git
cd campus_placement_analytics
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Streamlit prints a local URL (usually `http://localhost:8501`) when the app is ready.

## Try the included sample data

Choose any sample file in [`sample_data/`](sample_data/) from the app's upload page:

- `sample_placement.csv`
- `sample_placement.xlsx`
- `sample_placement.pdf`

The PDF reader supports text-based PDFs; scanned/image-only PDFs are not supported.

## Run the tests

```powershell
python -m pytest tests -q
```

## Project structure

```text
campus_placement_analytics/
├── app.py                  # Streamlit home page
├── pages/                  # Upload, dashboard, and student search pages
├── input_module/           # Reading, validation, mapping, cleaning, and loading
├── analytics/              # Queries and analytics data helpers
├── core/                   # Shared configuration and SQLite schema
├── sample_data/            # Example CSV, Excel, and PDF datasets
├── tests/                  # Automated tests
├── requirements.txt        # Python dependencies
└── Dockerfile              # Optional Docker deployment configuration
```

## Data and deployment note

Uploaded records are stored in a local SQLite database at `data/placement.db`. On hosted services that use temporary local storage, uploaded data may not survive an app restart or redeployment. Use sample or non-sensitive data for demos; do not upload private student records to a public demo. Persistent, production use requires an appropriately secured database and hosting setup.

---

## 🌐 Connect with the creator

Have feedback, ideas, or a collaboration in mind? I’d love to hear from you.

<p align="center">
  <a href="https://manojdasb.github.io/"><img alt="Portfolio" src="https://img.shields.io/badge/Portfolio-Visit%20my%20site-5B5FEF?style=for-the-badge&logo=githubpages&logoColor=white"></a>
  <a href="https://www.linkedin.com/in/manojdas18/"><img alt="LinkedIn" src="https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white"></a>
  <a href="mailto:manojdasb12@gmail.com"><img alt="Email" src="https://img.shields.io/badge/Email-Say%20hello-EA4335?style=for-the-badge&logo=gmail&logoColor=white"></a>
</p>

<p align="center">
  <sub>Made with 🎓, data, and a little Python magic.</sub>
</p>

## Built with

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![SQLite](https://img.shields.io/badge/SQLite-Storage-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Pandas](https://img.shields.io/badge/Pandas-Data%20processing-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
