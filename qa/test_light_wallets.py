from copy import deepcopy
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from light_wallets import PUBLIC_WALLETS, configure_public_wallets


class PublicWalletSettings(unittest.TestCase):
    def test_upgrade_and_repeat(self):
        coins = {
            "particl": {"bindir": "/opt/coins/particl"},
            "bitcoinblake2b": {"connection_type": "electrum"},
        }
        initial = deepcopy(coins)
        configure_public_wallets(coins)
        self.assertEqual(len(coins), len(initial) + 5)
        self.assertEqual({k: coins[k] for k in initial}, initial)
        self.assertNotIn("stable", coins)
        for name in PUBLIC_WALLETS:
            self.assertEqual(coins[name]["connection_type"], "light")
            self.assertFalse(coins[name]["manage_daemon"])
            self.assertFalse(coins[name]["manage_wallet_daemon"])
        coins["dash"]["blocks_confirmed"] = 12
        saved = deepcopy(coins)
        configure_public_wallets(coins)
        self.assertEqual(coins, saved)

    def test_conflict_does_not_partially_migrate(self):
        coins = {"pivx": {"connection_type": "rpc"}}
        before = deepcopy(coins)
        with self.assertRaises(ValueError):
            configure_public_wallets(coins)
        self.assertEqual(coins, before)

    def test_runtime_configuration(self):
        import setup_wallets

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "basicswap.json"
            (root / "monero").mkdir()
            (root / "monero/monero_wallet.conf").write_text("")
            config = {
                "networks": [{"type": "nostr", "private_key": "fixture"}],
                "client_auth_hash": "fixture",
                "chainclients": {
                    "particl": {"bindir": "/opt/coins/particl", "manage_daemon": True},
                    "bitcoin": {"connection_type": "electrum", "manage_daemon": False},
                    "bitcoinblake2b": {
                        "connection_type": "electrum",
                        "manage_daemon": False,
                    },
                    "monero": {},
                },
            }
            path.write_text(json.dumps(config))
            with patch.object(setup_wallets, "ROOT", root), patch.object(
                setup_wallets,
                "selection",
                return_value={"btc": "public", "xbt": "public"},
            ):
                setup_wallets.configure("example.invalid", 18081, path, fresh=True)
                fresh = json.loads(path.read_text())
                old = {k: fresh["chainclients"][k] for k in config["chainclients"]}
                self.assertEqual(
                    set(fresh["chainclients"]), set(old) | set(PUBLIC_WALLETS)
                )
                self.assertFalse(
                    {"decred", "namecoin", "stable"} & set(fresh["chainclients"])
                )
                path.write_text(json.dumps(config))
                setup_wallets.configure("example.invalid", 18081, path)
                after = json.loads(path.read_text())
                self.assertEqual(
                    set(after["chainclients"]), set(old) | set(PUBLIC_WALLETS)
                )
                for name in old:
                    self.assertEqual(after["chainclients"][name], old[name])
                setup_wallets.configure("example.invalid", 18081, path)
                self.assertEqual(json.loads(path.read_text()), after)
