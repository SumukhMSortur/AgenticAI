import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest

from local_ai import OllamaLocalAI
from ui.video_recommendations import _search, _videos

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "youtube_api.json").read_text(encoding="utf-8"))


class VideoRecommendationAppTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.settings = self.enterContext(patch.dict(os.environ, {
            "LEARNLENS_ENV": "local",
            "LEARNLENS_START_OFFLINE": "1",
            "LEARNLENS_STATE_DB": str(Path(directory) / "test.db"),
            "LEARNLENS_YOUTUBE_SESSION_LIMIT": "12",
            "YOUTUBE_API_KEY": "",
        }))
        self.enterContext(patch.object(
            OllamaLocalAI, "status", return_value={"available": True, "model_installed": True},
        ))
        self.model = self.enterContext(patch.object(
            OllamaLocalAI, "stream",
            side_effect=lambda _: iter(["K-means minimizes the within-cluster sum of squared errors."]),
        ))
        self.enterContext(patch.object(OllamaLocalAI, "generate", return_value="{}"))
        _search.clear()
        _videos.clear()

    def ask(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        app.button(key="load_demo_files").click().run()
        app.radio(key="study_step").set_value("Ask & Learn").run()
        app.button(key="ask_suggested").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(item.label == "Watch to understand this better" for item in app.expander))
        return app

    def test_no_key_fallback_appears_under_answer_and_in_progress(self):
        with patch("youtube_recommendations.httpx.get") as get:
            app = self.ask()
            for step in ("Ask & Learn", "My Progress"):
                app.radio(key="study_step").set_value(step).run()
                self.assertFalse(app.exception)
                self.assertTrue(any(item.label == "Basic YouTube search" for item in app.get("link_button")))
        get.assert_not_called()
        self.model.assert_called_once()

    def test_video_search_is_click_only_and_caches_api_results_across_sessions(self):
        self.settings["YOUTUBE_API_KEY"] = "session-fixture-key"
        calls = []

        def get(url, **kwargs):
            endpoint = url.rsplit("/", 1)[-1]
            calls.append(endpoint)
            return httpx.Response(200, json=FIXTURE[endpoint])

        with patch("youtube_recommendations.httpx.get", side_effect=get):
            app = self.ask()
            self.assertFalse(calls)
            app.button(key="find_videos_answer_0").click().run()
            self.assertFalse(app.exception)
            expected_calls = list(calls)
            self.assertGreaterEqual(calls.count("search"), 3)
            self.assertEqual(calls.count("videos"), 1)
            self.assertTrue(any("captions available" in item.value for item in app.text))
            self.assertEqual(app.session_state.youtube_search_calls, calls.count("search"))

            second = self.ask()
            second.button(key="find_videos_answer_0").click().run()
            self.assertEqual(calls, expected_calls)
            self.assertNotIn("youtube_search_calls", second.session_state)

    def test_session_limit_displays_labeled_fallback(self):
        self.settings["YOUTUBE_API_KEY"] = "session-limit-fixture-key"
        self.settings["LEARNLENS_YOUTUBE_SESSION_LIMIT"] = "1"
        with patch("youtube_recommendations.httpx.get", return_value=httpx.Response(200, json=FIXTURE["search"])) as get:
            app = self.ask()
            app.button(key="find_videos_answer_0").click().run()
        get.assert_called_once()
        self.assertFalse(app.exception)
        self.assertTrue(any("reached its YouTube search limit" in item.value for item in app.caption))
        self.assertTrue(any(item.label == "Basic YouTube search" for item in app.get("link_button")))
