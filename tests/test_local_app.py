import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from local_ai import LocalAIError, LocalVideoTranscriber, OllamaLocalAI, TranscriptSegment


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_MATERIALS = ROOT / "sample_materials"
APP_FILE = ROOT / "app.py"
LOCAL_MODEL_READY = {
    "available": True,
    "model_installed": True,
    "message": "Local model ready: test-model",
}


class LocalAppTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict("os.environ", {
            "LEARNLENS_STATE_DB": str(Path(temp) / "learner.db"),
            "LEARNLENS_ENV": "local",
        }))
        self.enterContext(patch.object(OllamaLocalAI, "status", return_value=LOCAL_MODEL_READY))
        self.app = AppTest.from_file(str(APP_FILE), default_timeout=60).run()

    def upload(self, name, mime):
        self.app.file_uploader(key="material_uploader_0").upload(
            name, (SAMPLE_MATERIALS / name).read_bytes(), mime,
        )
        self.app.run()
        self.assertFalse(self.app.exception)

    def navigate(self, step):
        self.app.radio(key="study_step").set_value(step).run()
        self.assertFalse(self.app.exception)

    def ask(self, question):
        self.app.chat_input(key="unified_question").set_value(question).run()
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)

    def test_application_starts_without_api_key(self):
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.app.tabs), 0)
        self.assertEqual(self.app.file_uploader(key="material_uploader_0").label, "Choose learning files")
        self.assertEqual(self.app.button(key="load_demo_files").label, "Try with sample files")
        self.assertFalse(self.app.chat_input)

    def test_suggested_tutor_question_uses_sample_and_keeps_history(self):
        self.app.button(key="load_demo_files").click().run()
        self.assertFalse(self.app.exception)
        self.assertIn("2 files · 8 slides · 2 pages", self.app.success[0].value)
        self.navigate("Ask & Learn")
        self.assertTrue(self.app.selectbox[0].options)
        with patch.object(
            OllamaLocalAI, "stream", return_value=iter(["K-means minimizes ", "within-cluster SSE."]),
        ) as generate:
            self.app.button(key="ask_suggested").click().run()
        generate.assert_called_once()
        self.assertEqual(len(self.app.chat_message), 2)
        self.navigate("My Progress")
        self.navigate("Ask & Learn")
        self.assertEqual(len(self.app.chat_message), 2)
        self.assertTrue(any("kmeans_notes.pdf, Page" in item.proto.popover.label for item in self.app.get("popover")))

    def test_pdf_indexes_and_answers_with_retrieved_citation(self):
        self.app.radio(key="ai_mode").set_value("Offline - Llama (local)").run()
        self.upload("kmeans_notes.pdf", "application/pdf")
        self.assertTrue(self.app.session_state["chunks"])
        self.assertEqual(self.app.session_state["embeddings"].shape[1], 768)

        self.navigate("Ask & Learn")
        generated_answer = "K-means minimizes within-cluster SSE."
        with patch.object(OllamaLocalAI, "stream", return_value=iter([generated_answer])):
            self.ask("What does k-means minimize?")

        answer = next(item.value for item in self.app.markdown if generated_answer in item.value)
        self.assertEqual(answer, generated_answer)
        self.assertIn("[kmeans_notes.pdf, Page ", self.app.session_state["tutor_history"][0]["answer"])
        self.assertTrue(any(
            "k-means" in element.value.lower()
            for popover in self.app.get("popover") if "kmeans_notes.pdf, Page" in popover.proto.popover.label
            for element in popover.get("text")
        ))

    def test_powerpoint_extracts_slides_offline(self):
        self.upload(
            "Clustering_Lecture.pptx",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        )
        self.assertTrue(self.app.session_state["slide_chunks"])
        self.assertEqual(self.app.session_state["slide_embeddings"].shape[1], 768)

    def test_video_upload_preserves_timestamp_citation(self):
        filename = "hierarchical_clustering_lecture.mp4"
        message = "Single linkage uses the closest distance between clusters."
        with patch.object(
            LocalVideoTranscriber, "transcribe",
            return_value=[TranscriptSegment(5.0, 11.0, message)],
        ):
            self.upload(filename, "video/mp4")
        self.assertTrue(self.app.session_state["video_chunks"])
        self.navigate("Ask & Learn")
        try:
            with patch.object(OllamaLocalAI, "stream", return_value=iter([message])):
                self.ask("How does single linkage measure distance?")
            self.assertTrue(any(
                filename + ", 00:05 - 00:11" == popover.proto.popover.label
                for popover in self.app.get("popover")
            ))
        finally:
            self.navigate("Add your material")
            next(item for item in self.app.button if item.label == "Clear materials").click().run()

    def test_image_question_uses_local_vision_model(self):
        with patch.object(
            OllamaLocalAI, "status", return_value={
                **LOCAL_MODEL_READY,
                "installed_models": ["llama3.2:1b", "llava:7b"],
            },
        ), patch.object(
            OllamaLocalAI, "generate_with_image", return_value="The image contains a lecture interface.",
        ) as generate_with_image:
            self.app.selectbox[0].select("Image Q&A").run()
            self.app.file_uploader(key="image_uploader").upload(
                "lesson.png",
                (ROOT / "assets" / "screenshots" / "learner-profile.png").read_bytes(),
                "image/png",
            )
            self.app.run()
            self.app.text_input(key="image_question").set_value("What is shown?")
            next(item for item in self.app.button if item.label == "Ask Image").click().run()

        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)
        self.assertGreaterEqual(generate_with_image.call_count, 1)
        self.assertIn(
            "The image contains a lecture interface.",
            "\n".join(item.value for item in self.app.markdown),
        )

    def test_pdf_refuses_unrelated_query_without_model_call(self):
        self.upload("kmeans_notes.pdf", "application/pdf")
        self.navigate("Ask & Learn")
        with patch.object(OllamaLocalAI, "stream") as generate:
            self.ask("What is backpropagation in neural networks?")

        generate.assert_not_called()
        self.assertIn(
            "This information was not found in the uploaded learning materials.",
            "\n".join(item.value for item in self.app.markdown),
        )

    def test_missing_engine_shows_actionable_error(self):
        self.app.button(key="load_demo_files").click().run()
        self.navigate("Ask & Learn")
        with patch.object(OllamaLocalAI, "stream", side_effect=LocalAIError("Unavailable")):
            self.app.button(key="ask_suggested").click().run()
        self.assertFalse(self.app.exception)
        self.assertIn("Check that Ollama is running", self.app.error[0].value)
        self.assertFalse(self.app.session_state["tutor_history"])

    def test_interrupted_stream_never_saves_a_partial_answer(self):
        def interrupted(_prompt):
            yield "Unfinished tutor response"
            raise LocalAIError("stream ended")

        self.app.button(key="load_demo_files").click().run()
        self.navigate("Ask & Learn")
        with patch.object(OllamaLocalAI, "stream", side_effect=interrupted):
            self.app.button(key="ask_suggested").click().run()
        self.assertFalse(self.app.exception)
        self.assertIn("could not complete the answer", self.app.error[0].value)
        self.assertFalse(self.app.session_state["tutor_history"])
        self.assertFalse(any("Unfinished tutor response" in item.value for item in self.app.markdown))

    def test_clear_materials_removes_sources_and_tutor_history(self):
        self.app.button(key="load_demo_files").click().run()
        self.navigate("Ask & Learn")
        with patch.object(OllamaLocalAI, "stream", return_value=iter(["K-means minimizes ", "within-cluster SSE."])):
            self.app.button(key="ask_suggested").click().run()
        self.navigate("Add your material")
        next(item for item in self.app.button if item.label == "Clear materials").click().run()
        self.assertFalse(self.app.exception)
        self.assertNotIn("chunks", self.app.session_state)
        self.assertNotIn("slide_chunks", self.app.session_state)
        self.assertNotIn("tutor_history", self.app.session_state)
        self.assertFalse(self.app.success)


if __name__ == "__main__":
    unittest.main()
