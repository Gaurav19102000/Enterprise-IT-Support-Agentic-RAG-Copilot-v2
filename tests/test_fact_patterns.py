
import unittest

from evaluation.evaluate import check_required_facts


class TestExpandedFactPatterns(unittest.TestCase):

    def test_vpn_access_facts(self):
        answer = """
        Employees outside the office must use company VPN before
        accessing internal systems. Install NovaSecure VPN from the
        internal Software Portal. Sign in using your company email
        and password, complete MFA, and choose the closest corporate
        gateway. If the connection fails, check your internet,
        restart the VPN client, and try another gateway.
        Do not disable endpoint security or firewall.
        If the problem continues, open an IT ticket with a screenshot.
        """

        facts = [
            "Employees outside office must use company VPN before internal systems",
            "Install NovaSecure VPN from internal Software Portal",
            "Sign in using company email and password",
            "Complete MFA",
            "Choose closest corporate gateway",
            "If failure check internet, restart client, try another gateway",
            "Do not disable endpoint security or firewall",
            "If continues open IT ticket with screenshot",
        ]

        results = check_required_facts(answer, facts)
        self.assertTrue(all(results.values()), results)

    def test_mfa_facts(self):
        answer = """
        MFA is mandatory for email, VPN, cloud administration,
        and other protected systems. Approved methods include the
        company authenticator app and registered hardware keys.
        SMS is permitted only when explicitly enabled as a
        recovery method.
        """

        facts = [
            "MFA is mandatory for email, VPN, cloud administration, and other protected systems",
            "The company authenticator app is an approved MFA method",
            "Registered hardware keys are an approved MFA method",
            "SMS is allowed only when explicitly enabled as a recovery method",
        ]

        results = check_required_facts(answer, facts)
        self.assertTrue(all(results.values()), results)

    def test_software_installation_facts(self):
        answer = """
        Install business software only from the company Software Portal.
        Unlisted software requires manager approval and IT security review.
        Admin access is not granted simply to install unapproved apps.
        """

        facts = [
            "Install business software only from company Software Portal",
            "Unlisted software requires manager approval",
            "Unlisted software requires IT security review",
            "Admin access is not granted simply to install unapproved apps",
        ]

        results = check_required_facts(answer, facts)
        self.assertTrue(all(results.values()), results)

    def test_lost_stolen_laptop_facts(self):
        answer = """
        Immediately report a lost or stolen laptop to IT Service Desk
        and your manager. Provide the asset tag if available and the
        last known location. IT initiates device lock or wipe and
        coordinates with Security. Employees should not attempt
        remote recovery themselves.
        """

        facts = [
            "Immediately report a lost or stolen laptop to IT Service Desk and manager",
            "Provide the asset tag if available",
            "Provide the laptop's last known location",
            "IT initiates device lock or wipe",
            "IT coordinates with Security",
            "Employees should not attempt remote recovery themselves",
        ]

        results = check_required_facts(answer, facts)
        self.assertTrue(all(results.values()), results)

    def test_ticket_priority_facts(self):
        answer = """
        P1 means a company-wide outage or critical security issue.
        P2 means major teams are blocked without a workaround.
        P3 means an individual user is blocked or degraded with a
        limited workaround. P4 means standard requests, information,
        or low-impact issues.
        """

        facts = [
            "P1 means a company-wide outage or critical security issue",
            "P2 means major teams are blocked without a workaround",
            "P3 means an individual user is blocked or degraded with a limited workaround",
            "P4 means standard requests, information, or low-impact issues",
        ]

        results = check_required_facts(answer, facts)
        self.assertTrue(all(results.values()), results)

    def test_email_troubleshooting_facts(self):
        answer = """
        Determine whether one user or multiple users are affected.
        Check the network and service dashboard. For a single user,
        sign out and sign back in, verify the mailbox quota, and test
        the web client. During a widespread incident, do not ask
        every user to reinstall the email app. Escalate suspected
        service incidents.
        """

        facts = [
            "Determine whether one user or multiple users are affected",
            "Check network and service dashboard",
            "For a single user, sign out and sign back in",
            "Verify mailbox quota",
            "Test the web client",
            "For a widespread incident, do not ask every user to reinstall the email app",
            "Escalate suspected service incidents",
        ]

        results = check_required_facts(answer, facts)
        self.assertTrue(all(results.values()), results)


if __name__ == "__main__":
    unittest.main()
