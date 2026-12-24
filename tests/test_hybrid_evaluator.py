import unittest
from types import SimpleNamespace

from evaluation.evaluate_semantic import evaluate_test_case


class FakeJudge:
    def __init__(self, fact_assessments=None, unsupported_claims=None):
        self.fact_assessments = fact_assessments or []
        self.unsupported_claims = unsupported_claims or []

    def invoke(self, prompt):
        return SimpleNamespace(
            fact_assessments=self.fact_assessments,
            unsupported_claims=self.unsupported_claims,
            faithfulness_explanation="Fake evaluation for integration testing.",
        )


class TestHybridEvaluator(unittest.TestCase):

    def setUp(self):
        self.test_case = {
            "id": "TEST-001",
            "question": "How do employees reset passwords?",
            "expected_route": "KB",
            "expected_source": "private_kb",
            "expected_document": "company_it_handbook.md",
            "required_facts": [
                "Use the self-service identity portal"
            ],
            "unsupported_claims_to_avoid": [],
        }

        self.fake_doc = SimpleNamespace(
            metadata={"source": "company_it_handbook.md"},
            page_content="Employees can reset passwords through the self-service identity portal.",
        )

    def fake_ask(self, question):
        return {
            "answer": "Employees can change credentials through the identity hub.",
            "trace": ["Router â†’ KB"],
            "kb_docs": [self.fake_doc],
            "citations": [{"title": "company_it_handbook.md"}],
            "source_used": "private_kb",
        }

    def test_reports_regex_semantic_disagreement(self):
        fact = self.test_case["required_facts"][0]

        # Make the answer match the existing regex pattern.
        def regex_matching_ask(question):
            result = self.fake_ask(question)
            result["answer"] = (
                "Employees must use the self-service identity portal "
                "to reset their passwords."
            )
            return result

        # Semantic judge deliberately disagrees with regex.
        judge = FakeJudge(
            fact_assessments=[
                SimpleNamespace(
                    fact=fact,
                    supported_in_answer=False,
                    explanation="The fact was not sufficiently communicated.",
                )
            ]
        )

        checks = evaluate_test_case(
            self.test_case,
            judge=judge,
            ask_fn=regex_matching_ask,
        )

        # OR-based combination means the regex PASS still counts.
        self.assertTrue(checks["required_facts"])
    def test_semantic_judge_rescues_regex_missed_fact(self):
        fact = self.test_case["required_facts"][0]

        judge = FakeJudge(
            fact_assessments=[
                SimpleNamespace(
                    fact=fact,
                    supported_in_answer=True,
                    explanation="The answer communicates the same meaning.",
                )
            ]
        )

        checks = evaluate_test_case(
            self.test_case,
            judge=judge,
            ask_fn=self.fake_ask,
        )

        self.assertTrue(checks["required_facts"])

    def test_semantic_unsupported_claim_fails_hybrid_check(self):
        judge = FakeJudge(
            unsupported_claims=[
                "The answer invents an unsupported recovery procedure."
            ]
        )

        checks = evaluate_test_case(
            self.test_case,
            judge=judge,
            ask_fn=self.fake_ask,
        )

        self.assertFalse(checks["unsupported_claims"])


if __name__ == "__main__":
    unittest.main()
