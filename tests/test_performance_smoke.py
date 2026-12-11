"""Guard the sample deck's upload-to-ready path without a live provider."""

import os
import time
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DECK = ROOT / "sample_materials" / "Clustering_Lecture.pptx"


def test_sample_deck_upload_is_ready_within_ci_budget(tmp_path):
    with patch.dict(os.environ, {
        "LEARNLENS_ENV": "hosted",
        "LEARNLENS_STATE_DB": str(tmp_path / "progress.db"),
        "GEMINI_API_KEY": "",
        "GOOGLE_API_KEY": "",
    }):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
        app.file_uploader(key="material_uploader_0").upload(
            SAMPLE_DECK.name, SAMPLE_DECK.read_bytes(),
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        )
        started = time.monotonic()
        app.run()
        elapsed = time.monotonic() - started

    assert not app.exception
    assert any("8 slides · Ready to ask questions" in item.value for item in app.success)
    assert elapsed < 8.0, f"Sample deck upload took {elapsed:.2f} seconds"
