"""Local SQLite persistence for learner profiles and progress."""

import json
import math
import os
import sqlite3
from pathlib import Path


DEFAULT_STATE = {
    "learner_profile": {
        "level": "Intermediate",
        "goal": "",
        "explanation_style": "Balanced",
        "diagnostic_completed": False,
        "diagnostic_score": 0,
        "diagnostic_total": 0,
    },
    "quiz_score": 0,
    "quiz_total": 0,
    "quiz_difficulty": "Medium",
    "quiz_correct_streak": 0,
    "quiz_question_number": 0,
    "topic_performance": {},
    "quiz_history": [],
    "learner_mastery": {},
    "conversation_counts": {},
}


class SQLiteStateStore:
    """Persist one local learner profile without external services."""

    def __init__(self, database_path=None, profile_id=None):
        self.database_path = Path(
            database_path
            or os.getenv(
                "LEARNLENS_STATE_DB",
                Path(__file__).with_name("learnlens.db"),
            )
        )
        self.profile_id = (
            profile_id
            or os.getenv("LEARNLENS_PROFILE_ID", "local")
        ).strip() or "local"

    def _connect(self):
        connection = sqlite3.connect(str(self.database_path), timeout=1.0)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS learner_state (
                profile_id TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS video_transcripts (
                cache_key TEXT NOT NULL,
                model_size TEXT NOT NULL,
                chunks_json TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (cache_key, model_size)
            )
            """
        )
        return connection

    def save(self, state):
        serialized = json.dumps(state, ensure_ascii=False)
        connection = self._connect()
        try:
            with connection:
                connection.execute(
                    """
                    INSERT INTO learner_state (profile_id, state_json)
                    VALUES (?, ?)
                    ON CONFLICT(profile_id) DO UPDATE SET
                        state_json = excluded.state_json,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (self.profile_id, serialized),
                )
        finally:
            connection.close()

    def load(self):
        connection = self._connect()
        try:
            row = connection.execute(
                """
                SELECT state_json
                FROM learner_state
                WHERE profile_id = ?
                """,
                (self.profile_id,),
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return None
        state = json.loads(row[0])
        return state if isinstance(state, dict) else None

    def save_video_transcript(self, cache_key, model_size, chunks):
        connection = self._connect()
        try:
            with connection:
                connection.execute(
                    """
                    INSERT INTO video_transcripts
                        (cache_key, model_size, chunks_json)
                    VALUES (?, ?, ?)
                    ON CONFLICT(cache_key, model_size) DO UPDATE SET
                        chunks_json = excluded.chunks_json,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (
                        cache_key,
                        model_size,
                        json.dumps(chunks, ensure_ascii=False),
                    ),
                )
        finally:
            connection.close()

    def load_video_transcript(self, cache_key, model_size):
        connection = self._connect()
        try:
            row = connection.execute(
                """
                SELECT chunks_json
                FROM video_transcripts
                WHERE cache_key = ? AND model_size = ?
                """,
                (cache_key, model_size),
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return None
        chunks = json.loads(row[0])
        return chunks if isinstance(chunks, list) else None


PROGRESS_EXPORT_VERSION = 1
MAX_PROGRESS_BYTES = 2 * 1024 * 1024


def export_progress(state):
    progress = {key: state.get(key, default) for key, default in DEFAULT_STATE.items()}
    return json.dumps(
        {"version": PROGRESS_EXPORT_VERSION, "progress": progress},
        ensure_ascii=False, allow_nan=False, indent=2,
    )


def parse_progress(data):
    """Validate the portable progress format before replacing live session state."""
    if len(data) > MAX_PROGRESS_BYTES:
        raise ValueError("The progress file is larger than 2 MB.")
    try:
        document = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError("Choose a valid LearnLens progress JSON file.") from None
    if (
        not isinstance(document, dict)
        or type(document.get("version")) is not int
        or document["version"] != PROGRESS_EXPORT_VERSION
        or not isinstance(document.get("progress"), dict)
    ):
        raise ValueError("This progress export version is unsupported.")

    progress = document["progress"]
    restored = {}
    for key, default in DEFAULT_STATE.items():
        value = progress.get(key, default)
        if type(value) is not type(default) or (type(value) is int and value < 0):
            raise ValueError("This file contains invalid learner progress.")
        restored[key] = value

    if restored["quiz_difficulty"] not in ("Easy", "Medium", "Hard"):
        raise ValueError("This file contains an invalid quiz difficulty.")

    profile = restored["learner_profile"]
    profile_defaults = DEFAULT_STATE["learner_profile"]
    if any(type(profile.get(key, default)) is not type(default) for key, default in profile_defaults.items()):
        raise ValueError("This file contains an invalid learner profile.")
    restored["learner_profile"] = {
        key: profile.get(key, default) for key, default in profile_defaults.items()
    }

    if any(
        not isinstance(value, dict)
        or type(value.get("correct")) is not int
        or type(value.get("total")) is not int
        or not 0 <= value["correct"] <= value["total"]
        for value in restored["topic_performance"].values()
    ):
        raise ValueError("This file contains invalid topic scores.")
    restored["topic_performance"] = {
        topic: {"correct": value["correct"], "total": value["total"]}
        for topic, value in restored["topic_performance"].items()
    }
    if any(
        type(value) not in (int, float) or not 0 <= value <= 1 or not math.isfinite(value)
        for value in restored["learner_mastery"].values()
    ) or any(
        type(value) is not int or value < 0 for value in restored["conversation_counts"].values()
    ):
        raise ValueError("This file contains invalid topic progress.")

    history_keys = (
        "question", "type", "difficulty", "topic", "source", "student_answer",
        "correct_answer", "explanation", "is_correct",
    )
    history = []
    for row in restored["quiz_history"]:
        if not isinstance(row, dict):
            raise ValueError("This file contains invalid question history.")
        if any(
            type(row[key]) is not (bool if key == "is_correct" else str)
            for key in history_keys if key in row
        ):
            raise ValueError("This file contains invalid question history.")
        history.append({key: row[key] for key in history_keys if key in row})
    restored["quiz_history"] = history
    return restored
