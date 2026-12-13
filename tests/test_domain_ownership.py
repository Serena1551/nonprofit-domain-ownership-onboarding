import unittest

from src.domain_ownership import OnboardingDecision, decide_onboarding


class FakeClient:
    def __init__(self, verified):
        self.verified = verified
        self.calls = []

    def get_domain(self, domain):
        self.calls.append(("get_domain", domain))
        return {"ok": True, "data": {"zone_id": "zone-npo"}}

    def upsert_txt(self, zone_id, name, content):
        self.calls.append(("upsert_txt", zone_id, name, content))
        return {"ok": True, "data": {}}

    def verify_domain(self, domain):
        self.calls.append(("verify_domain", domain))
        return {"ok": True, "data": {"verified": self.verified}}

    def user_by_email(self, email):
        self.calls.append(("user_by_email", email))
        return {"ok": True, "data": {"email": email, "role": "nonprofit_admin"}}


class DomainOwnershipTest(unittest.TestCase):
    def test_unverified_domain_stops_before_user_resolution(self):
        client = FakeClient(verified=False)
        decision = decide_onboarding(client, "care.example", "admin@care.example", "@", "txt-token")
        self.assertEqual(decision, OnboardingDecision("care.example", False, None, "domain_not_verified"))
        self.assertNotIn(("user_by_email", "admin@care.example"), client.calls)
        self.assertIn(("upsert_txt", "zone-npo", "@", "txt-token"), client.calls)


if __name__ == "__main__":
    unittest.main()
