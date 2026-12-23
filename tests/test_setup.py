import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from check_setup import problems, load_environment


class SetupChecks(unittest.TestCase):
    def valid(self):
        return dict(token="fictional-test-token", client_id="42", mongodb_url="mongodb://localhost",
                    mongodb_name="test", nodes={"test": dict(host="localhost", port=2333, password="fictional")})

    def test_valid(self):
        self.assertEqual(problems(self.valid(), {}), [])

    def test_environment_fallback(self):
        data = self.valid()
        for field in ("token", "mongodb_url", "mongodb_name"):
            data[field] = ""
        data["client_id"] = 0
        self.assertEqual(problems(data, dict(TOKEN="fictional", CLIENT_ID="42",
                                            MONGODB_URL="mongodb://localhost", MONGODB_NAME="test")), [])

    def test_client_id_matches_runtime_fallback(self):
        env = {"CLIENT_ID": "42"}
        data = self.valid()
        for invalid in ("", None, "abc"):
            data["client_id"] = invalid
            self.assertTrue(any("client_id" in msg for msg in problems(data, env)))
        for fallback in (0, "0"):
            data["client_id"] = fallback
            self.assertEqual(problems(data, env), [])
        data.pop("client_id")
        self.assertEqual(problems(data, env), [])

    def test_project_dotenv_and_exported_precedence(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"CLIENT_ID": "99"}, clear=True):
            root = Path(temp)
            (root / ".env").write_text("TOKEN=synthetic-only\nCLIENT_ID=42\nMONGODB_URL=mongodb://localhost\nMONGODB_NAME=test\n", encoding="utf-8")
            env = load_environment(root)
            self.assertEqual(env["CLIENT_ID"], "99")
            data = self.valid()
            for field in ("token", "mongodb_url", "mongodb_name"):
                data[field] = ""
            data["client_id"] = 0
            self.assertEqual(problems(data, env), [])
            self.assertEqual(env["TOKEN"], "synthetic-only")
            with patch.dict(os.environ, {}, clear=True):
                dotenv_env = load_environment(root)
                self.assertEqual(dotenv_env["CLIENT_ID"], "42")
                self.assertEqual(problems(data, dotenv_env), [])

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
