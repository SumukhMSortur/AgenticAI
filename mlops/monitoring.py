"""Compare LearnLens evaluation reports and flag metric regressions.

This is report-level monitoring, not production user telemetry. It requires
reviewed benchmark reports and deliberately does not claim live traffic drift.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_MAX_DEGRADATION = {
    "mrr": 0.05,
    "citation_coverage": 0.05,
    "source_correctness": 0.05,
    "refusal_accuracy": 0.05,
}


def _metric(report: dict[str, Any], name: str) -> float:
    metrics = report.get("metrics", {})
    if name == "refusal_accuracy":
        return float(metrics.get("refusal", {}).get("accuracy", 0.0))
    return float(metrics.get(name, 0.0))


def compare_reports(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    max_degradation: dict[str, float] | None = None,
) -> dict[str, Any]:
    limits = {**DEFAULT_MAX_DEGRADATION, **(max_degradation or {})}
    comparisons: dict[str, Any] = {}
    for name, allowed in limits.items():
        before = _metric(baseline, name)
        after = _metric(candidate, name)
        delta = after - before
        comparisons[name] = {
            "baseline": before,
            "candidate": after,
            "delta": round(delta, 6),
            "maximum_allowed_degradation": float(allowed),
            "passed": delta >= -float(allowed),
        }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "passed" if all(x["passed"] for x in comparisons.values()) else "regression",
        "baseline_revision": baseline.get("environment", {}).get("git_revision"),
        "candidate_revision": candidate.get("environment", {}).get("git_revision"),
        "comparisons": comparisons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, help="Previously approved evaluation_report.json")
    parser.add_argument("--candidate", required=True, help="New evaluation_report.json")
    parser.add_argument("--output", default="artifacts/mlops/monitoring_report.json")
    args = parser.parse_args(argv)
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    candidate = json.loads(Path(args.candidate).read_text(encoding="utf-8"))
    result = compare_reports(baseline, candidate)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
