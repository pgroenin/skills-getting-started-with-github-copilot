import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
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
        self.assertEqual(first.json(), {"message": "Signed up student@example.com for Test Club"})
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

    def test_unregister_removes_only_the_selected_registration(self):
        self.signup("Test Club")
        self.signup("Other Club")
        response = self.client.delete(
            "/activities/Test Club/signup", params={"email": "student@example.com"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "Unregistered student@example.com from Test Club"})
        self.assertEqual(activities["Test Club"]["participants"], [])
        self.assertEqual(activities["Other Club"]["participants"], ["student@example.com"])
        self.assertEqual(self.signup("Test Club").status_code, 200)

    def test_unregister_missing_activity_or_participant(self):
        missing_activity = self.client.delete(
            "/activities/Missing Club/signup", params={"email": "student@example.com"}
        )
        missing_participant = self.client.delete(
            "/activities/Test Club/signup", params={"email": "student@example.com"}
        )

        self.assertEqual(missing_activity.status_code, 404)
        self.assertEqual(missing_activity.json()["detail"], "Activity not found")
        self.assertEqual(missing_participant.status_code, 404)
        self.assertEqual(missing_participant.json()["detail"], "Student is not signed up for this activity")

    def test_concurrent_unregistrations_remove_participant_once(self):
        self.signup("Test Club")
        with ThreadPoolExecutor(max_workers=10) as executor:
            responses = list(executor.map(
                lambda _: self.client.delete(
                    "/activities/Test Club/signup", params={"email": "student@example.com"}
                ),
                range(10),
            ))

        self.assertEqual(sorted(response.status_code for response in responses), [200] + [404] * 9)
        self.assertEqual(activities["Test Club"]["participants"], [])

    def test_email_is_required_for_signup_and_unregister(self):
        for method in (self.client.post, self.client.delete):
            with self.subTest(method=method.__name__):
                response = method("/activities/Test Club/signup")
                self.assertEqual(response.status_code, 422)
                self.assertEqual(activities["Test Club"]["participants"], [])

    def test_encoded_activity_and_email_can_be_registered_and_unregistered(self):
        activity = "Art & Design"
        email = "student+art@example.com"
        activities[activity] = {"participants": []}
        url = f"/activities/{quote(activity, safe='')}/signup"

        signup = self.client.post(url, params={"email": email})
        self.assertEqual(signup.status_code, 200)
        self.assertEqual(activities[activity]["participants"], [email])

        unregister = self.client.delete(url, params={"email": email})
        self.assertEqual(unregister.status_code, 200)
        self.assertEqual(activities[activity]["participants"], [])


if __name__ == "__main__":
    unittest.main()
