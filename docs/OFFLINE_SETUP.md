# Run LearnLens with Ollama on your computer

Run both LearnLens and Ollama on the same computer. On a hosted LearnLens page,
choose **Offline - Llama (local)** and open **Set up offline model** for the
same instructions. Open the local LearnLens URL to use the model.

## 1. Install Ollama

| System | Installation |
| --- | --- |
| Windows | Download and run OllamaSetup.exe. Start Ollama from the Start menu. [Ollama for Windows](https://ollama.com/download/windows) |
| macOS | Download the app, move it to Applications, and run `open -a Ollama`. [Ollama for macOS](https://ollama.com/download/mac) |
| Linux | Run `curl -fsSL https://ollama.com/install.sh \| sh`. [Ollama for Linux](https://docs.ollama.com/linux) |

Check the install with `ollama --version`. Use `ollama list` to see installed
models. If the service is stopped, run `ollama serve` in a separate terminal.

## 2. Choose a model

The bundled wizard provides copyable commands. These RAM figures are planning
estimates for LearnLens and Ollama together. Long prompts, GPU offload, and
other running apps change memory use.

| Command | Approximate download | Suggested system RAM |
| --- | ---: | ---: |
| `ollama pull llama3.2:1b` | 1.3 GB | 4 GB or more |
| `ollama pull llama3.2:3b` | 2.0 GB | 8 GB or more |
| `ollama pull llava:7b` for optional image Q&A | 4.7 GB | 16 GB for CPU-only use |

[Ollama Llama 3.2 tags](https://ollama.com/library/llama3.2/tags) · [Ollama LLaVA 7B](https://ollama.com/library/llava:7b)

## 3. Start LearnLens

From the LearnLens folder, run `.\run_local.ps1` on Windows or
`./run_local.sh` on macOS and Linux. The launcher creates or reuses `.venv`,
installs the core app packages as needed, starts Ollama when necessary, asks
before pulling a missing model, and opens the local Streamlit service in
Offline mode. Visit [localhost port 8501](http://localhost:8501).

### Manual Python setup

Use Python 3.12. For Windows commands, see
[Windows installation](../INSTALLATION_WINDOWS.md). On macOS or Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
LEARNLENS_START_OFFLINE=1 .venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
```

Install `requirements-local.txt` in the same virtual environment for OCR,
video transcription, and local evaluation. Set local defaults in `.env`.

```dotenv
LEARNLENS_ENV=local
OLLAMA_HOST=http://127.0.0.1:11434
LEARNLENS_OLLAMA_MODEL=llama3.2:1b
```

### Docker

On Docker Desktop, start Ollama on the host and run `docker compose up --build`.
The container uses `http://host.docker.internal:11434` and starts in Offline
mode. On a native Linux Docker engine, keep Ollama on loopback and use host
networking so the container can reach it:

```bash
docker build --build-arg INSTALL_LOCAL_DEPS=true -t learnlens-local .
docker run --rm --network host -e PORT=8501 -e LEARNLENS_ENV=local \
  -e LEARNLENS_START_OFFLINE=1 -e OLLAMA_HOST=http://127.0.0.1:11434 learnlens-local \
  streamlit run app.py --server.address=127.0.0.1 --server.port=8501 --server.headless=true
```

## 4. Check the connection

In the local app, choose **Settings → Set up offline model → Check connection**.
The check reports whether Ollama is reachable, whether the selected model is
installed, and how long it took to list the models. The selector reads model
names from the running Ollama service. A selection lasts for the current
browser session. Set `LEARNLENS_OLLAMA_MODEL` in `.env` for a lasting default.

If the check fails, open **Troubleshooting** in the wizard for port, firewall,
Docker, model-name, and memory guidance.

## Connection design

| Route | Shipped behavior |
| --- | --- |
| Local LearnLens and local Ollama | Supported with the launchers, manual Python commands, and Docker configuration. |
| Hosted LearnLens through a tunnel | Omitted. A public tunnel would require authenticated ingress and protections for outbound requests and DNS changes. Ollama's local API assumes no authentication. |
| Hosted page calling the browser's loopback | Omitted. It would require a browser-side client and per-origin allowances, with behavior dependent on browser local-network permissions. |

[Ollama API authentication](https://docs.ollama.com/api/authentication) · [Ollama origin and host settings](https://docs.ollama.com/faq)

## Verification for Phase 4

Chromium on Linux exercised the local wizard from installation guidance to a
cited answer. A real loopback HTTP connection carried Ollama-compatible
responses from a test fixture. The model names and connection latency in the
screenshots came from that fixture. The hosted screen was checked with the
same test service running, and the hosted app left its connection check disabled.

| Step or state | Evidence |
| --- | --- |
| Windows tab with the installer and version check | Screenshot |
| Model sizes and copyable pull commands | Screenshot |
| Local terminal commands and settings | Screenshot |
| Service stopped | Screenshot |
| Selected model missing | Screenshot |
| Installed model selected and connected | Screenshot |
| Hosted mode points the learner to the local app | Screenshot |

The POSIX wrapper and PowerShell 7.5.4 wrapper both passed argument and exit-code
checks on Linux. Automated launcher tests exercised starting a stopped service,
declining a pull, confirming a pull, and starting with a model already present.
URL tests rejected public HTTPS URLs, private and link-local addresses, user
information, and malformed ports. The local and Docker bridge URLs passed.

```text
python -m pytest -q -rs
70 passed, 2 skipped, 1 warning, 23 subtests passed in 30.77s
```

The skips cover optional TensorFlow experiments. Native Windows installation,
a live Ollama model pull and inference, and a Docker container run remain
unverified.
