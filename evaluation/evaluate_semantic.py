import hashlib
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.rag.workflow import ask

from evaluation.evaluate import (
    UNSUPPORTED_CLAIM_PATTERNS,
    check_required_facts,
    check_unsupported_claims,
)

from evaluation.semantic_judge import (
    build_judge,
    evaluate_semantics,
)


DATASET_PATH = Path(__file__).parent / "golden_dataset.json"
RESULTS_PATH = Path(__file__).parent / "semantic_results.json"

def calculate_dataset_fingerprint(test_cases):
    """Create a stable hash to detect changes in the golden dataset."""

    dataset_content = json.dumps(
        test_cases,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        dataset_content.encode("utf-8")
    ).hexdigest()

MAX_RETRIES = 4
RETRY_DELAYS = [5, 15, 30]


def save_results(data):
    """Save results atomically to avoid losing completed evaluations."""

    temp_path = RESULTS_PATH.with_suffix(".tmp")

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    temp_path.replace(RESULTS_PATH)


def load_results():
    """Load previous evaluation results."""

    if not RESULTS_PATH.exists():
        return {"tests": {}}

    with open(RESULTS_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict) or not isinstance(
        data.get("tests"), dict
    ):
        raise ValueError("Invalid semantic_results.json structure")

    return data


def call_with_retry(function, description):
    """Retry temporary API errors with increasing delays."""

    for attempt in range(MAX_RETRIES):

        try:
            return function()

        except Exception as error:

            message = str(error).lower()

            retryable = any(
                term in message
                for term in [
                    "429",
                    "rate_limit",
                    "rate limit",
                    "500",
                    "502",
                    "503",
                    "504",
                    "timeout",
                    "temporarily unavailable",
                ]
            )

            if not retryable or attempt == MAX_RETRIES - 1:
                raise

            delay = RETRY_DELAYS[attempt]

            print(
                f"\nTemporary API error during {description}."
                f"\nRetrying in {delay} seconds..."
            )

            time.sleep(delay)

    raise RuntimeError("Retry attempts exhausted")


class RetryingJudge:
    """Add retry handling around semantic judge calls."""

    def __init__(self, judge):
        self.judge = judge

    def invoke(self, prompt):
        return call_with_retry(
            lambda: self.judge.invoke(prompt),
            "semantic judge",
        )


def evaluate_test_case(test_case, judge=None, ask_fn=ask):

    result = call_with_retry(
        lambda: ask_fn(test_case["question"]),
        "RAG answer generation",
    )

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

    # LAYER 1: REGEX EVALUATION

    print("\n========== REGEX EVALUATION ==========")

    regex_fact_results = check_required_facts(
        answer,
        test_case["required_facts"],
    )

    print("\n========== UNSUPPORTED CLAIM CHECK ==========")

    all_claims = test_case.get(
        "unsupported_claims_to_avoid", []
    )

    configured_claims = [
        claim
        for claim in all_claims
        if claim in UNSUPPORTED_CLAIM_PATTERNS
    ]

    unconfigured_claims = [
        claim
        for claim in all_claims
        if claim not in UNSUPPORTED_CLAIM_PATTERNS
    ]

    regex_claim_results = check_unsupported_claims(
        answer,
        retrieved_docs,
        configured_claims,
    )

    for claim in unconfigured_claims:
        regex_claim_results[claim] = None
        print(f"SKIPPED [no regex pattern]: {claim}")

    # LAYER 2: SEMANTIC EVALUATION

    print("\n========== SEMANTIC EVALUATION ==========")

    semantic_result = evaluate_semantics(
        question=test_case["question"],
        answer=answer,
        retrieved_docs=retrieved_docs,
        required_facts=list(test_case["required_facts"]),
        claims_to_avoid=all_claims,
        judge=judge,
    )

    semantic_fact_results = semantic_result["required_facts"]

    # LAYER 3: DISAGREEMENT ANALYSIS

    print("\n========== EVALUATOR DISAGREEMENTS ==========")

    disagreements = []

    for fact in test_case["required_facts"]:

        regex_passed = regex_fact_results.get(fact, False)
        semantic_passed = semantic_fact_results.get(fact, False)

        if regex_passed != semantic_passed:
            disagreements.append(fact)

            print(
                f"DISAGREEMENT: {fact} | "
                f"Regex={regex_passed}, "
                f"Semantic={semantic_passed}"
            )

    if not disagreements:
        print("No disagreements between evaluators.")

    # LAYER 4: HYBRID FACT DECISION

    combined_fact_results = {
        fact: (
            regex_fact_results.get(fact, False)
            or semantic_fact_results.get(fact, False)
        )
        for fact in test_case["required_facts"]
    }

    print("\nCombined required fact coverage:")

    for fact, passed in combined_fact_results.items():

        method = (
            "regex"
            if regex_fact_results.get(fact, False)
            else "semantic judge"
            if semantic_fact_results.get(fact, False)
            else "neither"
        )

        print(
            f"{'PASS' if passed else 'FAIL'} "
            f"[{method}]: {fact}"
        )

    # LAYER 5: UNSUPPORTED CLAIM DECISION

    semantic_unsupported = semantic_result["unsupported_claims"]

    print("\nSemantic unsupported claims:")

    if semantic_unsupported:
        for claim in semantic_unsupported:
            print("FAIL:", claim)
    else:
        print("PASS: No unsupported claims reported by semantic judge.")

    print("\nSemantic explanation:")
    print(semantic_result["faithfulness_explanation"])

    regex_claim_failure = any(
        passed is False
        for passed in regex_claim_results.values()
    )

    combined_claim_check = (
        not regex_claim_failure
        and not semantic_unsupported
    )

    # LAYER 6: OVERALL EVALUATION

    checks = {
        "routing": any(
            "Router → KB" in step
            for step in trace
        ) == (
            test_case["expected_route"] == "KB"
        ),

        "source": (
            result.get("source_used")
            == test_case["expected_source"]
        ),

        "document_retrieval": (
            test_case["expected_document"]
            in actual_documents
        ),

        "required_facts": all(
            combined_fact_results.values()
        ),

        "unsupported_claims": combined_claim_check,
    }

    print("\n========== HYBRID EVALUATION RESULTS ==========")

    for name, passed in checks.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")

    score = sum(checks.values())

    print(f"\nTest score: {score}/{len(checks)}")

    return {
        **checks,
        "checks": checks,
        "score": score,
        "total_checks": len(checks),
        "regex_fact_results": regex_fact_results,
        "semantic_fact_results": semantic_fact_results,
        "combined_fact_results": combined_fact_results,
        "disagreements": disagreements,
        "semantic_unsupported_claims": semantic_unsupported,
        "faithfulness_explanation": semantic_result[
            "faithfulness_explanation"
        ],
        "judge_assessment_count": semantic_result[
            "judge_assessment_count"
        ],
    }


