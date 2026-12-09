# LearnLens Phase 2 UX walkthrough

Run LearnLens with a configured engine. The examples use the PDF and PowerPoint files bundled in `sample_materials/`.

1. Open LearnLens and choose **Try with sample files**. Wait for **2 files · 8 slides · 2 pages · Ready to ask questions**.
2. Choose **Continue to Ask & Learn**.
3. Choose **What does k-means minimize?** or type your own question and press Enter. Use **Topic** for a suggested question and **Answer level** to choose Simple, Medium, or Detailed.
4. Open a citation such as **kmeans_notes.pdf, Page 2** to read its passage. Tab to the citation and press Enter to do this with a keyboard.
5. Open **Practice** and choose **Start practice**. Select an answer and submit it. Check the explanation, source, and next difficulty.
6. Open **My Progress** to see your practice results and which topic to review next. **Related videos** has curated links where available and a basic search.
7. Return to **Ask & Learn**. The conversation is still there. To reopen the first-run guide after dismissing it, expand the sidebar and choose **Help**.

For your own files, drag a PDF, PowerPoint, or supported lecture video onto the same drop zone. A drag-and-drop upload takes two app interactions from the drop to an answer after typing a question. Choose **Continue to Ask & Learn**, then submit the question. The sample route took **three clicks** from the first screen to the displayed answer. Opening a source takes one additional action.

## Before and after

First-load controls visible in the main area went from **9 to 5**. The count includes tabs, buttons, and disclosure controls visible at desktop width. It excludes Streamlit chrome, the sidebar, heading anchors, and controls inside collapsed panels.

| Screen | Before | After |
| --- | --- | --- |
| First load | Before | After |
| Material ready | Before | After |
| Tutor with source open | Before | After |
| Practice feedback | Before | After |
| Progress | Before | After |
| Phone width | Before | After · Tutor citation |

Chromium checked the flow at 1366 × 960 and the tutor at 390 × 844. At phone width, the document and viewport both measured 390 pixels. The desktop walk-through exercised keyboard citation activation, question submission, quiz feedback, and navigation back to the saved conversation. The three-click sample path took **1.62 seconds** in that browser run, including the material-ready screenshot. A local Ollama-compatible test fixture supplied the model responses. That timing covers UI and retrieval with the fixture. Live Gemini and Ollama latency and a first-time participant study remain unverified.

axe-core reported zero automatic WCAG A/AA violations on first load, the tutor, and practice feedback. It flagged one first-load ARIA check for manual review.

The baseline is branch commit `aca3218`. The before capture used the sample PDF. The redesigned sample button loads the PDF and slides together.
