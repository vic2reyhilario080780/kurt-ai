import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import typer
from typer.testing import CliRunner

from kurt.saas import client


class CloudLoginTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(temp) / "cloud-session.kurt-token"
        self.enterContext(patch.object(client, "SESSION_PATH", self.path))
        self.enterContext(patch.dict(os.environ, {"KURT_CLOUD_URL": "", "KURT_CLOUD_TOKEN": ""}))
        self.runner = CliRunner()
        self.app = typer.Typer()
        client.register_commands(self.app)

    def test_same_account_login_status_and_device_logout(self):
        session_token = "kurt_live_synthetic_test_token"
        password = "synthetic account password"
        tenant = {"id": "synthetic-tenant", "plan": "trial"}
        with patch.object(client, "_request_json", side_effect=[
            {"tenant": tenant, "token": session_token},
            {"tenant": tenant},
            {"status": "logged_out"},
        ]) as request:
            login = self.runner.invoke(self.app, ["cloud", "login", "--url", "https://kurt.example/",
                                                   "--email", "fixture@example.com"], input=password + "\n")
            self.assertEqual(login.exit_code, 0, login.output)
            self.assertNotIn(session_token, login.output)
            self.assertNotIn(password, login.output)
            saved = json.loads(self.path.read_text())
            self.assertEqual(saved, {"url": "https://kurt.example", "token": session_token})
            if os.name != "nt":
                self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.runner.invoke(self.app, ["cloud", "status"]).exit_code, 0)
            self.assertEqual(self.runner.invoke(self.app, ["cloud", "logout"]).exit_code, 0)
            self.assertFalse(self.path.exists())
        self.assertEqual(request.call_args_list[0].args, (
            "https://kurt.example", "/v1/login",
            {"email": "fixture@example.com", "password": password, "client": "bearer"},
        ))
        self.assertEqual(request.call_args_list[-1].args,
                         ("https://kurt.example", "/v1/logout", {}, session_token))

    def test_changed_origin_cannot_receive_the_saved_token(self):
        client.CloudClient("https://kurt.example", "kurt_live_saved").save()
        with patch.dict(os.environ, {"KURT_CLOUD_URL": "https://other.example"}):
            with self.assertRaises(ValueError):
                client.from_env()
            with patch.dict(os.environ, {"KURT_CLOUD_TOKEN": "kurt_live_explicit"}):
                self.assertEqual(client.from_env().url, "https://other.example")

    def test_failed_logout_preserves_local_session_for_retry(self):
        client.CloudClient("https://kurt.example", "kurt_live_saved").save()
        with patch.object(client, "_request_json", side_effect=client.CloudRequestError(503)):
            result = self.runner.invoke(self.app, ["cloud", "logout"])
        self.assertEqual(result.exit_code, 1)
        self.assertTrue(self.path.exists())


if __name__ == "__main__":
    unittest.main()