def run_evaluation(judge=None):

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        test_cases = json.load(file)

    # Identify the exact version of the golden dataset.
    current_fingerprint = calculate_dataset_fingerprint(test_cases)

    saved_results = load_results()
    saved_tests = saved_results["tests"]

    previous_fingerprint = saved_results.get("dataset_fingerprint")

    # Never reuse results from an unknown or different dataset version.
    if saved_tests and not previous_fingerprint:
        raise ValueError(
            "Existing results have no dataset fingerprint. "
            "Rename semantic_results.json before starting a fresh evaluation."
        )

    if (
        previous_fingerprint
        and previous_fingerprint != current_fingerprint
    ):
        raise ValueError(
            "Golden dataset has changed since the previous evaluation. "
            "Rename semantic_results.json to preserve the old results "
            "and start a fresh evaluation."
        )

    # Store the fingerprint before making any API calls.
    saved_results["dataset_fingerprint"] = current_fingerprint
    save_results(saved_results)

    if judge is None:
        judge = build_judge()

    judge = RetryingJudge(judge)

    print("\n========== RESUMABLE HYBRID EVALUATION ==========")

    completed_count = sum(
        1
        for item in saved_tests.values()
        if item.get("status") == "completed"
    )

    print("Previously completed tests:", completed_count)
    print("Total dataset tests:", len(test_cases))

    for test_case in test_cases:

        test_id = test_case["id"]

        previous = saved_tests.get(test_id, {})

        if previous.get("status") == "completed":
            print(f"\nSkipping {test_id}: already completed.")
            continue

        print("\n" + "=" * 60)
        print("Test ID:", test_id)
        print("Question:", test_case["question"])

        saved_tests[test_id] = {
            "status": "running"
        }
        save_results(saved_results)

        try:
            checks = evaluate_test_case(
                test_case,
                judge=judge,
            )

            saved_tests[test_id] = {
                "status": "completed",
                **checks,
            }

            save_results(saved_results)

            print(f"\nSaved completed result for {test_id}.")

        except Exception as error:

            saved_tests[test_id] = {
                "status": "failed",
                "error": str(error),
            }

            save_results(saved_results)

            print(f"\nEvaluation failed for {test_id}: {error}")
            print("Failure saved. You can resume later.")
            break

    # FINAL SUMMARY FROM SAVED RESULTS

    completed = [
        item
        for item in saved_tests.values()
        if item.get("status") == "completed"
    ]

    total_passed = sum(
        item["score"]
        for item in completed
    )

    total_checks = sum(
        item["total_checks"]
        for item in completed
    )

    print("\n========== HYBRID EVALUATION SUMMARY ==========")

    print("Completed test cases:", len(completed))
    print("Total dataset cases:", len(test_cases))
    print("Passed checks:", total_passed)
    print("Total checks:", total_checks)
    print("Incomplete cases:", len(test_cases) - len(completed))

    if total_checks:
        print(
            f"Completed-case pass rate: "
            f"{total_passed / total_checks * 100:.2f}%"
        )

    print("Results file:", RESULTS_PATH)


if __name__ == "__main__":

    print(
        "Hybrid evaluation uses regex checks "
        "and an LLM judge."
    )

    print(
        "This script makes real model and judge API calls."
    )

    run_evaluation()
