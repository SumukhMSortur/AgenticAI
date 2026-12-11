"""Route text generation between Gemini and a local Ollama model."""

from __future__ import annotations

import os
from contextlib import closing, contextmanager
from types import SimpleNamespace

import streamlit as st

from local_ai import LocalAIError

MODES = [
    "Auto (recommended)",
    "Online - Gemini",
    "Offline - Llama (local)",
]
AUTO, ONLINE, OFFLINE = MODES


def setting(name, default=""):
    value = os.getenv(name)
    if value:
        return value
    try:
        return str(st.secrets.get(name, default))
    except FileNotFoundError:
        return default


def hosted_mode():
    deployment = setting("LEARNLENS_ENV").strip().casefold()
    return deployment == "hosted" or (not deployment and bool(os.getenv("SPACE_ID")))


def integer_setting(name, default, minimum, maximum):
    try:
        value = int(setting(name, str(default)))
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


class ProviderError(RuntimeError):
    """A safe message for a failed inference request."""

    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


class GeminiProvider:
    name = "gemini"

    def __init__(self, hosted):
        self.model = setting("LEARNLENS_GEMINI_MODEL", "gemini-2.5-flash")
        self.api_key = (setting("GEMINI_API_KEY") or setting("GOOGLE_API_KEY")).strip()
        self.timeout_ms = integer_setting("LEARNLENS_GEMINI_TIMEOUT_MS", 15000, 1000, 60000)
        self.request_limit = integer_setting("LEARNLENS_GEMINI_SESSION_LIMIT", 50 if hosted else 0, 0, 10000)

    def health(self, *, check_connection=False):
        if not self.api_key:
            return {"available": False, "message": "Gemini needs an API key. Set GEMINI_API_KEY in your app settings."}
        if check_connection:
            try:
                self._request(lambda client: client.models.get(model=self.model), min(3000, self.timeout_ms))
            except ProviderError as error:
                return {"available": False, "message": str(error)}
            return {"available": True, "message": "Gemini is reachable and the selected model is available."}
        return {"available": True, "message": "Gemini key configured. Connectivity is checked on the first request."}

    def _count_request(self):
        health = self.health()
        if not health["available"]:
            raise ProviderError("missing_key", health["message"])

        attempts = st.session_state.get("gemini_requests", 0)
        if self.request_limit and attempts >= self.request_limit:
            raise ProviderError("session_limit", "This session reached its Gemini request limit.")

        st.session_state["gemini_requests"] = attempts + 1

    def generate(self, contents, config, *, quick=False):
        from google.genai import types

        self._count_request()
        mime_type = config.get("response_mime_type") if isinstance(config, dict) else getattr(
            config, "response_mime_type", None
        )
        timeout_ms = min(3000, self.timeout_ms) if quick else self.timeout_ms
        response = self._request(
            lambda client: client.models.generate_content(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(temperature=0.2, response_mime_type=mime_type),
            ),
            timeout_ms,
        )
        answer = (response.text or "").strip()
        if not answer:
            raise ProviderError("empty", "Gemini returned no answer. Try rephrasing the question.")
        return SimpleNamespace(text=answer)

    def stream(self, contents, *, quick=False):
        from google.genai import types

        self._count_request()
        timeout_ms = min(3000, self.timeout_ms) if quick else self.timeout_ms
        complete = False
        with self._connection(timeout_ms) as client:
            chunks = client.models.generate_content_stream(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(temperature=0.2),
            )
            with closing(chunks):
                for chunk in chunks:
                    if chunk.text:
                        yield chunk.text
                    for candidate in chunk.candidates or ():
                        if candidate.finish_reason == types.FinishReason.STOP:
                            complete = True
        if not complete:
            raise ProviderError("incomplete", "Gemini stopped before the answer was complete. Please try again.")

    def _request(self, perform, timeout_ms):
        with self._connection(timeout_ms) as client:
            return perform(client)

    @contextmanager
    def _connection(self, timeout_ms):
        from google import genai
        from google.genai import types
        import httpx

        try:
            with genai.Client(
                api_key=self.api_key,
                vertexai=False,
                http_options=types.HttpOptions(
                    timeout=timeout_ms,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            ) as client:
                yield client
        except httpx.TimeoutException:
            raise ProviderError("timeout", "Gemini took too long to respond. Please try again.") from None
        except (httpx.TransportError, OSError):
            raise ProviderError("unavailable", "Gemini could not be reached. Please try again.") from None
        except genai.errors.APIError as error:
            code = error.code
            details = str(error).upper()
            if code == 429 or "RESOURCE_EXHAUSTED" in details:
                problem = ProviderError("quota", "Gemini's quota is temporarily exhausted. Please try again later.")
            elif code in (401, 403) or "API_KEY_INVALID" in details or "API KEY NOT VALID" in details:
                problem = ProviderError("invalid_key", "Gemini rejected the API key. Check GEMINI_API_KEY in your app settings.")
            elif code == 404:
                problem = ProviderError("model", "Gemini could not find the configured model. Check LEARNLENS_GEMINI_MODEL.")
            elif code in (408, 504):
                problem = ProviderError("timeout", "Gemini took too long to respond. Please try again.")
            else:
                problem = ProviderError("unavailable", "Gemini could not complete the request. Please try again.")
            raise problem from None


class OllamaProvider:
    name = "ollama"

    def __init__(self, client, model, health_check):
        self.client = client
        self.model = model
        self.health_check = health_check

    def health(self):
        if self.health_check is None:
            return {"available": False, "model_installed": False}
        return self.health_check()

    def generate(self, contents, config, *, quick=False):
        try:
            return self.client.models.generate_content(model=self.model, contents=contents, config=config)
        except Exception:
            raise ProviderError(
                "offline_unavailable",
                f"Local Ollama is unavailable. Start Ollama and make sure {self.model} is installed.",
            ) from None

    def stream(self, contents, *, quick=False):
        try:
            yield from self.client.models.generate_content_stream(model=self.model, contents=contents)
        except LocalAIError:
            raise ProviderError(
                "offline_unavailable",
                f"Ollama could not complete the answer. Check that Ollama is running with {self.model}, then retry.",
            ) from None


class HybridClient:
    """Maintain the app's existing client.models interface."""

    def __init__(self, offline_client, offline_model=None, *, hosted=None, offline_health=None):
        self.hosted = hosted_mode() if hosted is None else hosted
        self.online = GeminiProvider(self.hosted)
        offline_model = offline_model or setting("LEARNLENS_OLLAMA_MODEL", "llama3.2:1b")
        self.offline = OllamaProvider(offline_client, offline_model, offline_health if not self.hosted else None)
        self.gemini_model = self.online.model
        self.offline_model = self.offline.model
        self.last_backend = "none"
        self.models = SimpleNamespace(
            generate_content=self.generate_content,
            generate_content_stream=self.generate_content_stream,
        )

    def default_mode(self):
        if self.hosted:
            return ONLINE
        return OFFLINE if setting("LEARNLENS_START_OFFLINE") == "1" else AUTO

    def mode(self):
        return st.session_state.get("ai_mode", self.default_mode())

    def gemini_ready(self):
        return bool(self.online.api_key)

    def generate_content(self, model=None, contents=None, config=None, **kwargs):
        answer = "".join(self._route(contents, config, streaming=False))
        return SimpleNamespace(text=answer)

    def generate_content_stream(self, model=None, contents=None):
        yield from self._route(contents, None, streaming=True)

    def _route(self, contents, config, *, streaming):
        mode = self.mode()
        st.session_state.pop("fallback_notice", None)
        self.last_backend = "error"
        st.session_state["ai_backend_used"] = "error"
        online_error = None

        if mode != OFFLINE:
            quick = mode == AUTO and not self.hosted
            emitted = False
            try:
                with closing(self._chunks(self.online, contents, config, streaming, quick=quick)) as chunks:
                    for chunk in chunks:
                        emitted = True
                        yield chunk
                return
            except ProviderError as error:
                if emitted or self.hosted or (
                    mode == ONLINE and error.reason not in {"missing_key", "timeout", "unavailable"}
                ):
                    raise
                online_error = error

        if self.hosted:
            raise ProviderError(
                "hosted_offline",
                "Offline mode requires LearnLens and Ollama on your computer. Open the local setup guide in Settings.",
            )
        emitted = False
        try:
            with closing(self._chunks(self.offline, contents, config, streaming)) as chunks:
                for chunk in chunks:
                    emitted = True
                    yield chunk
        except ProviderError:
            if not emitted and online_error is not None and online_error.reason != "missing_key":
                raise online_error from None
            raise

        if online_error is not None and (mode == ONLINE or online_error.reason != "missing_key"):
            st.session_state["fallback_notice"] = "Gemini was unavailable. This response used local Ollama."

    def _chunks(self, provider, contents, config, streaming, *, quick=False):
        if streaming:
            emitted = False
            with closing(provider.stream(contents, quick=quick)) as chunks:
                for chunk in chunks:
                    if not emitted and not chunk.strip():
                        continue
                    emitted = True
                    yield chunk
            if not emitted:
                raise ProviderError("empty", "The engine returned no answer. Try rephrasing the question.")
        else:
            yield provider.generate(contents, config, quick=quick).text
        self.last_backend = provider.name
        st.session_state["ai_backend_used"] = provider.name
