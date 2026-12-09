# LearnLens 3-Minute Demo Script

## Setup

Start Ollama or configure the online engine. On Windows, run the app from the LearnLens checkout.

```powershell
.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

Open [the local app](http://localhost:8502). Expand the sidebar to show which AI engine is selected.

## Demo flow

| Time | Show |
| --- | --- |
| 0:00–0:30 | Choose **Try with sample files**. Show the ready summary for two files, eight slides, and two pages. |
| 0:30–1:00 | Open **File details** and enable the extraction reports. Show where the text came from in the PDF or PowerPoint. |
| 1:00–1:40 | Choose **Continue to Ask & Learn** and click **What does k-means minimize?** Open a citation to show the original passage. |
| 1:40–2:20 | Choose **Practice** and start a question. Submit an answer and show the feedback, source, and next difficulty. |
| 2:20–3:00 | Choose **My Progress** and point out the recommended next topic. Return to **Ask & Learn** to show that the conversation is still there. |

Open **Advanced / Developer** and choose **Visual studio** if you have time to show a generated visual.

See the [UX walkthrough](ux_walkthrough.md) for the full click path and screenshots.
