# End-to-end verification checklist

For a fixture-based check from the repository root:

```bash
python -m pytest -q tests/test_e2e.py tests/test_hosted_app.py tests/test_youtube_app.py tests/test_offline_setup.py tests/test_performance_smoke.py
```

For a manual check, start the [hosted setup](DEPLOY.md) with Gemini or use the
[local launcher](OFFLINE_SETUP.md). Use the sidebar's AI engine selector to
choose the mode you are testing.

| Step | What to check | Observed result |
| --- | --- | --- |
| 1. First load | **Add your material** shows one uploader and **Try with sample files**. | Pass in Chromium and AppTest. |
| 2. Sample upload | Choose **Try with sample files**. Expect two files, eight slides, and two pages. | Pass in Chromium and AppTest. |
| 3. Grounded answer | Continue to **Ask & Learn** and ask **What does k-means minimize?** Open a PDF or slide citation. | Pass with the fixture engine. Enter opened a citation and showed the passage in Chromium. |
| 4. Off-topic question | Ask **Who painted the Mona Lisa?** Expect the fixed refusal and no engine call. | Pass in Chromium and AppTest. AppTest checked the inference count. |
| 5. Practice | Start a question, submit one answer, then read the feedback, source, and next difficulty. | Pass with the fixture engine. AppTest checked the verifier call. |
| 6. Progress | Open **My Progress** and look for the score and recommended topic. Export and restore progress from the sidebar. | Progress passed in Chromium and AppTest. Export and restore passed in the hosted and persistence tests. |
| 7. Videos | Open the tutor's video panel or **Related videos** in My Progress. Check the ranked cards with a key and the labeled fallback without one. | Basic search passed in Chromium. Ranked cards, session cap, and cache reuse passed in AppTest with API-shaped responses. |
| 8. Offline setup | Open **Settings → Set up offline model → Check connection**. | Pass with a local HTTP fixture. Hosted AppTest verified that the wizard disables connection checks against the hosted machine. |

## Error paths

| Input or condition | Observed result |
| --- | --- |
| Empty PDF | App gives a file-specific empty-file message. Pass in Chromium and AppTest. |
| Corrupt PDF | App shows a readable retry or replacement message. Pass in Chromium and AppTest. |
| Unsupported text file | Browser rejects it. A server-side test also checks injected unsupported files. Pass. |
| Large PowerPoint | A generated 160-slide deck indexed on the hosted path. The detailed report was deferred until requested. The archive-size helper rejected an ordinary deck when the test lowered its budget. Pass. |
| Gemini network failure | Tutor showed a retry message and saved no answer. Pass with a simulated connection error. |
| Missing or invalid Gemini key | Tutor showed distinct configuration errors. Pass against the hosted fixture. |

## Accessibility

Chromium checked first load, tutor, practice feedback, and the phone-width
tutor with axe-core WCAG A/AA rules. There were zero automatic violations in
those views. First load had one incomplete ARIA check on Streamlit's native
upload drop zone, where a presentation role has an ARIA label.

Enter opened the native file chooser and the selected 20-slide deck became
searchable. Enter also opened a tutor citation. The phone-width tutor measured
390 pixels for both viewport and document widths. A screen-reader review of the
drop zone remains open.

Repeat the checklist with live credentials on the target deployment to verify
real provider behavior and latency. See the [final report](FINAL_REPORT.md) for
the status of each phase.
