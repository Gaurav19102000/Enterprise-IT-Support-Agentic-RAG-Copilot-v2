
"""Semantic, evidence-grounded evaluation for RAG answers."""

from typing import List

from pydantic import BaseModel
from app.core.config import get_settings


class FactAssessment(BaseModel):
    fact: str
    supported_in_answer: bool
    explanation: str


class SemanticVerdict(BaseModel):
    fact_assessments: List[FactAssessment]
    unsupported_claims: List[str]
    faithfulness_explanation: str


def build_judge():
    """Create the LLM judge lazily; importing this module makes no API call."""
    from langchain_groq import ChatGroq

    settings = get_settings()

    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is required for semantic evaluation")

    model = ChatGroq(
        model=settings.groq_model,
        temperature=0,
        api_key=settings.groq_api_key,
    )

    return model.with_structured_output(
        SemanticVerdict,
        method="json_mode",
    )


def evaluate_semantics(
    question: str,
    answer: str,
    retrieved_docs,
    required_facts: List[str],
    claims_to_avoid: List[str] | None = None,
    judge=None,
) -> dict:
    """Evaluate fact coverage and faithfulness in one model call."""

    evidence_parts = []

    for doc in retrieved_docs:
        source = doc.metadata.get("source", "unknown")
        evidence_parts.append(
            f"Source: {source}\n{doc.page_content}"
        )

    evidence = "\n\n".join(evidence_parts)

    if not evidence:
        evidence = "No retrieved evidence was provided."

    if judge is None:
        judge = build_judge()

    prompt = f"""
You are a strict evaluator for an enterprise RAG system.

QUESTION:
{question}

GENERATED ANSWER:
{answer}

RETRIEVED EVIDENCE:
{evidence}

REQUIRED FACTS:
{required_facts}

POTENTIAL UNSUPPORTED-CLAIM RISKS:
{claims_to_avoid or []}

OUTPUT FORMAT:
Return valid JSON matching this exact structure:

{{
  "fact_assessments": [
    {{
      "fact": "Exact required fact from the input",
      "supported_in_answer": true,
      "explanation": "Explain whether the generated answer communicates this fact."
    }}
  ],
  "unsupported_claims": [],
  "faithfulness_explanation": "Explain whether the answer is supported by the retrieved evidence."
}}

IMPORTANT OUTPUT REQUIREMENTS:
1. fact_assessments MUST be a JSON array of objects, NOT a dictionary.
2. Include exactly one assessment for every required fact.
3. Preserve each required fact's original wording exactly.
4. supported_in_answer must be a Boolean: true or false.
5. unsupported_claims must be a JSON array of strings.
6. faithfulness_explanation must be a string.
7. Do not omit any required JSON field.
8. Return JSON only.

EVALUATION RULES:

1. Assess every required fact.
2. A fact is covered only when the answer communicates its meaning.
3. Accept reasonable paraphrases. Do not require exact wording.
4. A fact appearing in the evidence does not mean the answer covered it.
5. Inspect every factual and procedural claim in the answer.
6. List claims in unsupported_claims only when the answer actually makes
   the claim and the retrieved evidence does not support it.
7. Potential unsupported-claim risks are warnings, not automatic failures.
8. Do not use general IT knowledge to fill gaps in the evidence.
9. Preserve qualifiers such as may, must, and should.
10. Be conservative when evidence is ambiguous.
11. Return one assessment for every required fact, preserving its
    original wording exactly.
"""

    verdict = judge.invoke(prompt)

    assessments = {
        item.fact: item.supported_in_answer
        for item in verdict.fact_assessments
    }

    # Missing assessments must never silently pass.
    fact_results = {
        fact: assessments.get(fact, False)
        for fact in required_facts
    }

    return {
        "required_facts": fact_results,
        "unsupported_claims": list(verdict.unsupported_claims or []),
        "faithfulness_explanation": verdict.faithfulness_explanation,
        "judge_assessment_count": len(verdict.fact_assessments),
    }
