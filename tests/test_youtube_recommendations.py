import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

from ui.video_recommendations import curated_fallback
from youtube_recommendations import (
    LearningContext, Video, YouTubeClient, YouTubeError, build_context,
    duration_fit, duration_seconds, generate_queries, rank_videos,
)

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "youtube_api.json").read_text(encoding="utf-8"))
CONTEXT = LearningContext(
    "K-means clustering", "What does k-means minimize?", ("sum of squared errors", "centroids"),
    "beginner", "prepare for an exam", "en",
)


def test_query_generation_uses_context_and_active_model():
    rewrite = Mock(return_value=json.dumps({"queries": [
        "k-means clustering objective for a beginner",
        "k-means centroids worked example",
        "sum of squared errors in k-means",
    ]}))
    actual = generate_queries(CONTEXT, rewrite)
    assert len(actual) == 3
    assert actual[0].startswith("k-means")
    prompt = rewrite.call_args.args[0]
    for value in ("prepare for an exam", "beginner", "centroids", '"language": "en"'):
        assert value in prompt


def test_bad_or_missing_model_falls_back_to_contextual_templates():
    default = generate_queries(CONTEXT)
    assert 3 <= len(default) <= 5
    assert any("centroids" in query for query in default)
    assert any("prepare for an exam" in query for query in default)
    assert generate_queries(CONTEXT, lambda _: "{invalid") == default
    assert generate_queries(CONTEXT, Mock(side_effect=RuntimeError("offline"))) == default
    assert generate_queries(CONTEXT, lambda _: '{"queries":["cooking","shopping","movies"]}') == default


def test_material_language_and_tagged_concepts_guide_templates():
    context = build_context(
        "ಗ್ರೂಪಿಂಗ್", "", [{"text": "ಗುಂಪುಗಳ ಅಂತರವನ್ನು ಅಳೆಯುವುದು", "key_concepts": ["ಯೂಕ್ಲಿಡಿಯನ್ ಅಂತರ"]}],
        {"level": "Beginner"},
    )
    assert context.language == "kn"
    assert "ಯೂಕ್ಲಿಡಿಯನ್ ಅಂತರ" in context.concepts
    assert any("ವಿವರಣೆ" in query for query in generate_queries(context))


def test_official_api_uses_search_then_video_details():
    requests = []

    def respond(request):
        requests.append(request)
        assert request.url.host == "youtube.googleapis.com"
        assert request.url.params["key"] == "fixture-key"
        return httpx.Response(200, json=FIXTURE[request.url.path.rsplit("/", 1)[-1]])

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        api = YouTubeClient("fixture-key", transport.get)
        ids = api.search("k-means", "en")
        videos = api.videos(ids)

    assert ids == ["4b5d3muPQmA", "5FpsGnkbEpM"]
    assert requests[0].url.params["relevanceLanguage"] == "en"
    assert requests[0].url.params["type"] == "video"
    assert requests[1].url.params["id"].split(",") == ids
    assert [video.duration for video in videos] == [510, 471]
    assert videos[0].captions and not videos[1].captions
    assert videos[0].language == "en"
    ranked = rank_videos(CONTEXT, videos)
    assert ranked[0].components["quality"] > 0
    assert ranked[1].components["quality"] == 0
    assert "captions available" in ranked[0].explanation


def test_filtering_rejects_shorts_wrong_level_language_and_duplicates():
    good = Video("4b5d3muPQmA", "K-means clustering", "Tutor", "channel", 540,
                 "K-means minimizes the sum of squared errors.")
    videos = [
        good, good,
        replace(good, id="5FpsGnkbEpM", title="K-means intuition", duration=175),
        replace(good, id="7xHsRkOdVwo", title="K-means full lecture", duration=3600),
        replace(good, id="W01tIRP_Rqs", title="K-means explained #shorts"),
        replace(good, id="8QCBl-xdeZI", title="K-means objective", language="fr"),
        replace(good, id="fM8XdC1EweU", channel_id="second", channel="Tutor Official"),
        replace(good, id="ofIfXMPem2M", channel_id="third", channel="Other Tutor"),
    ]
    ranked = rank_videos(CONTEXT, videos)
    assert [item.video.id for item in ranked] == [good.id]


def test_scoring_rewards_quality_trust_and_recency_only_when_relevant():
    video = Video("4b5d3muPQmA", "K-means clustering", "Tutor", "channel", 600,
                  "K-means minimizes the sum of squared errors.", True, 10000, 500, "2025-11-01")
    today = date(2026, 1, 1)
    stable = rank_videos(CONTEXT, [video], trusted_channels=["channel"], today=today)[0]
    current = rank_videos(replace(CONTEXT, doubt="Latest k-means clustering examples"), [video], today=today)[0]
    assert stable.components["channel"] == 1
    assert stable.components["duration"] == 1
    assert stable.components["captions"] == 1
    assert stable.components["recency"] == 0
    assert current.components["recency"] > 0
    assert duration_seconds("PT1H2M3S") == 3723
    assert duration_fit(2400, "beginner") == 0 < duration_fit(2400, "advanced")


def test_no_key_and_quota_allow_an_explicit_fallback():
    transport = Mock()
    with pytest.raises(YouTubeError, match="API key"):
        YouTubeClient("", transport).search("k-means")
    transport.assert_not_called()
    with pytest.raises(YouTubeError, match="quota"):
        YouTubeClient("fixture-key", lambda *args, **kwargs: httpx.Response(403, json=FIXTURE["quota"])).search("k-means")
    catalog = [{"topic": "K-Means", "language": "English", "url": "https://www.youtube.com/watch?v=4b5d3muPQmA"}]
    assert curated_fallback(CONTEXT, catalog) == catalog
    assert curated_fallback(replace(CONTEXT, topic="Dendrogram", concepts=()), catalog) == []
