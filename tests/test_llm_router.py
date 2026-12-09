import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import streamlit as st

from llm_router import AUTO, OFFLINE, ONLINE, HybridClient, ProviderError, hosted_mode


class OfflineModel:
    def __init__(self):
        self.calls = []
        self.models = SimpleNamespace(generate_content=self.generate_content, generate_content_stream=self.stream)

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(text="local answer")

    def stream(self, **kwargs):
        self.calls.append(kwargs)
        yield "local "
        yield "stream"


class HybridClientTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        st.session_state.clear()
        self.offline = OfflineModel()

    def test_auto_falls_back_to_ollama_without_key(self):
        client = HybridClient(self.offline)
        result = client.models.generate_content(contents="source-grounded prompt")
        self.assertEqual(result.text, "local answer")
        self.assertEqual(client.last_backend, "ollama")
        self.assertEqual(len(self.offline.calls), 1)

    def test_offline_never_calls_gemini(self):
        os.environ["GEMINI_API_KEY"] = "fixture-key"
        st.session_state.ai_mode = OFFLINE
        client = HybridClient(self.offline)
        with patch.object(client.online, "_request") as request:
            result = client.models.generate_content(contents="source-grounded prompt")
        request.assert_not_called()
        self.assertEqual(result.text, "local answer")

    def test_local_online_mode_falls_back_after_a_transport_failure(self):
        os.environ["GEMINI_API_KEY"] = "fixture-key"
        st.session_state.ai_mode = ONLINE
        client = HybridClient(self.offline)
        with patch("google.genai.Client", side_effect=httpx.ConnectError("unreachable")):
            result = client.models.generate_content(contents="source-grounded prompt")
        self.assertEqual(result.text, "local answer")
        self.assertIn("local Ollama", st.session_state.fallback_notice)

    def test_auto_sets_three_second_timeout_and_one_attempt(self):
        os.environ["GEMINI_API_KEY"] = "fixture-key"
        st.session_state.ai_mode = AUTO
        client = HybridClient(self.offline)
        with patch("google.genai.Client", side_effect=httpx.ReadTimeout("deadline")) as sdk:
            result = client.models.generate_content(contents="source-grounded prompt")
        self.assertEqual(result.text, "local answer")
        sdk.assert_called_once()
        options = sdk.call_args.kwargs["http_options"]
        self.assertEqual(options.timeout, 3000)
        self.assertEqual(options.retry_options.attempts, 1)

    def test_hosted_mode_detects_space_and_allows_explicit_local_setting(self):
        os.environ["SPACE_ID"] = "owner/demo"
        self.assertTrue(hosted_mode())
        os.environ["LEARNLENS_ENV"] = "local"
        self.assertFalse(hosted_mode())

    def test_hosted_without_key_does_not_fall_back(self):
        client = HybridClient(self.offline, hosted=True)
        self.assertEqual(client.mode(), ONLINE)
        with self.assertRaisesRegex(ProviderError, "Set GEMINI_API_KEY"):
            client.models.generate_content(contents="source-grounded prompt")
        self.assertEqual(self.offline.calls, [])

    def test_hosted_offline_does_not_call_a_provider(self):
        os.environ["GEMINI_API_KEY"] = "fixture-key"
        st.session_state.ai_mode = OFFLINE
        client = HybridClient(self.offline, hosted=True)
        with patch.object(client.online, "_request") as request:
            with self.assertRaisesRegex(ProviderError, "on your computer"):
                client.models.generate_content(contents="source-grounded prompt")
        request.assert_not_called()
        self.assertEqual(self.offline.calls, [])

    def test_stream_falls_back_before_receiving_text(self):
        os.environ["GEMINI_API_KEY"] = "fixture-key"
        client = HybridClient(self.offline, hosted=False)

        def unavailable(*args, **kwargs):
            yield ""
            raise ProviderError("timeout", "Gemini timed out")

        with patch.object(client.online, "stream", side_effect=unavailable):
            self.assertEqual(list(client.models.generate_content_stream(contents="prompt")), ["local ", "stream"])
        self.assertEqual(client.last_backend, "ollama")
        self.assertEqual(len(self.offline.calls), 1)

    def test_stream_never_combines_engines_after_receiving_text(self):
        os.environ["GEMINI_API_KEY"] = "fixture-key"
        client = HybridClient(self.offline, hosted=False)

        def interrupted(*args, **kwargs):
            yield "first chunk"
            raise ProviderError("timeout", "Gemini timed out")

        with patch.object(client.online, "stream", side_effect=interrupted):
            stream = client.models.generate_content_stream(contents="prompt")
            self.assertEqual(next(stream), "first chunk")
            with self.assertRaisesRegex(ProviderError, "Gemini timed out"):
                next(stream)
        self.assertEqual(self.offline.calls, [])
        self.assertEqual(client.last_backend, "error")


if __name__ == "__main__":
    unittest.main()
