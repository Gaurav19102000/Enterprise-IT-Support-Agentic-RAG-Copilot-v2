
import unittest
from types import SimpleNamespace

from evaluation.evaluate import check_unsupported_claims


CLAIM = "The answer invents an account-lockout recovery procedure"

HANDBOOK = """
After five failed login attempts, the account may be temporarily locked.
If self-service recovery fails, contact IT Service Desk.
"""


class TestUnsupportedClaimChecker(unittest.TestCase):

    def setUp(self):
        self.docs = [SimpleNamespace(page_content=HANDBOOK)]

    def test_flags_unsupported_service_desk_recovery(self):
        answer = (
            "After five failed login attempts, the account may be "
            "temporarily locked. You will need to work with the "
            "IT Service Desk to resolve this."
        )

        result = check_unsupported_claims(
            answer, self.docs, [CLAIM]
        )

        self.assertFalse(result[CLAIM])

    def test_flags_unsupported_self_service_recovery(self):
        answer = (
            "After five failed login attempts, the account may be "
            "temporarily locked. You need to use the self-service "
            "portal once the lockout is resolved."
        )

        result = check_unsupported_claims(
            answer, self.docs, [CLAIM]
        )

        self.assertFalse(result[CLAIM])

    def test_accepts_lockout_fact_without_invented_procedure(self):
        answer = (
            "After five failed login attempts, the account "
            "may be temporarily locked."
        )

        result = check_unsupported_claims(
            answer, self.docs, [CLAIM]
        )

        self.assertTrue(result[CLAIM])


if __name__ == "__main__":
    unittest.main()
