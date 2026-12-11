import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

from llm_router import OFFLINE
from local_ai import OllamaLocalAI, resolve_installed_model
from run_local import launch

ROOT = Path(__file__).resolve().parents[1]


class OllamaFixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.checks += 1
        self.reply({"models": [{"name": name} for name in self.server.models]})

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        request = json.loads(body)
        self.server.generated_with.append(request["model"])
        if request.get("stream"):
            events = (
                {"response": "K-means minimizes ", "done": False},
                {"response": "the within-cluster sum of squared errors.", "done": True},
            )
            payload = "".join(json.dumps(event) + "\n" for event in events).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        else:
            self.reply({"response": "K-means minimizes the within-cluster sum of squared errors."})

    def reply(self, message):
        raw = json.dumps(message).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *_):
        pass


class OfflineSetupTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.env = self.enterContext(patch.dict(os.environ, {
            "LEARNLENS_ENV": "local",
            "LEARNLENS_OLLAMA_MODEL": "llama3.2:1b",
            "LEARNLENS_STATE_DB": str(Path(directory) / "state.db"),
            "LEARNLENS_START_OFFLINE": "1",
        }))
        self.server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), OllamaFixture))
        self.server.models = ["llama3.2:3b"]
        self.server.generated_with = []
        self.server.checks = 0
        self.env["OLLAMA_HOST"] = f"http://127.0.0.1:{self.server.server_address[1]}"

    def begin(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        self.assertFalse(app.exception)
        app.button(key="offline_setup_from_engine").click().run()
        self.assertFalse(app.exception)
        self.assertEqual([tab.label for tab in app.tabs], ["Windows", "macOS", "Linux"])
        return app

    def go_to_check(self, app):
        app.radio(key="offline_setup_step").set_value(3).run()
        self.assertFalse(app.exception)
        return next(button for button in app.button if button.label == "Check connection")

    def test_missing_model_then_select_installed_model_and_generate(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        app = self.begin()
        self.go_to_check(app).click().run()
        self.assertTrue(any("Model not installed" in item.value for item in app.warning))
        self.assertTrue(any("ollama pull llama3.2:1b" in item.value for item in app.get("code")))
        selector = app.selectbox(key="offline_setup_installed_model")
        self.assertEqual(selector.options, ["llama3.2:3b"])
        selector.select("llama3.2:3b").run()
        self.assertTrue(any("Connected" in item.value and "ms" in item.value for item in app.success))
        self.assertIn("llama3.2:3b", [item.value for item in app.text])
        next(item for item in app.button if item.label == "Back to LearnLens").click().run()
        app.button(key="load_demo_files").click().run()
        app.radio(key="study_step").set_value("Ask & Learn").run()
        app.button(key="ask_suggested").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(self.server.generated_with, ["llama3.2:3b"])

    def test_reports_unreachable_service(self):
        self.server.server_close()
        app = self.begin()
        self.go_to_check(app).click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Ollama not found" in item.value for item in app.error))

    def test_hosted_guide_does_not_probe_ollama(self):
        self.env["LEARNLENS_ENV"] = "hosted"
        with patch.object(OllamaLocalAI, "status", side_effect=AssertionError("unexpected localhost request")):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
            app.radio(key="ai_mode").set_value(OFFLINE).run()
            app.button(key="offline_setup_from_engine").click().run()
            self.assertTrue(self.go_to_check(app).proto.disabled)
        self.assertFalse(app.exception)


class OllamaAddressTests(unittest.TestCase):
    def test_rejects_unsafe_urls(self):
        for url in (
            "https://ollama.example.com",
            "http://10.0.0.8:11434",
            "http://169.254.169.254/latest/meta-data",
            "http://[fd00::1]:11434",
            "http://127.0.0.1@ollama.example.com:11434",
            "http://@localhost:11434",
            "http://localhost:abc",
            "http://localhost:65536",
            "http://localhost:0",
            "http://localhost:",
            "http://localhost:11434?",
            "http://localhost:11434#",
            "http://local\nhost:11434",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OllamaLocalAI(host=url)

    def test_accepts_local_and_docker_ports(self):
        for url in ("http://localhost:32768", "http://[::1]:11434/", "http://host.docker.internal:11434"):
            with self.subTest(url=url):
                self.assertEqual(OllamaLocalAI(host=url).host, url.rstrip("/"))

    def test_implicit_latest_selects_installed_tag(self):
        self.assertEqual(resolve_installed_model("llama3.2", ["llama3.2:latest"]), "llama3.2:latest")


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ))
        self.enterContext(patch("dotenv.load_dotenv"))
        self.client = self.enterContext(patch("local_ai.OllamaLocalAI")).return_value
        self.client.model = "llama3.2:1b"
        self.run_command = self.enterContext(patch("run_local.subprocess.run", return_value=SimpleNamespace(returncode=0)))
        self.confirm = self.enterContext(patch("builtins.input"))

    def test_missing_model_declined_never_downloads_or_launches(self):
        self.client.status.return_value = {"available": True, "model_installed": False}
        self.confirm.return_value = "n"
        self.assertEqual(launch("ollama"), 1)
        self.run_command.assert_not_called()

    def test_start_service_pull_after_confirmation_and_launch_locally(self):
        self.client.status.side_effect = [
            {"available": False},
            {"available": True, "model_installed": False},
            {"available": True, "model_installed": True},
        ]
        self.confirm.return_value = "yes"
        server = Mock()
        server.poll.return_value = None
        with patch("run_local.subprocess.Popen", return_value=server) as start, patch("run_local.time.sleep"):
            self.assertEqual(launch("ollama"), 0)
        start.assert_called_once()
        self.assertEqual(start.call_args.args[0], ["ollama", "serve"])
        self.assertEqual(self.run_command.call_args_list[0].args[0], ["ollama", "pull", "llama3.2:1b"])
        self.assertIn("streamlit", self.run_command.call_args_list[1].args[0])
        self.assertIn("127.0.0.1", self.run_command.call_args_list[1].args[0])
        self.assertEqual(os.environ["LEARNLENS_START_OFFLINE"], "1")
        server.terminate.assert_called_once()

    def test_existing_model_starts_without_confirmation(self):
        self.client.status.return_value = {"available": True, "model_installed": True}
        self.assertEqual(launch("ollama"), 0)
        self.confirm.assert_not_called()
        self.run_command.assert_called_once()
