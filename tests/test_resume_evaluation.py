import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluation import evaluate_semantic as evaluator


class TestResumeEvaluation(unittest.TestCase):

    def setUp(self):
        self.test_cases = [
            {"id": "CASE-001", "question": "Question one"},
            {"id": "CASE-002", "question": "Question two"},
        ]

    def test_fingerprint_is_stable(self):
        first = evaluator.calculate_dataset_fingerprint(
            self.test_cases
        )
        second = evaluator.calculate_dataset_fingerprint(
            self.test_cases
        )

        self.assertEqual(first, second)

    def test_fingerprint_changes_when_dataset_changes(self):
        original = evaluator.calculate_dataset_fingerprint(
            self.test_cases
        )

        changed_cases = [
            *self.test_cases,
            {"id": "CASE-003", "question": "Question three"},
        ]

        changed = evaluator.calculate_dataset_fingerprint(
            changed_cases
        )

        self.assertNotEqual(original, changed)

    def test_changed_dataset_rejects_old_results(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            dataset_path = Path(temp_dir) / "dataset.json"
            results_path = Path(temp_dir) / "results.json"

            dataset_path.write_text(
                json.dumps(self.test_cases),
                encoding="utf-8",
            )

            results_path.write_text(
                json.dumps({
                    "dataset_fingerprint": "old-fingerprint",
                    "tests": {
                        "CASE-001": {"status": "completed"}
                    },
                }),
                encoding="utf-8",
            )

            with (
                patch.object(evaluator, "DATASET_PATH", dataset_path),
                patch.object(evaluator, "RESULTS_PATH", results_path),
            ):
                with self.assertRaisesRegex(
                    ValueError, "dataset has changed"
                ):
                    evaluator.run_evaluation(judge=object())

    def test_resume_skips_completed_and_retries_failed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            dataset_path = Path(temp_dir) / "dataset.json"
            results_path = Path(temp_dir) / "results.json"

            dataset_path.write_text(
                json.dumps(self.test_cases),
                encoding="utf-8",
            )

            fingerprint = evaluator.calculate_dataset_fingerprint(
                self.test_cases
            )

            results_path.write_text(
                json.dumps({
                    "dataset_fingerprint": fingerprint,
                    "tests": {
                        "CASE-001": {
                            "status": "completed",
                            "score": 5,
                            "total_checks": 5,
                        },
                        "CASE-002": {
                            "status": "failed",
                            "error": "Temporary API error",
                        },
                    },
                }),
                encoding="utf-8",
            )

            fake_result = {
                "checks": {"required_facts": True},
                "score": 5,
                "total_checks": 5,
            }

            with (
                patch.object(evaluator, "DATASET_PATH", dataset_path),
                patch.object(evaluator, "RESULTS_PATH", results_path),
                patch.object(
                    evaluator,
                    "evaluate_test_case",
                    return_value=fake_result,
                ) as mocked_evaluation,
            ):
                evaluator.run_evaluation(judge=object())

                mocked_evaluation.assert_called_once()

                self.assertEqual(
                    mocked_evaluation.call_args.args[0]["id"],
                    "CASE-002",
                )

            saved = json.loads(
                results_path.read_text(encoding="utf-8")
            )

            self.assertEqual(
                saved["tests"]["CASE-001"]["status"],
                "completed",
            )
            self.assertEqual(
                saved["tests"]["CASE-002"]["status"],
                "completed",
            )


if __name__ == "__main__":
    unittest.main()