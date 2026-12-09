# Video recommendations

Open **Watch to understand this better** below a cited answer, or **Related
videos** under My Progress. Choose **Find videos** when you want LearnLens to
search. The tutor uses the doubt and relevant source concepts. My Progress
prioritizes weaker topics. The learner's level, goal, and material language
guide the searches. The selected AI engine can rewrite the queries. LearnLens
has a deterministic query template when the engine cannot respond.

## API configuration and limits

Set `YOUTUBE_API_KEY` in the environment or in Streamlit secrets. Without a
key or when YouTube is unavailable, LearnLens shows relevant curated links
when available and a clearly labeled basic search.

- LearnLens calls `search.list` with three to five queries, then batches
  video IDs into one `videos.list` request. YouTube supplies durations,
  captions availability, and public statistics.
- The default session cap is **12 uncached searches**. Change it with
  `LEARNLENS_YOUTUBE_SESSION_LIMIT`. Search and details results are cached
  in server memory for 24 hours. A new app process starts with an empty cache.
- Google's older quota model charged 100 units per search against a shared
  10,000-unit default. Current Google documentation describes a separate
  daily bucket of 100 `search.list` calls and 10,000 combined units for most
  other endpoints, including one unit per `videos.list` call. The project's
  actual quota is shown in its Google Cloud console.
- Public metadata indicates whether captions are available. LearnLens uses
  that flag and does not fetch caption transcripts. No video is embedded or
  autoplayed.

[YouTube quota calculator](https://developers.google.com/youtube/data/determine_quota_cost) · [Search endpoint](https://developers.google.com/youtube/data/reference/rest/v3/search/list) · [Video details endpoint](https://developers.google.com/youtube/data/reference/rest/v3/videos/list)

## Ranking

Weights are defined in [the ranking module](../youtube_recommendations.py).

| Signal | Weight | What it measures |
| --- | ---: | --- |
| Relevance | 0.64 | Useful topic and doubt terms in the title, title plus description, and overlap with the retrieved concepts. A local feature-hash similarity contributes to the score. |
| Duration | 0.13 | Fit within 4–25 minutes for beginner, 4–35 minutes for intermediate, or 5–45 minutes for advanced. Target durations are 10, 15, and 20 minutes respectively. |
| Caption availability | 0.08 | Caption flag returned by YouTube. |
| Quality | 0.08 | Like-to-view ratio, capped at a 6% ratio. The signal is ignored below 500 views. |
| Channel | 0.05 | An optional boost for members of `LEARNLENS_YOUTUBE_TRUSTED_CHANNELS`, a comma-separated list. Prefer stable channel IDs. |
| Recency | 0.02 | Decay from publication date when a request concerns a version, release, or recent material. |

The duration filter excludes Shorts, and the ranker removes videos marked
`#shorts`, duplicate IDs, near-duplicate titles, and additional results from
the same or similarly named channel. A result with a known different
language is omitted. The screen shows up to five videos, each with a
thumbnail, duration, channel, and an explanation of the match.

## Evaluation

The [evaluation dataset](../evaluation/youtube_reco_testset.json) contains 15
cases from the sample slides and PDF. Each case records the doubt, level,
source, the topic-only search URL that the previous UI opened, contextual
queries, and two ranked lists with manually assigned relevance judgments.
Judgments use catalog titles and editorial notes. If those fields fail to
identify coverage of a specific doubt, the result is marked irrelevant for
this evaluation.

The two lists use the same bundled catalog. The old ranking is a topic-only
lexical proxy because the previous UI opened a YouTube search page and did not
record YouTube's ranking. The new ranking runs the real contextual ranker on
the offline corpus. Missing video lengths remain unknown. Live API fields in
the dataset are empty because no YouTube Data API key was configured.

| Offline metric | Topic-only proxy | Contextual ranker |
| --- | ---: | ---: |
| Precision@5 across 15 cases | 30.7% | 13.3% |
| Mean duration fit among results with a known duration | 0.564 | 0.661 |
| Results with a known duration | 63 | 23 |
| Results returned | 75 | 23 |
| Relevant fraction among returned results | 30.7% | 43.5% |

Precision@5 uses five slots per case, so an empty slot counts as a miss. The
new ranker returned fewer videos and had lower precision@5 in this corpus.
All three distance-metric videos lack verified lengths and were excluded by
the production duration filter. Restricting the old proxy to videos with known
lengths lowered its precision@5 to 18.7%, still above the contextual ranker.
Returned videos fit the target levels better on average. A live comparison and a review of the relevance
labels are needed before claiming an improvement.

Reproduce the offline numbers:

```bash
python scripts/evaluate_youtube_recommendations.py --output evaluation/youtube_reco_testset.json
```

To collect live candidates for human review, set `YOUTUBE_API_KEY` and use a
separate output file:

```bash
python scripts/evaluate_youtube_recommendations.py --live --output youtube-live-review.json
```

The live capture uses the official Data API for both lists and leaves the
relevance labels empty for review. Tests use API-shaped local responses built
from the curated metadata and simulated counters.
