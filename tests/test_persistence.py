import json
import tempfile
import unittest
from pathlib import Path

from persistence import SQLiteStateStore, export_progress, parse_progress


class SQLiteStateStoreTests(unittest.TestCase):
    def test_round_trips_state_per_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "state.db"
            first = SQLiteStateStore(database, profile_id="first")
            second = SQLiteStateStore(database, profile_id="second")

            first.save({"learner_profile": {"level": "Beginner"}})
            second.save({"learner_profile": {"level": "Advanced"}})

            self.assertEqual(
                first.load(),
                {"learner_profile": {"level": "Beginner"}}
            )
            self.assertEqual(
                second.load(),
                {"learner_profile": {"level": "Advanced"}}
            )

    def test_missing_profile_returns_none(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteStateStore(Path(directory) / "state.db")
            self.assertIsNone(store.load())

    def test_round_trips_video_transcript_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteStateStore(Path(directory) / "state.db")
            chunks = [{"text": "local transcript", "start": "00:00"}]

            store.save_video_transcript("video-hash", "tiny", chunks)

            self.assertEqual(
                store.load_video_transcript("video-hash", "tiny"),
                chunks
            )
            self.assertIsNone(
                store.load_video_transcript("other-video", "tiny")
            )


class ProgressTransferTests(unittest.TestCase):
    def test_backup_keeps_progress_but_discards_session_data(self):
        backup = export_progress({
            "quiz_score": 2, "quiz_total": 3,
            "learner_mastery": {"K-means": 0.8},
            "hosted_profile_id": "another-session",
            "gemini_requests": 20,
            "material_files": [object()],
        })
        restored = parse_progress(backup.encode())
        self.assertEqual(restored["quiz_score"], 2)
        self.assertEqual(restored["learner_mastery"], {"K-means": 0.8})
        self.assertNotIn("hosted_profile_id", restored)
        self.assertNotIn("gemini_requests", restored)
        self.assertNotIn("material_files", restored)

    def test_invalid_backup_values_are_rejected(self):
        for progress in (
            {"quiz_total": True},
            {"quiz_history": ["invalid row"]},
            {"learner_profile": {"goal": ["invalid"]}},
            {"learner_mastery": {"K-means": float("nan")}},
        ):
            with self.subTest(progress=progress):
                backup = json.dumps({"version": 1, "progress": progress}).encode()
                with self.assertRaises(ValueError):
                    parse_progress(backup)


if __name__ == "__main__":
    unittest.main()
