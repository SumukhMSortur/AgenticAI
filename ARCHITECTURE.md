# LearnLens architecture

LearnLens runs as a Streamlit application. Extraction and retrieval run on the
machine hosting it. The text engine can run on that machine via Ollama or on
Google's Gemini API.

```mermaid
flowchart TD
    Upload["PDF, PowerPoint or local transcript"] --> Index["Text, citations and lexical index"]
    Index --> Retrieval["Hybrid search and evidence check"]
    Retrieval --> Router["Gemini or local Ollama"]
    Router --> Study["Cited answer or verified practice"]
    Study --> Progress["Learner progress"]
    Study --> Video["YouTube search on request"]
```

## Runtime components

| Component | Role |
| --- | --- |
| `app.py`, `ui/` | Four-step study flow, file extraction, search orchestration, tutor, adaptive assessment, and offline setup |
| `ingestion/pipeline.py`, `extraction_report/` | Extraction helpers, hosted PowerPoint size check, and detailed reports on demand |
| `local_ai.py`, `llm_router.py` | Feature hashing, loopback Ollama and local transcription, Gemini requests and engine routing |
| `agent_workflow.py` | Query normalization and minimum-evidence gating |
| `persistence.py` | SQLite state, cached local video transcripts, and versioned JSON progress transfer |
| `youtube_recommendations.py`, `ui/video_recommendations.py` | Contextual queries, cached YouTube metadata, and relevance and duration ranking |
| `sequence_experiment.py`, `tensorflow_experiment.py` | Optional local model experiments with data-readiness checks |

## Retrieval and evidence

PDF text uses 1,200-character chunks with 200-character overlap. Slides and
transcript segments retain their original citations. A 768-dimensional local
feature vector and BM25-style text matching rank evidence. The guided tutor
retrieves up to six passages and checks their scores and overlap with meaningful
question terms before generation. Assessment has a second model check for
generated questions and a source-derived fallback for some cases.

The guided tutor shows retrieved passages before generation and displays text
deltas as the selected engine returns them. It adds retrieved citations when
the engine omits them. Completed answers enter chat history. An interrupted
stream clears the partial text and shows a retry message. Auto mode can switch
providers before any text has reached the learner. Practice and evaluation
continue to use complete responses.

## Local and hosted state

- Local installations use the `local` learner profile by default. Set
  `LEARNLENS_PROFILE_ID` for separate local profiles. Legacy JSON progress can
  be migrated into SQLite.
- Hosted installs use independent anonymous browser-session IDs. SQLite is
  best effort, and a JSON download lets learners carry progress to another
  session. Materials and chats belong to the active session.
- Video transcripts are keyed by file signature and Whisper model size.
  Hosted tags stay in session memory. YouTube search and video metadata caches
  expire after 24 hours.
- Local transcription, image Q&A, RAGAS, and experimental predictors are
  optional local features. The hosted runtime uses the smaller
  `requirements.txt` dependency set.
