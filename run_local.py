"""Start a local LearnLens session from the Windows and Unix launchers."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    os.chdir(ROOT)
    ollama = shutil.which("ollama")
    if not ollama:
        print("Install Ollama from https://ollama.com/download, then open a new terminal.", file=sys.stderr)
        return 1

    if sys.argv[1:] == ["--launch"]:
        return launch(ollama)

    venv = ROOT / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    installed = subprocess.run(
        [str(python), "-c", "import streamlit, dotenv, pymupdf, pptx, numpy, PIL, google.genai, httpx"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if installed.returncode:
        subprocess.run([str(python), "-m", "pip", "install", "-r", "requirements.txt"], check=True)
    return subprocess.run([str(python), str(Path(__file__).resolve()), "--launch"]).returncode


def launch(ollama):
    from dotenv import load_dotenv

    from local_ai import OllamaLocalAI

    load_dotenv()
    os.environ["LEARNLENS_ENV"] = "local"
    os.environ["LEARNLENS_START_OFFLINE"] = "1"
    client = OllamaLocalAI()
    status = client.status()
    server = None
    try:
        if not status["available"]:
            print("Starting local Ollama…", flush=True)
            server = subprocess.Popen([ollama, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            deadline = time.monotonic() + 8
            while not status["available"] and time.monotonic() < deadline:
                time.sleep(0.25)
                status = client.status()
            if not status["available"]:
                print("Ollama did not start. Run ollama serve in another terminal to see the error.", file=sys.stderr)
                return 1

        if not status["model_installed"]:
            try:
                confirmation = input(f"Download {client.model} using Ollama? [y/N] ").strip().casefold()
            except EOFError:
                confirmation = ""
            if confirmation not in {"y", "yes"}:
                print("Download cancelled. Set LEARNLENS_OLLAMA_MODEL to an installed name from ollama list.")
                return 1
            if client.model.startswith("-"):
                print("Set LEARNLENS_OLLAMA_MODEL to a model name from Ollama.", file=sys.stderr)
                return 1
            if subprocess.run([ollama, "pull", client.model]).returncode:
                return 1
            if not client.status()["model_installed"]:
                print("The selected model was not found after the download. Check ollama list.", file=sys.stderr)
                return 1

        port = os.getenv("LEARNLENS_PORT", "8501")
        return subprocess.run([
            sys.executable, "-m", "streamlit", "run", "app.py",
            "--server.address", "127.0.0.1", "--server.port", port, "--server.headless", "true",
        ]).returncode
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"LearnLens could not start. {error}", file=sys.stderr)
        raise SystemExit(1) from None
