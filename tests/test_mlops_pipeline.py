"""Tests for LearnLens MLOps evaluation pipeline (standard-library only)."""
import json
import tempfile
import unittest
from pathlib import Path

from mlops.pipeline import evaluate_records, load_jsonl, run_pipeline


class PipelineTests(unittest.TestCase):
    def records(self):
        return [
            {
                "ranked_citations": ["notes.pdf, Page 4", "notes.pdf, Page 2"],
                "relevant_citations": ["notes.pdf, Page 2"],
                "answer": "The answer is grounded [notes.pdf, Page 2].",
                "citations": ["notes.pdf, Page 2"],
                "expected_source": "notes.pdf, Page 2",
                "should_refuse": False,
                "refused": False,
            },
            {
                "answer": "I cannot find this in the provided material.",
                "citations": [],
                "should_refuse": True,
                "refused": True,
            },
        ]

    def test_metrics_and_quality_gate(self):
        result = evaluate_records(self.records(), {
            "mrr": 0.5,
            "citation_coverage": 1.0,
            "source_correctness": 1.0,
            "refusal_accuracy": 1.0,
        })
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["record_count"], 2)
        self.assertTrue(all(x["passed"] for x in result["quality_gates"].values()))

    def test_quality_gate_fails_when_threshold_not_met(self):
        result = evaluate_records(self.records(), {
            "mrr": 1.0,
            "citation_coverage": 0.1,
            "source_correctness": 0.1,
            "refusal_accuracy": 0.1,
        })
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["quality_gates"]["mrr"]["passed"])

    def test_jsonl_load_and_report_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "benchmark.jsonl"
            source.write_text(
                "".join(json.dumps(row) + "\n" for row in self.records()),
                encoding="utf-8",
            )
            self.assertEqual(len(load_jsonl(source)), 2)
            result = run_pipeline(source, root / "out", {
                "mrr": 0.1,
                "citation_coverage": 0.1,
                "source_correctness": 0.1,
                "refusal_accuracy": 0.1,
            })
            self.assertTrue((root / "out" / "evaluation_report.json").exists())
            self.assertEqual(result["record_count"], 2)

    def test_invalid_jsonl_reports_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bad.jsonl"
            source.write_text(
                json.dumps(self.records()[0]) + "\nnot-json\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "line 2"):
                load_jsonl(source)

    def test_jsonl_rejects_missing_required_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "incomplete.jsonl"
            source.write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing required fields"):
                load_jsonl(source)

    def test_quality_gate_rejects_missing_metric_categories(self):
        with self.assertRaisesRegex(ValueError, "no answerable citation cases"):
            evaluate_records([{
                "ranked_citations": [],
                "relevant_citations": [],
                "answer": "",
                "citations": [],
                "expected_source": "",
                "should_refuse": True,
                "refused": True,
            }], {
                "mrr": 0.1,
                "citation_coverage": 0.1,
                "source_correctness": 0.1,
                "refusal_accuracy": 0.1,
            })

    def test_quality_gate_rejects_out_of_range_threshold(self):
        with self.assertRaisesRegex(ValueError, "at most 1"):
            evaluate_records(self.records(), {
                "mrr": 1.1,
                "citation_coverage": 0.1,
                "source_correctness": 0.1,
                "refusal_accuracy": 0.1,
            })

    def test_quality_gate_requires_all_nonzero_thresholds(self):
        with self.assertRaisesRegex(ValueError, "Provide all four"):
            evaluate_records(self.records())
        with self.assertRaisesRegex(ValueError, "greater than 0"):
            evaluate_records(self.records(), {
                "mrr": 0.0,
                "citation_coverage": 0.1,
                "source_correctness": 0.1,
                "refusal_accuracy": 0.1,
            })


if __name__ == "__main__":
    unittest.main()
