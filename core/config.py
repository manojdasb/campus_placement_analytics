"""Shared settings. Both the input module and the analytics module import from here."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "placement.db"

# SRS 2.4 / FR1 / FR2
MAX_UPLOAD_MB = 10
ALLOWED_EXTENSIONS = (".csv", ".xlsx", ".pdf")

# SRS 6.5: minimum records needed before a model may be trained
MIN_RECORDS_FOR_MODEL = 50

# Canonical status labels stored in placement.status
STATUS_PLACED = "Placed"
STATUS_NOT_PLACED = "Not Placed"
