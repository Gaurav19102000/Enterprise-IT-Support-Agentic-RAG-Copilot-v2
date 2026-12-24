import unittest
from types import SimpleNamespace

from evaluation.semantic_judge import evaluate_semantics


class FakeJudge:
    def __init__(self, verdict):
        self.verdict = verdict
        self.received_prompt = None

    def invoke(self, prompt):
        self.received_prompt = prompt
        return self.verdict


class TestSemanticJudge(unittest.TestCase):

    def setUp(self):
        self.docs = [
            SimpleNamespace(
                metadata={"source": "company_it_handbook.md"},
                page_content="Passwords must be at least 14 characters."
            )
        ]

    def test_accepts_semantically_supported_fact(self):
        judge = FakeJudge(SimpleNamespace(
            fact_assessments=[
                SimpleNamespace(
                    fact="Passwords must be at least 14 characters",
                    supported_in_answer=True,
                    explanation="The answer communicates the same requirement."
                )
            ],
            unsupported_claims=[],
            faithfulness_explanation="The answer is supported."
        ))

        result = evaluate_semantics(
            question="What is the password length requirement?",
            answer="Your password needs to contain at least fourteen characters.",
            retrieved_docs=self.docs,
            required_facts=["Passwords must be at least 14 characters"],
            judge=judge,
        )

        self.assertTrue(
            result["required_facts"]["Passwords must be at least 14 characters"]
        )

    def test_missing_fact_assessment_fails_closed(self):
        judge = FakeJudge(SimpleNamespace(
            fact_assessments=[],
            unsupported_claims=[],
            faithfulness_explanation="No assessment returned."
        ))

        result = evaluate_semantics(
            question="What is the password policy?",
            answer="Use a strong password.",
            retrieved_docs=self.docs,
            required_facts=["Passwords must be at least 14 characters"],
            judge=judge,
        )

        self.assertFalse(
            result["required_facts"]["Passwords must be at least 14 characters"]
        )

    def test_reports_unsupported_claims(self):
        judge = FakeJudge(SimpleNamespace(
            fact_assessments=[],
            unsupported_claims=["The portal sends a confirmation email."],
            faithfulness_explanation="The email claim is not supported by evidence."
        ))

        result = evaluate_semantics(
            question="How does password reset work?",
            answer="The portal sends a confirmation email.",
            retrieved_docs=self.docs,
            required_facts=[],
            judge=judge,
        )

        self.assertIn(
            "The portal sends a confirmation email.",
            result["unsupported_claims"]
        )

    def test_injected_judge_receives_evidence_without_api_call(self):
        judge = FakeJudge(SimpleNamespace(
            fact_assessments=[],
            unsupported_claims=[],
            faithfulness_explanation="No unsupported claims."
        ))

        evaluate_semantics(
            question="What is the password policy?",
            answer="Use a password of at least 14 characters.",
            retrieved_docs=self.docs,
            required_facts=[],
            judge=judge,
        )

        self.assertIn("company_it_handbook.md", judge.received_prompt)
        self.assertIn("Passwords must be at least 14 characters.", judge.received_prompt)


if __name__ == "__main__":
    unittest.main()
