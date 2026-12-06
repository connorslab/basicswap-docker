"""Print a single comparable fingerprint for a disposable initialized volume."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3

root = Path("/data/orderbook")
assert os.getuid() == root.stat().st_uid == 1000
assert root.stat().st_mode & 0o077 == 0
assert (root / "initialized").is_file()
data = root / "data"
config = json.loads((data / "basicswap.json").read_text())
assert config["htmlhost"] == config["wshost"] == "127.0.0.1"
assert config["client_auth_hash"] and config["secure_cookies"] is False
assert config["allowed_hosts"] == (root / "allowed-origins").read_text().splitlines()
for name in ("bitcoin", "bitcoinblake2b"):
    wallet = config["chainclients"][name]
    assert wallet["connection_type"] == "electrum" and not wallet["manage_daemon"]
for name in ("basicswap.json", "db.sqlite", "particl/bsx_wallet/wallet.dat", "monero/wallets/swap_wallet.keys"):
    info = (data / name).stat()
    assert info.st_size and info.st_uid == 1000 and info.st_mode & 0o077 == 0, name
with sqlite3.connect((data / "db.sqlite").resolve().as_uri() + "?mode=ro", uri=True) as db:
    assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
fingerprint = hashlib.sha256()
for name in ("web-password", "wallet-password", "recovery-phrase", "xmr-restore-height"):
    record = root / name
    assert record.stat().st_uid == 1000 and record.stat().st_mode & 0o077 == 0
    fingerprint.update(record.read_bytes())
nostr, = config["networks"]
assert nostr["type"] == "nostr" and nostr["private_key"]
fingerprint.update(nostr["private_key"].encode())
fingerprint.update(os.readlink(data).encode())
print(fingerprint.hexdigest())
