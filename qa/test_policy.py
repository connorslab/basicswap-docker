"""Run in the installed image, offline, with no wallet volume attached."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import make_mocked_request
from standalone_policy import prepare_volume, require_origin


class PolicyTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        env = patch.dict(os.environ, BSX_PORT="28731")
        env.start()
        self.addCleanup(env.stop)
        self.host = "127.0.0.1:28731"

    def request(self, **headers):
        values = {"Host": self.host, "Origin": "http://" + self.host, **headers}
        return require_origin(make_mocked_request("POST", "/login", headers=values), self.root)

    def test_origin_requires_native_auth(self):
        with self.assertRaises(web.HTTPServiceUnavailable):
            self.request()
        data = self.root / "data"
        data.mkdir()
        (data / "basicswap.json").write_text(json.dumps({"client_auth_hash": "configured"}))
        self.request(**{"X-Forwarded-Proto": "https"})
        for headers in ({"Host": "wrong.test", "X-Forwarded-Host": self.host},
                        {"Origin": "https://" + self.host}, {"Origin": "http://localhost:28731"},
                        {"Referer": "http://localhost:28731/settings"}, {"Sec-Fetch-Site": "cross-site"}):
            with self.subTest(headers=headers), self.assertRaises(web.HTTPForbidden):
                self.request(**headers)

    def test_initial_state_and_unrecognized_stage(self):
        prepare_volume(self.root)
        self.assertEqual((self.root / "allowed-origins").read_text().splitlines(),
                         ["http://" + self.host, "http://localhost:28731"])
        old = self.root / "wallets-previous"
        old.mkdir()
        with self.assertRaises(RuntimeError):
            prepare_volume(self.root)
        self.assertTrue(old.is_dir())

    def test_interrupted_activation_requires_recovery_records(self):
        stage = self.root / "wallets-1234567890abcdef"
        stage.mkdir()
        (stage / ".wallets-prepared").touch()
        (self.root / "data").symlink_to(stage.name)
        (self.root / "initializing").write_text(json.dumps({"seed": "fixture", "web": "w", "wallet": "p"}))
        with self.assertRaises(RuntimeError):
            prepare_volume(self.root)
        self.assertFalse((self.root / "initialized").exists())
        for name in ("recovery-phrase", "web-password", "wallet-password", "xmr-restore-height"):
            (self.root / name).write_text("conflicting fixture")
        with self.assertRaises(RuntimeError):
            prepare_volume(self.root)
        self.assertEqual((self.root / "recovery-phrase").read_text(), "conflicting fixture")

    def test_missing_recovery_and_conflicting_intent_stop_startup(self):
        (self.root / "initializing").write_text(json.dumps({"seed": "fixture"}))
        saved = self.root / "recovery-phrase"
        saved.write_text("earlier fixture")
        with self.assertRaises(RuntimeError):
            prepare_volume(self.root)
        (self.root / "initialized").touch()
        with self.assertRaises(RuntimeError):
            prepare_volume(self.root)
        self.assertEqual(saved.read_text(), "earlier fixture")


if __name__ == "__main__":
    unittest.main()
