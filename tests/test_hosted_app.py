"""Hosted acceptance checks through the Gemini SDK and a local HTTP fixture."""

import json
import os
import re
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from google import genai
from streamlit.testing.v1 import AppTest

from llm_router import ONLINE
from local_ai import OllamaLocalAI
from persistence import SQLiteStateStore, export_progress

ROOT = Path(__file__).resolve().parents[1]
CORRECT = "Within-cluster sum of squared errors"


class GeminiFixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond(200, {"name": "models/gemini-2.5-flash", "displayName": "Gemini Flash"})

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = "\n".join(
            part.get("text", "")
            for content in request["contents"]
            for part in content["parts"]
        )
        self.server.requests.append(request)
        key = self.headers.get("x-goog-api-key")
        if key == "invalid-fixture-key":
            self.respond(400, {"error": {"code": 400, "message": "API key not valid", "status": "INVALID_ARGUMENT"}})
            return
        if key == "quota-fixture-key":
            self.respond(429, {"error": {"code": 429, "message": "Quota exhausted", "status": "RESOURCE_EXHAUSTED"}})
            return

        if "assessment verifier" in prompt:
            answer = json.dumps({"valid": True, "reason": "Cited material supports the answer."})
        elif "Create ONE adaptive assessment question" in prompt:
            citation = re.search(r"\[[^\n\]]+, (?:Page|Slide) \d+\]", prompt).group()
            answer = json.dumps({
                "question": "What quantity does k-means aim to minimize?",
                "question_type": "MCQ",
                "options": [CORRECT, "The number of datasets", "The number of data points", "The number of iterations"],
                "correct_answer": CORRECT,
                "explanation": "K-means minimizes the sum of squared distances to the cluster centroids.",
                "topic": "K-means",
                "difficulty": "Medium",
                "source_citation": citation,
            })
        else:
            answer = "K-means minimizes the within-cluster sum of squared errors."
        if "streamGenerateContent" in self.path:
            first, last = answer.split(" ", 1)
            events = [
                {"candidates": [{"content": {"role": "model", "parts": [{"text": first + " "}]}}]},
                {"candidates": [{"content": {"role": "model", "parts": [{"text": last}]}, "finishReason": "STOP"}]},
            ]
            payload = "".join(f"data: {json.dumps(event)}\n\n" for event in events).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        self.respond(200, {
            "candidates": [{"content": {"role": "model", "parts": [{"text": answer}]}, "finishReason": "STOP"}],
        })

    def respond(self, code, data):
        payload = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_):
        pass


class HostedAppTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.db = Path(directory) / "state.db"
        self.enterContext(patch.dict(os.environ, {
            "LEARNLENS_ENV": "hosted",
            "GEMINI_API_KEY": "good-fixture-key",
            "GOOGLE_API_KEY": "",
            "LEARNLENS_GEMINI_SESSION_LIMIT": "50",
            "LEARNLENS_STATE_DB": str(self.db),
        }))
        self.enterContext(patch.object(OllamaLocalAI, "status", side_effect=AssertionError("hosted Ollama probe")))
        self.enterContext(patch.object(OllamaLocalAI, "generate", side_effect=AssertionError("hosted Ollama request")))
        self.enterContext(patch.object(OllamaLocalAI, "stream", side_effect=AssertionError("hosted Ollama stream")))
        self.server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), GeminiFixture))
        self.server.requests = []
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.shutdown)

        real_client = genai.Client

        def connect_to_fixture(**kwargs):
            self.assertEqual(kwargs["http_options"].retry_options.attempts, 1)
            kwargs["http_options"].base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
            kwargs["http_options"].client_args = {"trust_env": False}
            kwargs["http_options"].async_client_args = {"trust_env": False}
            return real_client(**kwargs)

        self.enterContext(patch("google.genai.Client", side_effect=connect_to_fixture))

    def start_app(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio(key="ai_mode").value, ONLINE)
        return app

    def load_sample(self, app):
        app.button(key="load_demo_files").click().run()
        self.assertTrue(any("Ready to ask questions" in item.value for item in app.success))
        self.assertFalse(app.exception)
        return app

    def open_tutor(self, app):
        self.load_sample(app)
        app.radio(key="study_step").set_value("Ask & Learn").run()
        return app

    def ask(self, app):
        app.button(key="ask_suggested").click().run()
        self.assertFalse(app.exception)

    def test_sample_cited_answer_and_verified_quiz_in_separate_hosted_sessions(self):
        app = self.start_app()
        next(item for item in app.button if item.label == "Check Gemini connection").click().run()
        self.assertTrue(any("Gemini is reachable" in item.value for item in app.success))
        self.open_tutor(app)
        self.assertTrue(any("Google Gemini" in item.value for item in app.info))
        self.ask(app)
        self.assertTrue(any("kmeans_notes.pdf, Page" in item.proto.popover.label for item in app.get("popover")))
        self.assertEqual(app.session_state.ai_backend_used, "gemini")

        app.radio(key="study_step").set_value("Practice").run()
        next(item for item in app.button if item.label == "Start practice").click().run()
        self.assertFalse(app.error)
        app.radio(key="assessment_answer_1").set_value(CORRECT)
        next(item for item in app.button if item.label == "Submit Answer").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.quiz_score, 1)
        self.assertEqual(len(self.server.requests), 3)
        self.assertEqual(self.server.requests[1]["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(self.server.requests[2]["generationConfig"]["responseMimeType"], "application/json")

        other = self.start_app()
        self.assertNotEqual(app.session_state.hosted_profile_id, other.session_state.hosted_profile_id)
        self.assertEqual(other.session_state.quiz_total, 0)
        store = SQLiteStateStore(self.db, profile_id=app.session_state.hosted_profile_id)
        self.assertEqual(store.load()["quiz_score"], 1)

    def test_missing_and_invalid_keys_and_exhausted_quota(self):
        for key, expected, calls in (
            ("", "Set GEMINI_API_KEY", 0),
            ("invalid-fixture-key", "rejected the API key", 1),
            ("quota-fixture-key", "quota is temporarily exhausted", 1),
        ):
            with self.subTest(key=key):
                self.server.requests.clear()
                with patch.dict(os.environ, {"GEMINI_API_KEY": key}):
                    app = self.open_tutor(self.start_app())
                    self.ask(app)
                self.assertIn(expected, app.error[0].value)
                self.assertEqual(len(self.server.requests), calls)
                self.assertFalse(app.session_state.tutor_history)

    def test_limit_and_offline_switch_make_no_additional_gemini_requests(self):
        with patch.dict(os.environ, {"LEARNLENS_GEMINI_SESSION_LIMIT": "1"}):
            app = self.open_tutor(self.start_app())
            self.ask(app)
            self.ask(app)
            self.assertIn("session reached its Gemini request limit", app.error[0].value)
            next(item for item in app.button if item.label == "Use Offline").click().run()
            self.ask(app)
        self.assertIn("on your computer", app.error[0].value)
        self.assertEqual(len(self.server.requests), 1)

    def test_progress_can_be_restored_when_storage_is_unavailable(self):
        with patch.dict(os.environ, {"LEARNLENS_STATE_DB": str(self.db.parent / "unavailable" / "state.db")}):
            app = self.start_app()
            self.assertTrue(app.session_state.progress_storage_unavailable)
            app.file_uploader(key="progress_backup").upload(
                "learnlens-progress.json",
                export_progress({"quiz_score": 1, "quiz_total": 2}).encode(),
                "application/json",
            )
            app.run()
            next(item for item in app.button if item.label == "Restore progress").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.quiz_total, 2)
        self.assertTrue(any("progress was restored" in item.value for item in app.success))
