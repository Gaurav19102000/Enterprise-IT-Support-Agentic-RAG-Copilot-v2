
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
    # =====================================================
    # KB-001: PASSWORD RESET
    # =====================================================

    "Use the self-service identity portal": [
        r"self[-\s]service identity portal",
        r"identity portal.{0,50}self[-\s]service",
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

    # =====================================================
    # KB-002: VPN ACCESS
    # =====================================================

    "Employees outside office must use company VPN before internal systems": [
        r"(?:outside|away from|outside of) (?:the )?office.{0,120}(?:company )?vpn",
        r"(?:company )?vpn.{0,120}(?:before accessing|before using|to access) internal systems",
    ],

    "Install NovaSecure VPN from internal Software Portal": [
        r"novasecure vpn.{0,100}(?:software portal|internal portal)",
        r"(?:software portal|internal portal).{0,100}novasecure vpn",
    ],

    "Sign in using company email and password": [
        r"(?:sign|log) in.{0,100}company email.{0,60}password",
        r"company email.{0,60}password.{0,100}(?:sign|log) in",
    ],

    "Complete MFA": [
        r"(?:complete|perform|finish|pass).{0,30}mfa",
        r"mfa.{0,30}(?:verification|authentication)",
        r"multi[- ]factor authentication",
    ],

    "Choose closest corporate gateway": [
        r"(?:choose|select|connect to).{0,50}(?:closest|nearest).{0,50}corporate gateway",
        r"corporate gateway.{0,50}(?:closest|nearest)",
    ],

    "If failure check internet, restart client, try another gateway": [
        r"(?:check|verify).{0,40}internet.{0,150}restart.{0,60}(?:vpn )?client.{0,150}(?:another|different).{0,40}gateway",
        r"restart.{0,60}(?:vpn )?client.{0,150}(?:try|select).{0,40}(?:another|different).{0,40}gateway",
    ],

    "Do not disable endpoint security or firewall": [
        r"(?:do not|don't|never|must not).{0,60}(?:disable|turn off).{0,60}(?:endpoint security|firewall)",
        r"(?:endpoint security|firewall).{0,60}(?:must remain enabled|should remain enabled)",
    ],

    "If continues open IT ticket with screenshot": [
        r"(?:open|create|raise|submit).{0,60}(?:an )?it ticket.{0,100}screenshot",
        r"it ticket.{0,100}screenshot",
        r"screenshot.{0,100}it ticket",
    ],

    # =====================================================
    # KB-003: MFA METHODS
    # =====================================================

    "MFA is mandatory for email, VPN, cloud administration, and other protected systems": [
        r"mfa.{0,150}(?:mandatory|required).{0,200}(?:email|vpn)",
        r"(?:email|vpn).{0,150}(?:mandatory|required).{0,100}mfa",
        r"multi[- ]factor authentication.{0,100}(?:email|vpn)",
    ],

    "The company authenticator app is an approved MFA method": [
        r"(?:approved|authorized|supported).{0,60}(?:company )?authenticator app",
        r"(?:company )?authenticator app.{0,60}(?:approved|authorized|supported)",
    ],

    "Registered hardware keys are an approved MFA method": [
        r"(?:approved|authorized|supported).{0,60}registered hardware keys",
        r"registered hardware keys.{0,60}(?:approved|authorized|supported)",
    ],

    "SMS is allowed only when explicitly enabled as a recovery method": [
        r"sms.{0,100}(?:only|solely).{0,100}(?:explicitly enabled|enabled).{0,60}recovery",
        r"sms.{0,100}recovery method.{0,100}(?:explicitly enabled|enabled)",
        r"(?:explicitly enabled|enabled).{0,100}sms.{0,60}recovery",
    ],

    # =====================================================
    # KB-004: SOFTWARE INSTALLATION
    # =====================================================

    "Install business software only from company Software Portal": [
        r"(?:install|download).{0,100}business software.{0,100}(?:only|exclusively).{0,100}software portal",
        r"software portal.{0,100}(?:only|exclusively).{0,100}business software",
    ],

    "Unlisted software requires manager approval": [
        r"(?:unlisted|not listed|not available).{0,100}software.{0,100}manager approval",
        r"manager approval.{0,100}(?:unlisted|not listed)",
    ],

    "Unlisted software requires IT security review": [
        r"(?:unlisted|not listed|not available).{0,100}software.{0,100}it security review",
        r"it security review.{0,100}(?:unlisted|not listed)",
    ],

    "Admin access is not granted simply to install unapproved apps": [
        r"(?:admin|administrator) access.{0,120}(?:not granted|not provided|cannot be granted).{0,100}(?:install|unapproved)",
        r"(?:install|installation).{0,100}unapproved.{0,100}(?:admin|administrator) access",
    ],

    # =====================================================
    # KB-005: LOST OR STOLEN LAPTOP
    # =====================================================

    "Immediately report a lost or stolen laptop to IT Service Desk and manager": [
        r"(?:immediately|right away|as soon as possible).{0,120}(?:report|notify).{0,120}it service desk.{0,100}manager",
        r"(?:report|notify).{0,100}it service desk.{0,100}manager",
        r"it service desk.{0,100}manager.{0,100}(?:lost|stolen) laptop",
    ],

    "Provide the asset tag if available": [
        r"(?:provide|share|include).{0,50}asset tag",
        r"asset tag.{0,50}(?:if available|when available)",
    ],

    "Provide the laptop's last known location": [
        r"(?:provide|share|include|report).{0,60}last known location",
        r"last known location",
    ],

    "IT initiates device lock or wipe": [
        r"it.{0,100}(?:initiate|begin|perform|start).{0,60}(?:device )?(?:lock|wipe)",
        r"(?:device )?(?:lock|wipe).{0,100}it",
    ],

    "IT coordinates with Security": [
        r"it.{0,100}coordinat(?:e|es|ing).{0,60}security",
        r"security.{0,100}it.{0,60}coordinat",
    ],

    "Employees should not attempt remote recovery themselves": [
        r"(?:do not|don't|should not|must not|never).{0,100}(?:attempt|try).{0,60}(?:remote )?recovery",
        r"(?:remote )?recovery.{0,100}(?:yourself|themselves|on your own)",
    ],

    # =====================================================
    # KB-006: IT TICKET PRIORITIES
    # =====================================================

    "P1 means a company-wide outage or critical security issue": [
        r"p1.{0,100}(?:company[- ]wide outage|critical security)",
        r"(?:company[- ]wide outage|critical security).{0,100}p1",
    ],

    "P2 means major teams are blocked without a workaround": [
       r"p2.{0,120}(?:major teams?|team).{0,100}(?:are )?blocked.{0,100}(?:no|without) a? workaround",
       r"major teams?.{0,100}(?:are )?blocked.{0,100}p2",
    ],
    "P3 means an individual user is blocked or degraded with a limited workaround": [
        r"p3.{0,150}(?:individual user|single user).{0,100}(?:blocked|degraded).{0,100}(?:limited )?workaround",
        r"individual user.{0,100}(?:blocked|degraded).{0,100}p3",
    ],

    "P4 means standard requests, information, or low-impact issues": [
        r"p4.{0,120}(?:standard request|information|low impact)",
        r"(?:standard request|low impact).{0,100}p4",
    ],

    # =====================================================
    # KB-007: EMAIL TROUBLESHOOTING
    # =====================================================

    "Determine whether one user or multiple users are affected": [
        r"(?:determine|check|identify).{0,100}(?:one|single) user.{0,100}(?:multiple|several|many) users",
        r"(?:one|single) user.{0,100}(?:multiple|several|many) users",
        r"(?:multiple|several|many) users.{0,100}(?:one|single) user",
    ],

    "Check network and service dashboard": [
        r"(?:check|verify).{0,60}network.{0,100}service dashboard",
        r"service dashboard.{0,100}network",
    ],

    "For a single user, sign out and sign back in": [
        r"(?:single|one) user.{0,100}(?:sign|log) out.{0,100}(?:sign|log) in",
        r"(?:sign|log) out.{0,100}(?:sign|log) back in",
    ],

    "Verify mailbox quota": [
        r"(?:check|verify|review).{0,40}mailbox quota",
        r"mailbox quota",
    ],

    "Test the web client": [
        r"(?:test|try|check).{0,40}web client",
        r"web client.{0,40}(?:test|try)",
    ],

    "For a widespread incident, do not ask every user to reinstall the email app": [
        r"(?:widespread|company[- ]wide|multiple[- ]user).{0,150}(?:do not|don't|should not).{0,100}reinstall",
        r"(?:do not|don't|should not).{0,100}(?:ask|tell).{0,100}(?:every|each|all) users.{0,100}reinstall",
    ],

    "Escalate suspected service incidents": [
        r"(?:escalate|raise|report).{0,100}(?:suspected|potential).{0,60}service incident",
        r"(?:suspected|potential).{0,60}service incident.{0,100}escalat",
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
