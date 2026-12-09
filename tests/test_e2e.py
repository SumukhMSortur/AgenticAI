"""End-to-end checks for the main LearnLens study journey and upload boundaries."""

import json
import os
import re
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import httpx
from pptx import Presentation
from streamlit.testing.v1 import AppTest

from ingestion.pipeline import PresentationTooLarge, check_presentation_size
from local_ai import OllamaLocalAI

ROOT = Path(__file__).resolve().parents[1]
CORRECT = "Within-cluster sum of squared errors"
READY = {
    "available": True,
    "model_installed": True,
    "installed_models": ["llama3.2:1b"],
    "latency_ms": 1.0,
}


def answer_fixture(prompt, json_mode=False):
    if "assessment verifier" in prompt:
        return json.dumps({"valid": True})
    if "Create ONE adaptive assessment question" in prompt:
        citation = re.search(r"\[[^\n\]]+, (?:Page|Slide) \d+\]", prompt).group()
        return json.dumps({
            "question": "What quantity does k-means aim to minimize?",
            "question_type": "MCQ",
            "options": [CORRECT, "The number of datasets", "The number of data points", "The number of iterations"],
            "correct_answer": CORRECT,
            "explanation": "It minimizes the squared distances from points to their centroids.",
            "topic": "K-means",
            "difficulty": "Medium",
            "source_citation": citation,
        })
    if json_mode:
        return "{}"
    return "K-means minimizes the within-cluster sum of squared errors."


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.env = self.enterContext(patch.dict(os.environ, {
            "LEARNLENS_ENV": "local",
            "LEARNLENS_START_OFFLINE": "1",
            "LEARNLENS_STATE_DB": str(Path(directory) / "state.db"),
            "GEMINI_API_KEY": "",
            "GOOGLE_API_KEY": "",
            "YOUTUBE_API_KEY": "",
        }))
        self.enterContext(patch.object(OllamaLocalAI, "status", return_value=READY))

    def start(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40).run()
        self.assertFalse(app.exception)
        return app

    def click_label(self, app, label):
        next(button for button in app.button if button.label == label).click().run()
        self.assertFalse(app.exception)

    def test_guided_journey_from_sample_upload_to_offline_check(self):
        app = self.start()
        self.assertEqual(app.file_uploader(key="material_uploader_0").label, "Choose learning files")
        app.button(key="load_demo_files").click().run()
        self.assertTrue(any("2 files · 8 slides · 2 pages" in item.value for item in app.success))
        self.click_label(app, "Continue to Ask & Learn")
        with (
            patch.object(OllamaLocalAI, "stream", return_value=iter(["K-means minimizes the within-cluster sum of squared errors."])) as tutor,
            patch.object(OllamaLocalAI, "generate", side_effect=answer_fixture) as inference,
        ):
            app.button(key="ask_suggested").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("kmeans_notes.pdf, Page" in item.proto.popover.label for item in app.get("popover")))
            self.assertEqual(tutor.call_count, 1)
            app.chat_input(key="unified_question").set_value("Who painted the Mona Lisa?").run()
            self.assertIn(
                "This information was not found in the uploaded learning materials.",
                app.session_state.tutor_history[-1]["answer"],
            )
            self.assertEqual(tutor.call_count, 1)

            app.radio(key="study_step").set_value("Practice").run()
            self.click_label(app, "Start practice")
            app.radio(key="assessment_answer_1").set_value(CORRECT)
            self.click_label(app, "Submit Answer")
            self.assertEqual(app.session_state.quiz_score, 1)
            self.assertTrue(any("Next question difficulty" in item.value for item in app.caption))
            self.assertTrue(any("assessment verifier" in call.args[0] for call in inference.call_args_list))

        app.radio(key="study_step").set_value("My Progress").run()
        self.assertTrue(any("1 of 1" in item.value for item in app.markdown))
        self.assertTrue(any(item.label == "Basic YouTube search" for item in app.get("link_button")))
        app.button(key="offline_setup_from_settings").click().run()
        app.radio(key="offline_setup_step").set_value(3).run()
        self.click_label(app, "Check connection")
        self.assertTrue(any("Connected" in item.value for item in app.success))

    def test_empty_corrupt_and_unsupported_uploads_show_helpful_errors(self):
        for name, data, mime, expected in (
            ("blank.pdf", b"", "application/pdf", "this file is empty"),
            ("corrupt.pdf", b"This is not a PDF.", "application/pdf", "couldn't be read"),
            ("notes.txt", b"Some notes", "text/plain", "choose a supported file type"),
        ):
            with self.subTest(file=name):
                app = self.start()
                if name.endswith(".txt"):
                    # Browser upload typing normally blocks it. Verify the server guard too.
                    file = BytesIO(data)
                    file.name = name
                    app.session_state.material_files = [file]
                else:
                    app.file_uploader(key="material_uploader_0").upload(name, data, mime)
                app.run()
                self.assertFalse(app.exception)
                self.assertTrue(any(expected in item.value for item in app.error))
                self.assertFalse(any("Ready to ask questions" in item.value for item in app.success))

    def test_large_deck_indexes_and_defers_the_detailed_report(self):
        self.env["LEARNLENS_ENV"] = "hosted"
        presentation = Presentation()
        for index in range(160):
            slide = presentation.slides.add_slide(presentation.slide_layouts[5])
            slide.shapes.title.text = f"Clustering review example {index + 1}"
        file = BytesIO()
        presentation.save(file)
        app = self.start()
        app.file_uploader(key="material_uploader_0").upload(
            "large.pptx", file.getvalue(),
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        )
        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(any("160 slides" in item.value for item in app.success))
        self.assertNotIn("pptx_extraction_report", app.session_state)
        next(item for item in app.checkbox if item.label.startswith("Show extraction reports")).check().run()
        self.assertFalse(app.exception)
        self.assertIn("pptx_extraction_report", app.session_state)

    def test_hosted_size_guard_rejects_an_archive_above_the_given_budget(self):
        ordinary_deck = (ROOT / "sample_materials" / "Clustering_Lecture.pptx").read_bytes()
        with self.assertRaisesRegex(PresentationTooLarge, "Split it into smaller decks"):
            check_presentation_size(ordinary_deck, expanded_limit=1024)
        check_presentation_size(ordinary_deck, expanded_limit=256 * 1024 * 1024)

    def test_hosted_network_failure_displays_a_recoverable_message(self):
        self.env.update({"LEARNLENS_ENV": "hosted", "GEMINI_API_KEY": "fixture-network-key"})
        app = self.start()
        app.button(key="load_demo_files").click().run()
        self.click_label(app, "Continue to Ask & Learn")
        with patch("google.genai.Client", side_effect=httpx.ConnectError("network offline")):
            app.button(key="ask_suggested").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Gemini could not be reached" in item.value for item in app.error))
        self.assertEqual(app.session_state.tutor_history, [])
