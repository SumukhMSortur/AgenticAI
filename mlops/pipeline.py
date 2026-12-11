"""LearnLens MLOps evaluation and quality-gate pipeline.

This module evaluates exported benchmark records; it does not train or replace
LearnLens' production tutor, retrieval, or learner-state components.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from offline_evaluation import evaluate_offline


REQUIRED_THRESHOLDS = {
    "mrr",
    "citation_coverage",
    "source_correctness",
    "refusal_accuracy",
}

REQUIRED_RECORD_FIELDS = {
    "answer",
    "citations",
    "should_refuse",
    "refused",
}


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            try:
                item = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc}") from exc
            if not isinstance(item, dict):
                raise ValueError(f"Line {line_number} must contain a JSON object.")
            missing = sorted(REQUIRED_RECORD_FIELDS - item.keys())
            if missing:
                raise ValueError(
                    f"Line {line_number} is missing required fields: "
                    + ", ".join(missing)
                )
            if not isinstance(item["should_refuse"], bool):
                raise ValueError(f"Line {line_number} should_refuse must be a boolean.")
            if not isinstance(item["refused"], bool):
                raise ValueError(f"Line {line_number} refused must be a boolean.")
            for name in ("citations", "ranked_citations", "relevant_citations"):
                if name in item and not isinstance(item[name], list):
                    raise ValueError(f"Line {line_number} {name} must be a list.")
            for name in ("answer", "expected_source"):
                if name in item and not isinstance(item[name], str):
                    raise ValueError(f"Line {line_number} {name} must be a string.")
            if not item["should_refuse"]:
                retrieval_fields = {
                    "ranked_citations", "relevant_citations", "expected_source"
                }
                missing_retrieval = sorted(retrieval_fields - item.keys())
                if missing_retrieval:
                    raise ValueError(
                        f"Line {line_number} is missing answerable-case fields: "
                        + ", ".join(missing_retrieval)
                    )
            records.append(item)
    if not records:
        raise ValueError("Evaluation dataset is empty.")
    return records


def git_revision() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL,
            text=True, timeout=3,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return os.getenv("GITHUB_SHA")


def flatten_metrics(metrics: dict[str, Any]) -> dict[str, float]:
    refusal = metrics.get("refusal", {})
    return {
        "mrr": float(metrics.get("mrr", 0.0)),
        "citation_coverage": float(metrics.get("citation_coverage", 0.0)),
        "source_correctness": float(metrics.get("source_correctness", 0.0)),
        "refusal_accuracy": float(refusal.get("accuracy", 0.0)),
        "precision_at_5": float(metrics.get("precision_at_5", 0.0)),
        "recall_at_5": float(metrics.get("recall_at_5", 0.0)),
    }


def evaluate_records(
    records: list[dict[str, Any]],
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    if thresholds is None or set(thresholds) != REQUIRED_THRESHOLDS:
        raise ValueError(
            "Provide all four quality thresholds: "
            "mrr, citation_coverage, source_correctness, refusal_accuracy."
        )
    if any(not math.isfinite(float(value)) or not 0.0 < float(value) <= 1.0
           for value in thresholds.values()):
        raise ValueError(
            "Quality thresholds must be finite, greater than 0, and at most 1."
        )
    metrics = evaluate_offline(records, k=5)
    if not metrics["citation_cases"]:
        raise ValueError("Evaluation dataset has no answerable citation cases.")
    if not metrics["source_cases"]:
        raise ValueError("Evaluation dataset has no source-grounding cases.")
    if not metrics["refusal"]["total"]:
        raise ValueError("Evaluation dataset has no refusal cases.")
    flat = flatten_metrics(metrics)
    checks = {
        name: {
            "threshold": float(minimum),
            "actual": flat.get(name, 0.0),
            "passed": flat.get(name, 0.0) >= float(minimum),
        }
        for name, minimum in thresholds.items()
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "passed" if all(x["passed"] for x in checks.values()) else "failed",
        "record_count": len(records),
        "metrics": metrics,
        "quality_gates": checks,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "git_revision": git_revision(),
        },
    }


def log_mlflow(result: dict[str, Any], output_path: Path, tracking_uri: str | None,
               run_name: str) -> str | None:
    """Log metrics and report artifact when MLflow is installed/configured."""
    try:
        import mlflow
    except ImportError:
        return None

    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("LearnLens")
    with mlflow.start_run(run_name=run_name) as run:
        mlflow.set_tag("component", "offline-evaluation")
        mlflow.set_tag("git_revision", result["environment"].get("git_revision") or "unknown")
        mlflow.set_tag("quality_gate_status", result["status"])
        mlflow.log_metrics(flatten_metrics(result["metrics"]))
        mlflow.log_param("record_count", result["record_count"])
        mlflow.log_artifact(str(output_path))
        return run.info.run_id


def run_pipeline(
    input_path: str | Path,
    output_dir: str | Path = "artifacts/mlops",
    thresholds: dict[str, float] | None = None,
    tracking_uri: str | None = None,
    run_name: str = "learnlens-offline-evaluation",
) -> dict[str, Any]:
    records = load_jsonl(input_path)
    result = evaluate_records(records, thresholds)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    report_path = destination / "evaluation_report.json"
    report_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    run_id = log_mlflow(result, report_path, tracking_uri, run_name)
    result["mlflow_run_id"] = run_id
    report_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Benchmark records in JSONL format.")
    parser.add_argument("--output-dir", default="artifacts/mlops")
    parser.add_argument("--tracking-uri", default=os.getenv("MLFLOW_TRACKING_URI"))
    parser.add_argument("--run-name", default="learnlens-offline-evaluation")
    parser.add_argument("--min-mrr", type=float, required=True)
    parser.add_argument("--min-citation-coverage", type=float, required=True)
    parser.add_argument("--min-source-correctness", type=float, required=True)
    parser.add_argument("--min-refusal-accuracy", type=float, required=True)
    args = parser.parse_args(argv)
    configured_thresholds = (
        args.min_mrr,
        args.min_citation_coverage,
        args.min_source_correctness,
        args.min_refusal_accuracy,
    )
    if any(not math.isfinite(value) or not 0.0 < value <= 1.0
           for value in configured_thresholds):
        parser.error("all quality thresholds must be finite and greater than 0 and at most 1")
    thresholds = {
        "mrr": args.min_mrr,
        "citation_coverage": args.min_citation_coverage,
        "source_correctness": args.min_source_correctness,
        "refusal_accuracy": args.min_refusal_accuracy,
    }
    try:
        result = run_pipeline(
            args.input, args.output_dir, thresholds,
            args.tracking_uri, args.run_name,
        )
    except (OSError, ValueError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
