"""Convert a saved LearnLens quick-benchmark run into review-only MLOps data.

This script copies only recorded model outputs and labels. It does not invent
answers, citations, retrieval results, quality thresholds, or approval status.
The output is deliberately marked as a draft and is not CI-ready evidence.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from offline_evaluation import evaluate_offline


def convert_cases(payload: dict[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for case in payload.get("cases", []):
        if case.get("status") != "ok" or case.get("error"):
            continue
        should_refuse = case.get("should_refuse")
        if not isinstance(should_refuse, bool) or not isinstance(case.get("refused"), bool):
            raise ValueError(f"Case {case.get('id', '<unknown>')} has invalid refusal labels.")
        answer = case.get("answer")
        if not isinstance(answer, str):
            raise ValueError(f"Case {case.get('id', '<unknown>')} has no recorded answer.")
        expected_source = case.get("expected_source") or ""
        citations = re.findall(r"\[([^\[\]]+)\]", answer)
        record: dict[str, Any] = {
            "case_id": case.get("id"),
            "answer": answer,
            "citations": citations,
            "should_refuse": should_refuse,
            "refused": case["refused"],
        }
        if not should_refuse:
            retrieved = case.get("retrieved_citations")
            if not isinstance(retrieved, list) or not expected_source:
                raise ValueError(
                    f"Answerable case {case.get('id', '<unknown>')} lacks recorded "
                    "retrieval results or an expected source label."
                )
            record.update({
                "ranked_citations": retrieved,
                "relevant_citations": [expected_source],
                "expected_source": expected_source,
            })
        records.append(record)

    if not records:
        raise ValueError("The saved run contains no successful cases to convert.")
    metrics = evaluate_offline(records, k=5)
    if not metrics["citation_cases"] or not metrics["source_cases"] or not metrics["refusal"]["total"]:
        raise ValueError("The saved run does not cover citation, source, and refusal metrics.")
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", default="results/quick_benchmark_2026-10-10.json",
        help="Path to a saved LearnLens quick-benchmark JSON run.",
    )
    parser.add_argument(
        "--output-dir", default="mlops/review",
        help="Directory for review-only JSONL and draft report outputs.",
    )
    args = parser.parse_args()
    source = Path(args.input)
    payload = json.loads(source.read_text(encoding="utf-8-sig"))
    records = convert_cases(payload)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    benchmark_path = output_dir / "quick_benchmark_2026-10-10.draft.jsonl"
    benchmark_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
        encoding="utf-8",
    )
    report = {
        "schema_version": 1,
        "status": "draft_unreviewed",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "metrics": evaluate_offline(records, k=5),
        "environment": {
            "source_run": str(source).replace("\\", "/"),
            "source_run_status": payload.get("run_status"),
            "source_generation_model": payload.get("generation_model"),
            "git_revision": payload.get("git_revision"),
        },
        "review_note": (
            "Draft conversion of an existing saved quick-benchmark run. "
            "Review provenance, labels, case coverage, and adequacy before using "
            "as a baseline. No CI quality thresholds are assigned."
        ),
    }
    report_path = output_dir / "quick_benchmark_baseline.draft.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(records)} recorded cases to {benchmark_path}")
    print(f"Wrote unreviewed baseline candidate to {report_path}")
    print(json.dumps(report["metrics"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
