import unittest
from check_setup import problems


class SetupChecks(unittest.TestCase):
    def valid(self):
        return dict(token="fictional-test-token", client_id="42", mongodb_url="mongodb://localhost",
                    mongodb_name="test", nodes={"test": dict(host="localhost", port=2333, password="fictional")})

    def test_valid(self):
        self.assertEqual(problems(self.valid(), {}), [])

    def test_environment_fallback(self):
        data = self.valid()
        for field in ("token", "client_id", "mongodb_url", "mongodb_name"):
            data[field] = ""
        self.assertEqual(problems(data, dict(TOKEN="fictional", CLIENT_ID="42",
                                            MONGODB_URL="mongodb://localhost", MONGODB_NAME="test")), [])

    def test_empty_and_invalid(self):
        self.assertGreaterEqual(len(problems({}, {})), 5)
        self.assertTrue(problems([], {}))
        data = self.valid()
        data.update(client_id=True, mongodb_url="invalid", nodes={"test": dict(host="", port=True, password="CHANGE_ME")})
        self.assertEqual(len(problems(data, {})), 5)

    def test_diagnostics_never_echo_values(self):
        data = self.valid()
        data.update(client_id="private-test-marker", mongodb_url="private-test-marker",
                    nodes={"private-test-marker": "private-test-marker"})
        self.assertNotIn("private-test-marker", " ".join(problems(data, {})))
