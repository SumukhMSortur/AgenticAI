# LearnLens final verification report

Phase 6 hardened uploads, updated the documentation, and verified the guided
study flow. The overall acceptance gate remains open for the items below.
Verification ran on Linux with Python 3.12.16 and Chromium. Gemini, Ollama, and
YouTube behavior on the main flow was tested with fixtures.

## Work by phase

| Phase | Result | Evidence |
| --- | --- | --- |
| 0 · Audit | The starting branch included a legacy milestone audit. Before captures and comparable browser timings are available. | [Legacy milestone audit](../MILESTONE_0_1_AUDIT.md) · Before first load |
| 1 · Speed | Indexing uses local feature vectors. Detailed PDF and PowerPoint reports are now built on demand. The bundled deck has an offline performance smoke test. | [Timing table](#measured-timings) · [Performance test](../tests/test_performance_smoke.py) |
| 2 · Guided UI | Four-step learning flow, sample materials, persistent session chat, expandable citations, practice, and progress. First-load controls went from nine to five. | [UX walkthrough](ux_walkthrough.md) |
| 3 · Hosted mode | Gemini default, per-session profiles, progress export and restore, request limits, and hosted configuration. | [Hosted verification](phase3_verification.md) · [Deployment guide](DEPLOY.md) |
| 4 · Offline setup | Install and model wizard, connection states, installed-model selector, and local launchers. | [Offline guide](OFFLINE_SETUP.md) · Connection screenshot |
| 5 · Video recommendations | Contextual search and ranking, a 24-hour cache, per-session caps, and labeled fallbacks. The 15-case catalog comparison found a duration-fit improvement and a precision@5 decrease. | [Evaluation and ranking](YOUTUBE_RECOMMENDATIONS.md#evaluation) |
| 6 · Hardening | Empty and unsupported upload messages, PowerPoint archive-size budget, recoverable errors, and end-to-end smoke coverage. | [Checklist](e2e_checklist.md) · [Test output](#test-output) |

## Measured timings

Medians of three Chromium runs per revision on the same machine and files.
The baseline was commit `aca3218`. Upload timing ran from attaching the file
to the UI displaying its ready state. The 20-slide deck and 10-page PDF were
generated from the sample material for a controlled comparison.

| Browser measurement | Baseline | Phase 6 |
| --- | ---: | ---: |
| Bundled 8-slide deck to ready | 0.938 s | 0.253 s |
| Generated 20-slide deck to ready | 1.128 s | 0.238 s |
| Generated 10-page PDF to ready | 1.417 s | 0.841 s |
| Question submission to complete visible answer, loopback fixture | 0.490 s | 0.199 s |

The visual ready markers differed between the two UIs. The baseline showed
its file-specific Ask control, and the current revision showed **Ready to ask
questions**. The answer timing used a loopback fixture and includes UI work.
The Phase 6 revision rendered the complete answer together. The follow-up
streaming check below measures visible partial text separately.

## Follow-up: tutor streaming

The guided tutor now streams through Gemini or Ollama and shows retrieved
sources before the first text arrives. A Chromium run used an Ollama-compatible
fixture that waited for the browser to observe the source controls before
sending the first chunk, then paused again before completing the answer.
Sources were visible at **0.263 s** and partial text at **0.321 s** after
submission in this fixture run. An interrupted stream cleared its partial
text, and the off-topic test made no provider request.

The hosted HTTP fixture exercised the real Gemini SDK streaming parser.
After this change, the full suite passed 91 tests with 2 optional TensorFlow
skips. A separate clean hosted run passed 13 tests. Production first-token
latency remains unmeasured for both providers.
Streaming screenshot

## Phase 6 test output

```text
python -m pytest -q -rs
86 passed, 2 skipped, 1 warning, 26 subtests passed in 45.01s

Fresh hosted environment: hosted app, router, persistence, and E2E suites
21 passed, 10 subtests passed
python -m pip check
No broken requirements found.

python -m compileall -q app.py *.py ingestion extraction_report scripts tests ui visuals
Passed

ruff check --isolated --select E4,E7,E9,F .
All checks passed!
```

The two skips require optional TensorFlow. An upstream anyio warning was
emitted with pytest 9.2. The repository has no Ruff or pre-commit configuration.
The lint run above covers parsing, import errors, and Pyflakes diagnostics.
A broader Ruff run also surfaced style and exception-handling findings outside
that rule set.

The checked-out tree and the available upstream branch at `aca3218` contain
no `mlops/` directory, MLOps pipeline tests, or GitHub Actions workflow.
The 11 MLOps tests listed in the brief could not be run. A tracked-text scan
found zero matches for Google API keys, GitHub personal access tokens in the
`ghp_` format, and PEM private-key headers.

## Screenshots

First load before · First load after · Cited answer · Practice feedback · Progress · Phone-width tutor

## Acceptance items still open

- **Phase 0.** The dedicated audit, stage-by-stage profiles for all three
  sample media types, provider timings, rerun counts, and evidence for three
  bottlenecks were never recorded for the specified baseline.
- **Phase 1.** The specified background enrichment, parallel extraction,
  per-file progress, bounded disk cache for extracted material, widget
  fragment isolation and retry backoff for tagging remain incomplete. The
  comparison measured upload and complete fixture responses. The live Gemini first-token and complete-answer
  targets and the general non-LLM click target remain unverified.
- **Phase 2.** Browser flow and phone layout passed. A first-time learner
  study, the under-one-minute path on a deployed instance, and the native
  uploader's screen-reader review remain open.
- **Phase 3.** A clean Linux runtime passed the Gemini SDK flow against an
  HTTP fixture. Valid live Gemini credentials, an actual Docker build, a
  public deployment, and free-tier transcription capacity remain unverified.
  Video transcription remains local.
- **Phase 4.** The wizard and wrappers were exercised through Linux and test
  fixtures. A native Windows model pull and inference, and Docker execution
  against the user's Ollama service, remain unverified.
- **Phase 5.** The app has API-shaped fixture coverage. The live 15-case
  comparison and manual review of live rankings require a configured YouTube
  key. Measured offline precision@5 was 13.3% versus 30.7% for the topic-only
  proxy. Mean duration fit was 0.661 versus 0.564. The results do not establish
  a ranking improvement.
- **Phase 6.** The MLOps suite referenced in the brief was absent. The
  application suite, fixture-backed end-to-end flow, and documented lint
  checks passed.

## Deploy checklist

- [ ] Make the reviewed branch available to the chosen host.
- [ ] Configure hosted mode and a real Gemini key using the [deployment guide](DEPLOY.md).
- [ ] Optionally configure a YouTube Data API key. Verify ranked results and labeled fallback behavior.
- [ ] Run the [end-to-end checklist](e2e_checklist.md) on the live app and record the first-use and response timings.
- [ ] Verify the [Windows launcher](../INSTALLATION_WINDOWS.md) with a real Ollama model. Verify the Docker runtime for the chosen host.
- [ ] Confirm progress export and restore through a fresh browser session. Review the [privacy description](../PRIVACY.md) before sharing the deployment.
