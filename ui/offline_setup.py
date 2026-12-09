"""In-app setup for running LearnLens with a local Ollama model."""

from __future__ import annotations

import streamlit as st

from local_ai import DEFAULT_HOST, resolve_installed_model

STEPS = ("Install Ollama", "Download models", "Start LearnLens locally", "Check connection")
REPOSITORY = "https://github.com/FFrahul/LearnLens/tree/feature/learnlens-2.0"


def render_offline_setup(hosted, host, model, status, probe):
    st.header("Set up offline model")
    st.button("Back to LearnLens", on_click=_close_setup)

    if hosted:
        st.info("Install Ollama and run LearnLens on the same computer. This hosted page cannot check the Ollama service on your computer.")

    step = st.radio(
        "Setup step", range(len(STEPS)), key="offline_setup_step",
        format_func=lambda index: f"{index + 1}. {STEPS[index]}", horizontal=True,
    )
    st.subheader(STEPS[step])
    if step == 0:
        _render_install()
    elif step == 1:
        _render_models()
    elif step == 2:
        _render_start(host if not hosted else DEFAULT_HOST, model)
    else:
        _render_connection(hosted, model, status, probe)

    back, forward = st.columns(2)
    with back:
        if step > 0:
            st.button("Previous step", on_click=_set_step, args=(step - 1,))
    with forward:
        if step + 1 < len(STEPS):
            st.button("Next step", type="primary", on_click=_set_step, args=(step + 1,))

    with st.expander("Troubleshooting"):
        st.markdown("""
- **Port already in use.** If Ollama is already running, use `ollama list`. If another service uses port 11434, stop it or configure the same alternate port for Ollama and LearnLens.
- **Firewall.** Allow Ollama on the local computer. Keep port 11434 off the public internet.
- **Docker.** On Docker Desktop, use `http://host.docker.internal:11434` from the container. On Linux, host networking lets the container use the host's loopback address.
- **Model name mismatch.** Use the full name and tag from `ollama list`, or select an installed model in **Check connection**.
- **Out of memory.** Free memory by closing other apps or switch to `llama3.2:1b`. Image models need more memory than the smaller text models.
        """)


def _close_setup():
    st.session_state.offline_setup_open = False
    return_step = st.session_state.pop("offline_setup_return_step", None)
    if return_step is not None:
        st.session_state.study_step = return_step


def _set_step(step):
    st.session_state.offline_setup_step = step


def _render_install():
    windows, mac, linux = st.tabs(["Windows", "macOS", "Linux"])
    with windows:
        st.link_button("Download Ollama for Windows", "https://ollama.com/download/windows")
        st.write("Run OllamaSetup.exe, then open Ollama from the Start menu. In a new PowerShell window, check the install.")
        st.code("ollama --version", language="powershell")
    with mac:
        st.link_button("Download Ollama for macOS", "https://ollama.com/download/mac")
        st.write("Move Ollama to Applications and open it. Then check the install in Terminal.")
        st.code("open -a Ollama\nollama --version", language="bash")
    with linux:
        st.link_button("Ollama for Linux", "https://ollama.com/download/linux")
        st.code("curl -fsSL https://ollama.com/install.sh | sh\nollama --version", language="bash")


def _render_models():
    st.write("Choose a starting model based on your computer's RAM. These are planning estimates for LearnLens and Ollama together.")
    st.markdown("""
| Model | Download | Suggested system RAM |
| --- | ---: | ---: |
| `llama3.2:1b` | ~1.3 GB | 4 GB or more |
| `llama3.2:3b` | ~2.0 GB | 8 GB or more |
    """)
    st.code("ollama pull llama3.2:1b", language="bash")
    st.code("ollama pull llama3.2:3b", language="bash")
    st.link_button("See Llama 3.2 model sizes", "https://ollama.com/library/llama3.2")
    with st.expander("Optional image Q&A"):
        st.write("LLaVA 7B adds a download of about 4.7 GB. Allow roughly 16 GB system RAM when running it without a dedicated GPU.")
        st.code("ollama pull llava:7b", language="bash")


def _render_start(host, model):
    st.write("Check the installed models. If Ollama is stopped, run the service in a separate terminal.")
    st.code("ollama list", language="bash")
    st.code("ollama serve", language="bash")
    st.link_button("Get the LearnLens project files", REPOSITORY)
    windows, unix, docker = st.tabs(["Windows", "macOS / Linux", "Docker Desktop"])
    with windows:
        st.code(".\\run_local.ps1", language="powershell")
    with unix:
        st.code("./run_local.sh", language="bash")
    with docker:
        st.code("docker compose up --build", language="bash")
        st.link_button("Linux Docker and manual setup", REPOSITORY.replace("/tree/", "/blob/") + "/docs/OFFLINE_SETUP.md")
    st.write("Run the command from the LearnLens folder, then open the local URL printed in the terminal.")
    st.caption("For the plain Python setup, put these settings in a local .env file.")
    st.code(f"OLLAMA_HOST={host}\nLEARNLENS_OLLAMA_MODEL={model}", language="dotenv")


def _render_connection(hosted, model, status, probe):
    if hosted:
        st.write("Open your local LearnLens app and repeat this step to run the connection check.")
        st.button("Check connection", disabled=True)
        return

    if st.button("Check connection", type="primary"):
        st.session_state.offline_setup_connection = probe()
    result = st.session_state.get("offline_setup_connection")
    installed = (result if result is not None else status).get("installed_models", [])
    resolved = resolve_installed_model(model, installed)
    if installed:
        st.selectbox(
            "Installed Ollama model", installed,
            index=installed.index(resolved) if resolved else None,
            key="offline_setup_installed_model", on_change=_select_model,
        )

    if result is None:
        st.caption("Check whether the local service is running and the selected model is installed.")
    elif not result["available"]:
        st.error("Ollama not found. Start Ollama or run ollama serve in another terminal, then check again.")
    elif resolved is None:
        st.warning(f"Model not installed: {model}. Choose an installed model above or pull this one.")
        st.code(f"ollama pull {model}", language="bash")
    else:
        st.success(f"Connected · {result['latency_ms']:.0f} ms to list models")
        st.write("Installed models")
        st.text(", ".join(result["installed_models"]))


def _select_model():
    st.session_state.selected_ollama_model = st.session_state.offline_setup_installed_model
