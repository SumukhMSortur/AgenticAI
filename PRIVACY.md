# Privacy and Data Handling

## Local and online inference

LearnLens extracts PDF and PowerPoint content and builds its search index on
the machine running the app. **Offline - Llama (local)** uses Ollama on that
machine. Local Ollama endpoints are limited to loopback and the documented
Docker host bridge. Faster-Whisper transcription and Ollama image Q&A are
available in the local installation. Faster-Whisper may download a model
on first use.

**Online - Gemini** sends prompts to Google, including questions, relevant
material excerpts, and the context needed to personalize answers or generate
practice questions. **Auto** can use Gemini when a key is configured. The app
offers an Offline switch beside the online notice. In hosted mode, switching
to Offline pauses AI requests and shows how to run the app on your computer.

## YouTube recommendations

Choosing **Find videos** sends search terms based on the selected topic, doubt,
concepts, and learning preferences to the YouTube Data API. If model rewriting
is available, the active engine turns those fields into searches. Offline model
rewriting still runs locally. YouTube serves thumbnails for displayed results,
and the links open YouTube when selected. Search and video metadata are cached
in memory for 24 hours. Results use standard links and thumbnails.

## Learner progress and uploaded materials

Hosted browsers receive separate session profile IDs. Uploaded documents and
the chat run in the browser's active app session. Hosted knowledge tags stay
in session memory. The server may keep learner progress in SQLite during the
session. Hosted disk and browser sessions can expire, so use **Save or restore
progress** in the sidebar to download or import a JSON backup. The backup can
include quiz questions, answers, and source names.

In a local installation, `learnlens.db` holds learner profiles and cached video
transcript chunks, `knowledge_tags.json` caches topic tags, and
`evaluation_results.json` and `.csv` hold evaluation output. An existing
`learner_state.json` can be migrated locally. The default local profile is
`local`. Set `LEARNLENS_PROFILE_ID` for a separate local profile. API credentials
belong in environment variables or app secrets.

LearnLens uses anonymous session IDs. People with access to the host
filesystem or a downloaded, readable JSON backup can access those records.
