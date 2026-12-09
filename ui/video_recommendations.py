"""Render on-demand video recommendations and spend quota only on cache misses."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import streamlit as st

from llm_router import integer_setting, setting
from reference_resources import matching_catalog_videos, youtube_search_url
from youtube_recommendations import (
    QUERY_CACHE_SECONDS,
    YouTubeClient,
    YouTubeError,
    duration_label,
    generate_queries,
    rank_videos,
    template_queries,
)

CATALOG = Path(__file__).resolve().parents[1] / "samples" / "reference_videos.json"
CATALOG_LANGUAGES = {"english": "en", "hindi": "hi", "kannada": "kn", "turkish": "tr", "spanish": "es", "french": "fr"}


@st.cache_data(ttl=QUERY_CACHE_SECONDS, max_entries=512, show_spinner=False)
def _search(query, language, key_fingerprint, _api_key):
    cap = integer_setting("LEARNLENS_YOUTUBE_SESSION_LIMIT", 12, 1, 100)
    used = st.session_state.get("youtube_search_calls", 0)
    if used >= cap:
        raise YouTubeError("This browser session reached its YouTube search limit.")
    st.session_state["youtube_search_calls"] = used + 1
    return YouTubeClient(_api_key).search(query, language)


@st.cache_data(ttl=QUERY_CACHE_SECONDS, max_entries=512, show_spinner=False)
def _videos(ids, key_fingerprint, _api_key):
    return YouTubeClient(_api_key).videos(ids)


@st.cache_data(show_spinner=False)
def _catalog():
    try:
        return json.loads(CATALOG.read_text(encoding="utf-8")).get("videos", [])
    except (OSError, ValueError):
        return []


def curated_fallback(context, catalog):
    matching = {}
    for topic in (context.topic, *context.concepts):
        for video in matching_catalog_videos(topic, catalog):
            language = str(video.get("language", "")).casefold()
            if not context.language or context.language == CATALOG_LANGUAGES.get(language, language):
                matching.setdefault(video["url"], video)
    return list(matching.values())[:5]


def _render_fallback(context, reason):
    st.caption(reason)
    curated = curated_fallback(context, _catalog())
    if curated:
        st.markdown("**Curated video links**")
        for video in curated:
            st.link_button(video["title"], video["url"])
            st.caption(video["why_useful"])

    queries = template_queries(context)
    if queries:
        st.link_button("Basic YouTube search", youtube_search_url(queries[0]))


def render_recommendations(context, widget_key, rewrite):
    api_key = setting("YOUTUBE_API_KEY").strip()
    if not api_key:
        _render_fallback(context, "Personalized video search needs a YouTube Data API key.")
        return

    results = st.session_state.setdefault("video_recommendations", {})
    fingerprint = hashlib.sha256(api_key.encode()).hexdigest()
    lookup = (fingerprint, context)
    cached = results.get(lookup)
    if cached is None or cached[0] <= time.monotonic():
        st.caption("Search terms based on your question, topic, and learning preferences are sent to YouTube when you search.")
        if not st.button("Find videos", key=f"find_videos_{widget_key}"):
            return

        with st.spinner("Looking for videos on this topic…"):
            try:
                queries = generate_queries(context, rewrite)
                ids = tuple(sorted({
                    video_id
                    for query in queries
                    for video_id in _search(query, context.language, fingerprint, api_key)
                }))
                videos = _videos(ids, fingerprint, api_key) if ids else []
                trusted = setting("LEARNLENS_YOUTUBE_TRUSTED_CHANNELS").split(",")
                recommendations = rank_videos(context, videos, trusted_channels=trusted)
                results[lookup] = (
                    time.monotonic() + QUERY_CACHE_SECONDS,
                    recommendations,
                    "No videos matched this topic and study level.",
                )
            except YouTubeError as error:
                results[lookup] = (time.monotonic() + 60, [], str(error))

    _, recommendations, reason = results[lookup]
    if not recommendations:
        _render_fallback(context, reason)
        return

    for recommendation in recommendations:
        video = recommendation.video
        thumbnail, details = st.columns([1, 3], vertical_alignment="center")
        with thumbnail:
            st.image(video.thumbnail, width="stretch")
        with details:
            st.link_button(video.title, video.url)
            st.caption(f"{video.channel} · {duration_label(video.duration)}")
            st.text(f"Why this video · {recommendation.explanation}")
