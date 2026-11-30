"""Topic extraction and safe search links for uploaded learning sources."""

from __future__ import annotations

import re
from collections import Counter
from urllib.parse import urlencode


_GENERIC_TOPICS = {
    "", "general", "overview", "introduction", "unit 1", "unit 2",
    "unit 3", "unit 4", "contents", "table of contents",
}
_HEADING_PREFIX = re.compile(r"^\s*(?:\d+(?:\.\d+)*[.)]?\s+|[-*•]\s*)")


def _key(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))


def _clean_heading(value: str) -> str:
    value = _HEADING_PREFIX.sub("", str(value)).strip(" \t:-–—")
    value = re.sub(r"\s+", " ", value)
    return value[:100]


def _reference_topics(items: list[dict]) -> list[dict]:
    """Collect topic tags first, then likely section headings from the source."""
    counts: Counter[str] = Counter()
    display: dict[str, str] = {}
    citations: dict[str, list[str]] = {}

    for item in items:
        citation = str(item.get("citation", "")).strip()
        raw_topics = [item.get("topic", ""), item.get("subtopic", "")]
        concepts = item.get("key_concepts", [])
        if isinstance(concepts, list):
            raw_topics.extend(concepts)
        for raw in raw_topics:
            topic = _clean_heading(str(raw))
            normalized = _key(topic)
            if not normalized or normalized in _GENERIC_TOPICS:
                continue
            if len(topic.split()) > 12:
                continue
            counts[normalized] += 1
            display.setdefault(normalized, topic)
            if citation:
                citations.setdefault(normalized, [])
                if citation not in citations[normalized]:
                    citations[normalized].append(citation)

    # Some PDFs have not been tagged yet. Use short, heading-like lines from
    # their extracted text so the references pane still follows the upload.
    if len(counts) < 2:
        for item in items:
            citation = str(item.get("citation", "")).strip()
            for line in str(item.get("text", "")).splitlines():
                topic = _clean_heading(line)
                normalized = _key(topic)
                words = topic.split()
                if (
                    not normalized
                    or normalized in _GENERIC_TOPICS
                    or not 2 <= len(words) <= 10
                    or len(topic) < 8
                    or len(topic) > 90
                    or topic.endswith((".", ",", ";"))
                ):
                    continue
                counts[normalized] += 1
                display.setdefault(normalized, topic)
                if citation:
                    citations.setdefault(normalized, [])
                    if citation not in citations[normalized]:
                        citations[normalized].append(citation)

    return [
        {"topic": display[normalized], "citations": citations.get(normalized, [])}
        for normalized, _ in counts.most_common(30)
    ]


def youtube_search_url(query: str) -> str:
    """Return a YouTube results URL without inventing specific video links."""
    return "https://www.youtube.com/results?" + urlencode({"search_query": query})


def matching_catalog_videos(topic: str, videos: list[dict]) -> list[dict]:
    """Return only exact or phrase-contained catalog matches."""
    selected = _key(topic)
    if not selected:
        return []
    return [
        video for video in videos
        if (candidate := _key(str(video.get("topic", ""))))
        and (candidate == selected or candidate in selected or selected in candidate)
    ]
