# LearnLens model cards

## Text generation

| Mode | Default | Use and data |
| --- | --- | --- |
| Offline | `llama3.2:1b` via Ollama | Local tutor answers, practice, grading, and tags use retrieved text and relevant learner preferences. A different installed model can be selected in the offline wizard. |
| Online | `gemini-2.5-flash` via Google Gemini | The same text workflows use the Gemini API. Relevant source passages and prompts are sent to Google. |
| Auto | Gemini with local Ollama fallback | Local installations use a configured online engine when available and can fall back to Ollama. Hosted installations start in Online mode. |

The evidence check can refuse unsupported questions before any generation.
Model output can still be incorrect. When an answer omits citations, LearnLens
adds the retrieved source list. That list does not establish attribution for
each sentence. Live Gemini and live native-Windows Ollama quality have not
been measured for the current branch.

## Vision and transcription

| Model | Runtime | Limits |
| --- | --- | --- |
| `llava:7b` | Optional local Ollama vision model for image Q&A | Requires an installed vision model. The text tutor uses extractable material text. |
| Faster-Whisper `tiny` | Local timestamped speech transcription with optional CUDA and CPU fallback | Accuracy depends on recording quality, language, and model size. The first run can download weights. Hosted deployments keep this feature local-only. |

See the [hosted verification](docs/phase3_verification.md) for the measured
sample transcription and the [offline guide](docs/OFFLINE_SETUP.md) for setup.

## Retrieval and recommendations

Feature hashing maps token and bigram occurrences to 768 deterministic
dimensions. BM25-style lexical scores complement the vector score. The tutor
uses lexical evidence, so paraphrases and unfamiliar vocabulary can be missed.

Video retrieval uses contextual search terms, public YouTube metadata, and a
transparent ranking function. Its [offline evaluation](docs/YOUTUBE_RECOMMENDATIONS.md#evaluation)
found a duration-fit gain and lower precision@5. Live ranking quality remains
unmeasured.

## Experimental predictors

Optional local DNN and LSTM baselines run after data-readiness checks.
Their outputs and synthetic learner simulations are exploratory evidence.
