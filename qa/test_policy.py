"""Run in the installed image, offline, with no wallet volume attached."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import threading
from socketserver import StreamRequestHandler, TCPServer
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import make_mocked_request
from standalone_policy import prepare_volume, require_origin


# Mainnet headers at the first height where the two networks differ.
HEADERS = {
    "btc": "00c0cd2f5020e5d6a59cf5acc8ab25e86ded4c3528c5216205ca01000000000000000000317c696ea6df187e55b05be2146a5afffa3d3f7d9c23c8cec147d52d9f8b3e0ea6a6776a3d35021742202ecb",
    "xbt": "000000a0657e02138733654183a2c7320d85ca9d743fe139c4bb010000000000"
           "00000000c137a8515a0f6b3aaf6049cc7611787c022ad523d51094be0a0363d0"
           "dc0bc7684dca936a4f8d001a5671798c84daeb494dca936a00000000b1ccf00d"
           "0300000000000000000000001e03000000000000000000000000000000000000"
           "68ac0e0000000000000000000000000000000000000000000000000000000000"
           "00000000",
}


class Electrum(StreamRequestHandler):
    def handle(self):
        for raw in self.rfile:
            cmd = json.loads(raw)
            value = HEADERS[self.server.coin] if cmd["method"] == "blockchain.block.header" else ["Fulcrum", "1.4"]
            self.wfile.write(json.dumps({"id": cmd["id"], "result": value}).encode() + b"\n")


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

    def test_each_local_indexer_checks_the_assigned_chain(self):
        from electrum_settings import configure_servers, verify_index
        from basicswap.interface.electrum_blockchain import InvalidHeader

        with TCPServer(("127.0.0.1", 0), Electrum) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for index in ("fulcrum", "fulcrum-pruned", "electrs", "electrs-pruned"):
                    prefix = "BSX_" + index.upper().replace("-", "_")
                    port = server.server_address[1]
                    with patch.dict(os.environ, {prefix + "_HOST": "127.0.0.1", prefix + "_PORT": str(port)}):
                        for ticker, other, name in (("btc", "xbt", "bitcoin"), ("xbt", "btc", "bitcoinblake2b")):
                            with self.subTest(index=index, ticker=ticker):
                                server.coin = ticker
                                verify_index(ticker, index)
                                with self.assertRaises((InvalidHeader, ValueError)):
                                    verify_index(other, index)
                                wallet = {"electrum_clearnet_servers": ["original:50002:s"]}
                                config = {"chainclients": {name: wallet}}
                                configure_servers(config, {ticker: index})
                                self.assertEqual(wallet["electrum_clearnet_servers"], [f"127.0.0.1:{port}:t"])
                                configure_servers(config, {ticker: "public"})
                                self.assertEqual(wallet, {"electrum_clearnet_servers": ["original:50002:s"]})
            finally:
                server.shutdown()
                thread.join()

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
