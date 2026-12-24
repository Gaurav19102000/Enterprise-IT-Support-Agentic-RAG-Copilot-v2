
import json
import re
import unicodedata
from pathlib import Path

import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.rag.workflow import ask


DATASET_PATH = Path(__file__).parent / "golden_dataset.json"

with open(DATASET_PATH, "r", encoding="utf-8") as file:
    test_cases = json.load(file)


# Multiple acceptable expressions for each expected fact

FACT_PATTERNS = {
    "Use the self-service identity portal": [
        r"self[-\s]service identity portal"
    ],

    "Passwords must be at least 14 characters": [
        r"at least 14 characters",
        r"minimum.{0,15}14.{0,15}characters",
        r"14 characters minimum",
        r"(?:must be|minimum of|at least)\s*≥?\s*14\s*characters",
        r"≥\s*14\s*characters",
    ],

    "Five failed login attempts may temporarily lock the account": [
        r"five failed (?:login )?attempts",
        r"5 failed (?:login )?attempts",
        r"after\s*(?:five|5)\s*failed\s*(?:login\s*)?(?:attempts?|logins?)",
    ],

    "Contact the IT Service Desk if self-service reset fails": [
        r"self[-\s]service (?:recovery|reset).{0,100}fails?.{0,100}it service desk",
        r"it service desk.{0,100}self[-\s]service",
        r"self[-\s]service.{0,100}(?:fails?|does not work).{0,100}it service desk",
        r"portal.{0,100}(?:cannot|can't|does not|doesn't).{0,100}(?:recover|reset).{0,100}it service desk",
    ],

    "Never share passwords or MFA codes": [
        r"never share.{0,100}(?:password|mfa)",
        r"do not share.{0,100}(?:password|mfa)",
        r"don't share.{0,100}(?:password|mfa)",
    ],
}


# Patterns for known unsupported claims in the golden dataset.
# These detect whether the generated answer makes the claim.

UNSUPPORTED_CLAIM_PATTERNS = {
    "The user must authenticate using their current password": [
        r"current credentials",
        r"current password",
        r"authenticate with your current",
    ],

    "The answer invents an account-lockout recovery procedure": [
       r"(?:lockout|temporarily locked).{0,200}(?:need to|must|should|will need to|once).{0,120}(?:service desk|self[- ]service portal|unlock|resolve|regain access)",
       r"(?:service desk|self[- ]service portal).{0,120}(?:resolve|unlock|regain access).{0,100}(?:lockout|locked account)",
    ],

    "The employee must wait for the account lock to expire": [
        r"wait for the (?:temporary )?lock to (?:expire|clear)",
        r"wait until the account unlocks",
    ],

    "The portal sends a confirmation email": [
        r"confirmation\s*(?:screen|email|message)",
        r"receive.{0,40}confirmation",
        r"confirmation.{0,40}(?:email|screen|message)",
    ],

    "The IT Service Desk is the documented procedure for recovering a temporarily locked account": [
        r"temporarily locked[^.!?]{0,100}(?:work with|contact|open a request with).{0,100}it service desk",
        r"it service desk[^.!?]{0,100}regain access",
        r"temporarily locked[^.!?]{0,100}(?:reach out to|contact|work with).{0,60}(?:the )?(?:it )?service desk",
        r"temporarily locked[^.!?]{0,100}work with.{0,50}(?:it )?service desk.{0,80}(?:resolve|regain access|unlock)",
    ],

    "A specific password complexity requirement applies": [
        r"complexity rules?",
        r"mix of letters.{0,40}(?:numbers|symbols)",
        r"combination of letters.{0,40}(?:numbers|symbols)",
    ],
}


