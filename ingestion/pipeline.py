"""Shared, dependency-light extraction pipeline helpers."""

from __future__ import annotations

import hashlib
import re
from io import BytesIO
from zipfile import ZipFile


STAGES = (
    "Uploaded",
    "Parsed",
    "Extracted",
    "Cleaned",
    "Chunked",
    "Embedded",
    "Ready",
)


class PresentationTooLarge(ValueError):
    """The expanded presentation exceeds the hosted ingestion budget."""


def check_presentation_size(data: bytes, expanded_limit: int) -> None:
    """Check archive sizes before loading PowerPoint parts into memory."""
    with ZipFile(BytesIO(data)) as archive:
        if sum(part.file_size for part in archive.infolist()) > expanded_limit:
            raise PresentationTooLarge(
                f"This PowerPoint exceeds the hosted limit of {expanded_limit / (1024 ** 2):g} MiB after unpacking. "
                "Split it into smaller decks or open it in the local app."
            )


def file_signature(name: str, data: bytes) -> str:
    """Create a stable cache key for one uploaded file."""
    digest = hashlib.sha256()
    digest.update(name.encode("utf-8"))
    digest.update(data)
    return digest.hexdigest()


def clean_text(text: str) -> str:
    """Normalize whitespace without removing useful punctuation or equations."""
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_text(text: str, chunk_size: int = 1200, overlap: int = 200) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        piece = clean_text(text[start:end])
        if piece:
            chunks.append(piece)
        if end == len(text):
            break
        start = end - overlap
    return chunks
