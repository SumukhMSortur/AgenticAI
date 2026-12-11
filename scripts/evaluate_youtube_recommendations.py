"""Compare the ranking on the bundled catalog, or capture live API results for review."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reference_resources import matching_catalog_videos, youtube_search_url  # noqa: E402
from youtube_recommendations import (  # noqa: E402
    LearningContext, Video, YouTubeClient, duration_fit, rank_videos, template_queries, terms,
)

TESTSET = ROOT / "evaluation" / "youtube_reco_testset.json"


def catalog_seconds(value):
    if not re.fullmatch(r"\d+(?::\d{2}){1,2}", value):
        return 0
    seconds = 0
    for piece in value.split(":"):
        seconds = seconds * 60 + int(piece)
    return seconds


def load_catalog():
    entries = json.loads((ROOT / "samples" / "reference_videos.json").read_text(encoding="utf-8"))["videos"]
    by_id = {}
    for entry in entries:
        video_id = parse_qs(urlsplit(entry["url"]).query)["v"][0]
        by_id[video_id] = Video(
            video_id, entry["title"], entry["channel"], "",
            catalog_seconds(entry["duration"]), entry["why_useful"],
            language="en" if entry.get("language") == "English" else "",
        )
    return entries, list(by_id.values())


def offline_baseline(topic, catalog):
    topic_terms = terms(topic)

    def lexical_order(video):
        matches = len(topic_terms & terms(video.title))
        description_matches = len(topic_terms & terms(video.description))
        return (-matches, -description_matches, video.id)

    return sorted(catalog, key=lexical_order)[:5]


def row(video, context, labels):
    label = None if labels is None else video.id in labels
    return {
        "id": video.id, "title": video.title, "duration_seconds": video.duration or None,
        "relevant": label,
        "duration_fit": round(duration_fit(video.duration, context.level), 4) if video.duration else None,
    }


def aggregate(cases, key):
    videos = [video for case in cases for video in case[key]]
    fits = [video["duration_fit"] for video in videos if video["duration_fit"] is not None]
    return {
        "precision_at_5": round(sum(video["relevant"] for video in videos) / (5 * len(cases)), 4),
        "mean_duration_fit": round(sum(fits) / len(fits), 4) if fits else None,
        "results_with_duration": len(fits),
        "results_returned": len(videos),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="Capture official API results for manual labeling.")
    args = parser.parse_args()
    entries, catalog = load_catalog()
    cases = json.loads(TESTSET.read_text(encoding="utf-8"))["cases"]
    known_duration = [video for video in catalog if video.duration]
    known_duration_baseline_hits = 0
    client = None
    if args.live:
        api_key = os.getenv("YOUTUBE_API_KEY")
        if not api_key:
            parser.error("--live requires YOUTUBE_API_KEY")
        client = YouTubeClient(api_key)

    for case in cases:
        context = LearningContext(**case["context"])
        case["previous_app_search_url"] = youtube_search_url(f"{context.topic} tutorial")
        case["previous_app_curated_ids"] = [
            parse_qs(urlsplit(entry["url"]).query)["v"][0]
            for entry in matching_catalog_videos(context.topic, entries)
        ]
        case["contextual_queries"] = template_queries(context)
        labels = set(case["manual_labels"]["relevant_ids"])
        known_duration_baseline_hits += sum(
            video.id in labels for video in offline_baseline(context.topic, known_duration)
        )
        case["offline_old_top_5"] = [row(video, context, labels) for video in offline_baseline(context.topic, catalog)]
        case["offline_new_top_5"] = [row(result.video, context, labels) for result in rank_videos(context, catalog)]
        if client:
            baseline_ids = client.search(f"{context.topic} tutorial", context.language)[:5]
            ranking_ids = tuple(dict.fromkeys(
                video_id for query in case["contextual_queries"] for video_id in client.search(query, context.language)
            ))
            old_videos = {video.id: video for video in client.videos(baseline_ids)}
            new_videos = client.videos(ranking_ids)
            case["live_api_old_top_5"] = [row(old_videos[video_id], context, None) for video_id in baseline_ids if video_id in old_videos]
            case["live_api_new_top_5"] = [row(result.video, context, None) for result in rank_videos(context, new_videos)]
        else:
            case["live_api_old_top_5"] = None
            case["live_api_new_top_5"] = None

    args.output.write_text(json.dumps({
        "offline_method": "Fixed bundled catalog. Bare topic lexical baseline versus contextual ranker. Manual metadata annotations.",
        "live_method": "Official API topic-only proxy for the old YouTube link and contextual API results. Requires separate human labels.",
        "offline_metrics": {
            "old": aggregate(cases, "offline_old_top_5"),
            "new": aggregate(cases, "offline_new_top_5"),
            "old_precision_at_5_on_known_duration_pool": round(
                known_duration_baseline_hits / (5 * len(cases)), 4,
            ),
        },
        "cases": cases,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
