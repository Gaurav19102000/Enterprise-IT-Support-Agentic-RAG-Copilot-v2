
import unittest
from unittest.mock import patch, MagicMock

from app.rag import workflow


class TestAnswerCompleteness(unittest.TestCase):

    @patch("app.rag.workflow.llm")
    def test_mfa_prompt_requires_all_policy_details(self, mock_llm):
        mock_response = MagicMock()
        mock_response.content = (
            "MFA is mandatory for email, VPN, cloud administration, "
            "and other protected systems. Approved methods are the "
            "company authenticator app and registered hardware keys. "
            "SMS is allowed only when explicitly enabled as a recovery method."
        )

        mock_llm.return_value.invoke.return_value = mock_response

        state = {
            "question": "What is the company MFA policy?",
            "kb_docs": [
                MagicMock(
                    metadata={"source": "company_it_handbook.md"},
                    page_content=(
                        "MFA is mandatory for email, VPN, cloud administration, "
                        "and other protected systems. The approved methods are "
                        "the company authenticator app and registered hardware "
                        "keys. SMS should only be used when explicitly enabled "
                        "as a recovery method."
                    ),
                )
            ],
            "trace": [],
        }

        result = workflow.generate_from_kb(state)

        prompt = mock_llm.return_value.invoke.call_args.args[0]

        self.assertIn("systems where MFA is mandatory", prompt)
        self.assertIn("approved MFA methods", prompt)
        self.assertIn("restriction on SMS usage", prompt)

        self.assertIn("MFA is mandatory", result["answer"])
        self.assertIn("registered hardware keys", result["answer"])
        self.assertIn("recovery method", result["answer"])


if __name__ == "__main__":
    unittest.main()
