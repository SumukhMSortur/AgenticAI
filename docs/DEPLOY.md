# Deploy LearnLens

Both hosted configurations run the text tutor with Gemini. The hosted app can
index PDFs and PowerPoint files, show cited answers, and run adaptive practice
without an Ollama service.

## Configuration

| Setting | Value or default |
| --- | --- |
| `LEARNLENS_ENV` | `hosted` |
| `GEMINI_API_KEY` | Your Google AI Studio key |
| `LEARNLENS_GEMINI_MODEL` | `gemini-2.5-flash` |
| `LEARNLENS_GEMINI_TIMEOUT_MS` | `15000` milliseconds per hosted Gemini request |
| `LEARNLENS_GEMINI_SESSION_LIMIT` | `50` Gemini generation attempts per browser session. Use `0` to disable the cap. |

Configure credentials in the host's secret settings. The per-session cap counts
tutor, quiz, verification, and other generation requests, including failed
requests that reached the provider. It does not replace your Google project's
quota or billing limits.

## Streamlit Community Cloud

1. Open the [Community Cloud workspace](https://share.streamlit.io/) and create an app from an existing GitHub repository.
2. Select the LearnLens repository and the branch containing this phase. Set the main file path to `app.py`.
3. Open **Advanced settings** and choose **Python 3.12**. Paste the values from [the secrets example](../.streamlit/secrets.toml.example) into **Secrets**, replacing the example key with your own.
4. Deploy. Community Cloud installs Python runtime dependencies from `requirements.txt` and the Cairo system library from `packages.txt`.
5. Open the app sidebar, choose **Settings**, and click **Check Gemini connection**. Load the sample files, ask the suggested k-means question, open a citation, and submit one practice answer.

[Community Cloud deployment steps](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Secret settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

## Hugging Face Docker Spaces

1. Create a new Hugging Face Space, choose **Docker**, and select CPU Basic hardware if available for your account.
2. Put the contents of the LearnLens branch at the root of the Space repository. Keep the Docker SDK and port metadata in the repository README. The Dockerfile listens on port `8501` and runs as UID 1000.
3. In the Space settings, add `GEMINI_API_KEY` as a **Secret**. Add any model, timeout, or session cap overrides as **Variables**. The image defaults to hosted mode.
4. After the Space starts, run the same connection check and sample exercise described above.

[Docker Spaces documentation](https://huggingface.co/docs/hub/spaces-sdks-docker) · [Space hardware and account availability](https://huggingface.co/docs/hub/spaces-overview)

## Run the hosted configuration locally

Install the Cairo system library from `packages.txt` on Debian or Ubuntu, then
run the same Python dependency set as the hosts.

```bash
python3.12 -m venv .venv-hosted
. .venv-hosted/bin/activate
python -m pip install -r requirements.txt
LEARNLENS_ENV=hosted python -m streamlit run app.py
```

Supply the key through your environment or a local `.streamlit/secrets.toml`
based on the example. For a local Docker run, pass the existing environment
variable into the container.

```bash
docker build -t learnlens-hosted .
docker run --rm -p 8501:8501 -e GEMINI_API_KEY learnlens-hosted
```

## Resource use and hosted limits

The hosted dependency set excludes the local speech, RAGAS, PyTorch, and
TensorFlow runtimes. See the [Phase 3 verification](phase3_verification.md) for
single-session memory, sample transcription measurements, and the scope of
the smoke tests.

| Feature | Community Cloud and Docker Spaces |
| --- | --- |
| PDF and PowerPoint text, cited tutoring, adaptive practice | Available with a working Gemini configuration |
| Video transcription, image Q&A, built-in OCR | Run the local version |
| RAGAS, local evaluation, and model experiments | Run the local version |
| Offline inference | Run LearnLens and Ollama on your own computer |
| Video recommendations | Optional YouTube Data API key. Without a key, the app shows curated links or a basic search. |
| Learner progress | Scoped to each browser session. Download a JSON backup from the sidebar before closing the session. |

Uploaded documents are indexed by the app. Online mode sends questions and
relevant excerpts to Google. See the [privacy guide](../PRIVACY.md) before
using the app with material that has sharing restrictions.

To enable video recommendations, set `YOUTUBE_API_KEY` in the host's secret settings. See the [recommendation guide](YOUTUBE_RECOMMENDATIONS.md) for the session limit and quota.

The hosted app checks the expanded size of PowerPoint archives (256 MiB limit) before parsing. Split oversized decks or use the local app. The [end-to-end checklist](e2e_checklist.md) describes the launch and verification steps.
