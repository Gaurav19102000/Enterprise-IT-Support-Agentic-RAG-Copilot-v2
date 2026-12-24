import unittest
from unittest.mock import patch

from evaluation.evaluate_semantic import call_with_retry


class TestRetryLogic(unittest.TestCase):

    def test_successful_call_does_not_retry(self):
        mock_function = unittest.mock.Mock(return_value="success")

        result = call_with_retry(
            mock_function,
            "test operation",
        )

        self.assertEqual(result, "success")
        mock_function.assert_called_once()

    def test_temporary_error_is_retried(self):
        mock_function = unittest.mock.Mock(
            side_effect=[
                Exception("429 rate limit"),
                "success",
            ]
        )

        with patch("evaluation.evaluate_semantic.time.sleep") as mock_sleep:
            result = call_with_retry(
                mock_function,
                "test operation",
            )

        self.assertEqual(result, "success")
        self.assertEqual(mock_function.call_count, 2)
        mock_sleep.assert_called_once_with(5)

    def test_permanent_error_is_not_retried(self):
        mock_function = unittest.mock.Mock(
            side_effect=Exception("Invalid API key")
        )

        with patch("evaluation.evaluate_semantic.time.sleep") as mock_sleep:
            with self.assertRaisesRegex(Exception, "Invalid API key"):
                call_with_retry(
                    mock_function,
                    "test operation",
                )

        mock_function.assert_called_once()
        mock_sleep.assert_not_called()

    def test_retries_stop_after_max_attempts(self):
        mock_function = unittest.mock.Mock(
            side_effect=Exception("503 service unavailable")
        )

        with patch("evaluation.evaluate_semantic.time.sleep") as mock_sleep:
            with self.assertRaisesRegex(
                Exception,
                "503 service unavailable",
            ):
                call_with_retry(
                    mock_function,
                    "test operation",
                )

        self.assertEqual(
            mock_function.call_count,
            4,
        )

        self.assertEqual(
            [call.args[0] for call in mock_sleep.call_args_list],
            [5, 15, 30],
        )


if __name__ == "__main__":
    unittest.main()