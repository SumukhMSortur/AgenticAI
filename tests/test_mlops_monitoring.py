"""Tests for LearnLens report-level regression monitoring."""
import unittest

from mlops.monitoring import compare_reports


class MonitoringTests(unittest.TestCase):
    def report(self, mrr, citation, source, refusal, revision):
        return {
            "environment": {"git_revision": revision},
            "metrics": {
                "mrr": mrr,
                "citation_coverage": citation,
                "source_correctness": source,
                "refusal": {"accuracy": refusal},
            },
        }

    def test_small_metric_change_within_tolerance_passes(self):
        baseline = self.report(.90, .95, .95, .90, "base")
        candidate = self.report(.87, .92, .92, .88, "candidate")
        self.assertEqual(compare_reports(baseline, candidate)["status"], "passed")

    def test_large_regression_fails(self):
        baseline = self.report(.90, .95, .95, .90, "base")
        candidate = self.report(.70, .95, .95, .90, "candidate")
        result = compare_reports(baseline, candidate)
        self.assertEqual(result["status"], "regression")
        self.assertFalse(result["comparisons"]["mrr"]["passed"])

    def test_report_records_revision_comparison(self):
        baseline = self.report(.8, .8, .8, .8, "base-sha")
        candidate = self.report(.8, .8, .8, .8, "new-sha")
        result = compare_reports(baseline, candidate)
        self.assertEqual(result["baseline_revision"], "base-sha")
        self.assertEqual(result["candidate_revision"], "new-sha")


if __name__ == "__main__":
    unittest.main()
