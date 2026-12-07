"""Interactive unlock with the Docker installation's operator credential."""
import hmac
from pathlib import Path
from threading import Lock

ROOT = Path("/data/orderbook")
_login_lock = Lock()


def owner_password(entered):
    expected = (ROOT / "web-password").read_text(encoding="utf-8").rstrip("\r\n")
    return bool(expected) and hmac.compare_digest(entered.encode(), expected.encode())


def wallet_password():
    value = (ROOT / "wallet-password").read_text(encoding="utf-8").rstrip("\r\n")
    if not value:
        raise ValueError("Wallet password unavailable")
    return value


def unlock_after_login(client, entered):
    if owner_password(entered):
        with _login_lock:
            if not client.isSystemUnlocked():
                client.unlockWallets(wallet_password())