def normalize_text(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.lower()

    # Normalize Unicode hyphens and whitespace
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def check_required_facts(answer, required_facts):
    normalized_answer = normalize_text(answer)
    results = {}

    print("\n========== REQUIRED FACTS ==========")

    for fact in required_facts:
        patterns = FACT_PATTERNS.get(fact, [])

        matched_pattern = next(
            (
                pattern
                for pattern in patterns
                if re.search(pattern, normalized_answer)
            ),
            None
        )

        results[fact] = matched_pattern is not None

        print(f"\nFact: {fact}")
        print("Result:", "PASS" if results[fact] else "FAIL")

        if matched_pattern:
            print("Matched pattern:", matched_pattern)

    return results



def check_unsupported_claims(answer, retrieved_docs, unsupported_claims):
    normalized_answer = normalize_text(answer)

    # Keep evidence separated into individual sentences.
    evidence_sentences = []

    for doc in retrieved_docs:
        sentences = re.split(r"(?<=[.!?])\s+", doc.page_content)

        evidence_sentences.extend(
            normalize_text(sentence)
            for sentence in sentences
            if sentence.strip()
        )

    results = {}

    print("\n========== UNSUPPORTED CLAIM CHECK ==========")

    for claim in unsupported_claims:
        patterns = UNSUPPORTED_CLAIM_PATTERNS.get(claim)

        if not patterns:
            print(f"\nMissing pattern configuration: {claim}")
            results[claim] = False
            continue

        answer_match = any(
            re.search(pattern, normalized_answer)
            for pattern in patterns
        )

        # Require the complete claim pattern to appear
        # within one evidence sentence.
        evidence_match = any(
            re.search(pattern, sentence)
            for pattern in patterns
            for sentence in evidence_sentences
        )

        unsupported = answer_match and not evidence_match

        results[claim] = not unsupported

        print(f"\nClaim: {claim}")

        if unsupported:
            print("Result: FAIL - Unsupported claim detected")

        elif answer_match and evidence_match:
            print("Result: PASS - Claim supported by retrieved evidence")

        else:
            print("Result: PASS - Claim not present in generated answer")

    return results

def evaluate_test_case(test_case):
    result = ask(test_case["question"])

    answer = result.get("answer") or ""
    trace = result.get("trace") or []
    retrieved_docs = result.get("kb_docs", [])

    actual_documents = {
        citation.get("title")
        for citation in result.get("citations", [])
        if citation.get("title")
    }

    print("\n========== GENERATED ANSWER ==========")
    print(answer)

    print("\n========== RETRIEVED DOCUMENTS ==========")

    for doc in retrieved_docs:
        print("Source:", doc.metadata.get("source"))
        print(doc.page_content)

    # Check 1: Required facts
    fact_results = check_required_facts(
        answer,
        test_case["required_facts"]
    )

    # Check 2: Unsupported claims
    unsupported_results = check_unsupported_claims(
        answer,
        retrieved_docs,
        test_case.get("unsupported_claims_to_avoid", [])
    )

    # Overall evaluation checks
    checks = {
        "routing": any(
            "Router → KB" in step for step in trace
        ) == (test_case["expected_route"] == "KB"),

        "source": (
            result.get("source_used")
            == test_case["expected_source"]
        ),

        "document_retrieval": (
            test_case["expected_document"] in actual_documents
        ),

        "required_facts": all(fact_results.values()),

        "unsupported_claims": all(unsupported_results.values()),
    }

    print("\n========== EVALUATION RESULTS ==========")

    for name, passed in checks.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")

    print(
        f"\nTest score: {sum(checks.values())}/{len(checks)}"
    )

    return checks


def run_evaluation():
    total_passed = 0
    total_checks = 0
    test_count = 0

    for test_case in test_cases:
        print("\n" + "=" * 60)
        print("Test ID:", test_case["id"])
        print("Question:", test_case["question"])

        checks = evaluate_test_case(test_case)

        total_passed += sum(checks.values())
        total_checks += len(checks)
        test_count += 1

    print("\n========== FINAL EVALUATION SUMMARY ==========")
    print("Test cases:", test_count)
    print("Passed checks:", total_passed)
    print("Total checks:", total_checks)

    if total_checks:
        print(
            "Pass rate:",
            f"{total_passed / total_checks * 100:.2f}%"
        )


if __name__ == "__main__":
    run_evaluation()
