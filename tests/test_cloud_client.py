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


class DevicePairingCliTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.session_path = Path(temp) / "device-session.kurt-token"
        from kurt.saas import device_agent
        self.device_agent = device_agent
        self.enterContext(patch.object(device_agent, "DEVICE_SESSION_PATH", self.session_path))
        self.enterContext(patch.dict(os.environ, {"KURT_CLOUD_URL": ""}))
        self.runner = CliRunner()
        self.app = typer.Typer()
        client.register_commands(self.app)

    def test_pair_saves_device_session_without_printing_the_token(self):
        device_token = "kurt_live_synthetic_device_token"
        with patch.object(client, "_request_json", return_value={"device_id": "dev-1", "token": device_token}) as request:
            result = self.runner.invoke(self.app, [
                "cloud", "pair", "123456", "--url", "https://kurt.example/", "--label", "my-mac",
            ])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertNotIn(device_token, result.output)
        request.assert_called_once_with("https://kurt.example", "/v1/devices/pair", {"code": "123456", "label": "my-mac"})
        saved = json.loads(self.session_path.read_text())
        self.assertEqual(saved, {"url": "https://kurt.example", "device_id": "dev-1", "token": device_token})
        if os.name != "nt":
            self.assertEqual(self.session_path.stat().st_mode & 0o777, 0o600)

    def test_listen_without_pairing_exits_cleanly(self):
        result = self.runner.invoke(self.app, ["cloud", "listen"])
        self.assertEqual(result.exit_code, 1)
        self.assertIn("kurt cloud pair", result.output)

    def test_listen_executes_one_restricted_action_then_reports_and_stops(self):
        self.device_agent.save_device_session("https://kurt.example", "dev-1", "kurt_live_synthetic_device_token")
        responses = iter([
            {"action": {"id": "act-1", "task": "open Notes"}},
            {"status": "recorded"},
            KeyboardInterrupt(),
        ])

        def fake_request(origin, route, payload=None, token=None):
            value = next(responses)
            if isinstance(value, BaseException):
                raise value
            return value

        async def fake_run_remote_action(task):
            return {"content": f"ran: {task}"}

        with patch.object(self.device_agent, "_request_json", side_effect=fake_request) as request, \
             patch.object(self.device_agent, "run_remote_action", side_effect=fake_run_remote_action):
            result = self.runner.invoke(self.app, ["cloud", "listen"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("open Notes", result.output)
        self.assertIn("done", result.output)
        self.assertEqual(request.call_args_list[1].args[:2],
                         ("https://kurt.example", "/v1/devices/actions/act-1/result"))
        self.assertEqual(request.call_args_list[1].args[2],
                         {"status": "done", "result": {"content": "ran: open Notes"}})


if __name__ == "__main__":
    unittest.main()
