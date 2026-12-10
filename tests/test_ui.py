"""Headless check that the pages load without errors."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402


def test_home_and_upload_pages_load(tmp_path, monkeypatch):
    import core.config, core.db
    monkeypatch.setattr(core.db, "DB_PATH", tmp_path / "ui.db")
    for page in ("app.py", "pages/1_Upload_Data.py"):
        at = AppTest.from_file(str(ROOT / page), default_timeout=30).run()
        assert not at.exception, f"{page}: {at.exception}"
