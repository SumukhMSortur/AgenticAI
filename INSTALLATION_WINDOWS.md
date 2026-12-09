# Install LearnLens on Windows

Install Python 3.12 and [Ollama for Windows](https://ollama.com/download/windows).
Run OllamaSetup.exe, open Ollama from the Start menu, and open a new PowerShell
window in the LearnLens folder.

## Quick start

```powershell
.\run_local.ps1
```

The launcher creates or reuses `.venv`, installs the core Python packages as
needed, checks Ollama, and asks before downloading a missing model. It starts
LearnLens in Offline mode on [localhost port 8501](http://localhost:8501).
In the app, open **Settings → Set up offline model → Check connection** and
select a model from the detected list.

If Windows blocks the script, run `py -3 run_local.py` from the project folder
or use the manual instructions below.

## Manual setup

Start Ollama from the Start menu. If the service is stopped, run `ollama serve`
in a separate terminal. Then run these commands in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama list
ollama pull llama3.2:1b
$env:LEARNLENS_START_OFFLINE = "1"
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

The pull downloads about 1.3 GB. If you already have a model, use its exact name
and tag from `ollama list` with `LEARNLENS_OLLAMA_MODEL` in an optional local
`.env` file. For OCR, video transcription, and local evaluation, install
`requirements-local.txt` in the same virtual environment. Image Q&A uses the
separate `llava:7b` model.

## Docker Desktop

Start Ollama on Windows, pull the chosen text model, then run:

```powershell
docker compose up --build
```

Compose connects to Ollama at `host.docker.internal:11434`. If the app's host
port is occupied, set `$env:LEARNLENS_PORT = "8502"` before starting Compose.

For the OS-specific setup and connection troubleshooting, see the
[offline guide](docs/OFFLINE_SETUP.md).

After starting the app, use the [learning-flow checklist](docs/e2e_checklist.md) to test a cited answer, practice, and the local connection.
