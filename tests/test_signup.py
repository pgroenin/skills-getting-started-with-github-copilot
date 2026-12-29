import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.app import activities, app


class SignupTests(unittest.TestCase):
    def setUp(self):
        self.activities = {
            "Test Club": {"participants": []},
            "Other Club": {"participants": []},
        }
        self.activity_patch = patch.dict(activities, self.activities, clear=True)
        self.activity_patch.start()
        self.addCleanup(self.activity_patch.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def signup(self, activity, email="student@example.com"):
        return self.client.post(
            f"/activities/{activity}/signup",
            params={"email": email},
        )

    def test_duplicate_signup_is_rejected(self):
        first = self.signup("Test Club")
        second = self.signup("Test Club")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.json()["detail"], "Student is already signed up for this activity")
        self.assertEqual(activities["Test Club"]["participants"], ["student@example.com"])

    def test_same_email_can_join_another_activity(self):
        self.assertEqual(self.signup("Test Club").status_code, 200)
        self.assertEqual(self.signup("Other Club").status_code, 200)

    def test_unknown_activity_is_not_found(self):
        self.assertEqual(self.signup("Missing Club").status_code, 404)

    def test_concurrent_duplicate_signups_are_rejected(self):
        with ThreadPoolExecutor(max_workers=10) as executor:
            responses = list(executor.map(lambda _: self.signup("Test Club"), range(10)))

        self.assertEqual(sorted(response.status_code for response in responses), [200] + [400] * 9)
        self.assertEqual(activities["Test Club"]["participants"], ["student@example.com"])


if __name__ == "__main__":
    unittest.main()
