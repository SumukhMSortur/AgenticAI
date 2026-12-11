# Phase 3 verification

## Clean Linux environment

Installed `requirements.txt` in a fresh Python 3.12.16 virtual environment.
Streamlit 1.68.0, PyMuPDF 1.28.2, and Google Gen AI SDK 1.75.0 were installed.
Ollama, PyTorch, RAGAS, TensorFlow, and Faster-Whisper were absent.

```text
python -m pip check
No broken requirements found.

Streamlit hosted health: HTTP 200, ok
Docker shell commands, Space port, and secrets TOML: passed

python -m pytest -v tests/test_hosted_app.py tests/test_llm_router.py tests/test_persistence.py
16 passed, 7 subtests passed in 10.43s
Peak verification process RSS: 226.0 MiB
```

The measured process included the app test harness and local HTTP fixture.
Use the result as a single-process reference. Uploaded file size and
concurrent sessions change memory use.

| Hosted check | Result |
| --- | --- |
| Primary flow | PDF and slides indexed, a tutor answer showed a usable citation, and one adaptive question was generated, verified and answered correctly. |
| No Ollama | Hosted sessions selected Gemini. The test rejects any Ollama probe or generation attempt. |
| Gemini protocol | The real SDK sent three generation calls for the cited answer and quiz. Both quiz calls requested JSON. The configured model check also succeeded. |
| Missing key | The tutor told the operator to set `GEMINI_API_KEY`. It made zero provider requests. |
| Invalid key and quota | The tutor displayed distinct messages for a rejected key and exhausted quota. It made one request per attempt. |
| Session cap and privacy | The cap blocked further Gemini calls. The Offline switch prevented any additional Gemini request and showed local setup guidance. |
| Progress | Two independent browser sessions had distinct profile IDs and scores. JSON restore worked with an unavailable SQLite path. |

The Gemini SDK tests use a local HTTP fixture with a fixture key and keep the
actual SDK request path in the loop. Live Gemini responses, a Docker image build,
and deployments on either hosted service remain unverified here.

## Video transcription

Ran the bundled `hierarchical_clustering_lecture.mp4` through Faster-Whisper
Tiny (CPU, INT8, two available CPU cores, model files downloaded beforehand).
Cold model load and transcription took **3.90 s**, produced **17 segments**,
and peaked at **346.6 MiB RSS** in the standalone process. Hosted video stays
local-only because this measurement covers a standalone process and one video.
It leaves hosted concurrency, longer uploads, and model cold downloads unverified.

## Full local-dependency suite

```text
python -m pytest -q -rs
61 passed, 2 skipped, 1 warning, 7 subtests passed in 26.01s
```

The skips cover optional TensorFlow tests. The test environment also emitted
an upstream anyio compatibility warning with pytest 9.2.
