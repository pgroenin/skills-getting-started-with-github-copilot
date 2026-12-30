import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.app import activities, app


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.activities = {
            "Test Club": {
                "description": "A test activity",
                "schedule": "Fridays",
                "max_participants": 10,
                "participants": [],
            }
        }
        self.activity_patch = patch.dict(activities, self.activities, clear=True)
        self.activity_patch.start()
        self.addCleanup(self.activity_patch.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_root_redirects_to_static_index(self):
        response = self.client.get("/", follow_redirects=False)

        self.assertEqual(response.status_code, 307)
        self.assertEqual(response.headers["location"], "/static/index.html")

    def test_activities_reflect_registration_changes(self):
        response = self.client.get("/activities")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), self.activities)

        self.client.post(
            "/activities/Test Club/signup", params={"email": "student@example.com"}
        )
        self.assertEqual(
            self.client.get("/activities").json()["Test Club"]["participants"],
            ["student@example.com"],
        )

        self.client.delete(
            "/activities/Test Club/signup", params={"email": "student@example.com"}
        )
        self.assertEqual(
            self.client.get("/activities").json()["Test Club"]["participants"], []
        )


if __name__ == "__main__":
    unittest.main()
