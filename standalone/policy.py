"""Loopback browser and persistent-volume policy for standalone BasicSwap."""
import json
import os
import re
from urllib.parse import urlsplit

from aiohttp import web


def authorities():
    port = os.environ.get("BSX_PORT", "12701")
    if not re.fullmatch(r"[1-9][0-9]{0,4}", port) or int(port) > 65535:
        raise ValueError("BSX_PORT must be a TCP port between 1 and 65535")
    suffix = "" if port == "80" else ":" + port
    return ("127.0.0.1" + suffix, "localhost" + suffix)


def require_origin(request, root):
    # Use the actual Host even if a client supplies forwarding headers.
    hosts = request.headers.getall("Host", [])
    if len(hosts) != 1 or hosts[0].lower() not in authorities():
        raise web.HTTPForbidden(text="Unknown service address.")
    origin = "http://" + hosts[0].lower()
    for name in ("Origin", "Referer"):
        values = request.headers.getall(name, [])
        if not values:
            continue
        if len(values) != 1:
            raise web.HTTPForbidden(text="Ambiguous browser origin.")
        try:
            parsed = urlsplit(values[0])
            valid = (parsed.scheme + "://" + parsed.netloc.lower() == origin
                     and (name == "Referer" or values[0].lower() == origin)
                     and "\\" not in values[0])
        except ValueError:
            valid = False
        if not valid:
            raise web.HTTPForbidden(text="Cross-origin request blocked.")
    if (request.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
            or (request.method not in ("GET", "HEAD", "OPTIONS")
                and not ("Origin" in request.headers or "Referer" in request.headers))):
        raise web.HTTPForbidden(text="A same-origin request is required.")
    try:
        ready = json.loads((root / "data/basicswap.json").read_text()).get("client_auth_hash")
    except (OSError, ValueError, AttributeError):
        ready = False
    if not ready:
        raise web.HTTPServiceUnavailable(text="Waiting for BasicSwap sign-in.")


def prepare_volume(root):
    """Called under the runtime's exclusive service lock, before wallet setup."""
    from setup_wallets import atomic_file

    data = root / "data"
    intent = root / "initializing"
    ready = root / "initialized"
    if data.is_symlink() and not re.fullmatch(r"wallets-[0-9a-f]{16}", os.readlink(data)):
        raise RuntimeError("Invalid wallet data link. Restore the complete volume.")
    if data.is_symlink() and data.resolve().parent != root:
        raise RuntimeError("Wallet stage is outside the volume.")
    activated = ready.is_file()
    resuming = not activated and intent.is_file()
    records = {"recovery-phrase": "seed", "web-password": "web", "wallet-password": "wallet",
               "xmr-restore-height": "height"}
    if activated or (resuming and data.exists()):
        for name in records:
            path = root / name
            if path.is_symlink() or not path.is_file() or not path.stat().st_size:
                raise RuntimeError("Incomplete recovery records. Restore the complete volume.")
    if resuming:
        plan = json.loads(intent.read_text())
        if any((root / name).exists() and (root / name).read_text().strip() != str(plan[field])
               for name, field in records.items()):
            raise RuntimeError("Conflicting initialization records. Restore the complete volume.")
    elif not activated:
        allowed = {".service.lock", "allowed-origins", "xmr-endpoint"}
        if any(p.name not in allowed for p in root.iterdir()):
            raise RuntimeError("Unrecognized volume contents. Existing wallet files preserved.")
    atomic_file(root / "allowed-origins", "".join(f"http://{host}\n" for host in authorities()))


def index_endpoint(package):
    prefix = "BSX_" + package.upper().replace("-", "_")
    host = os.environ.get(prefix + "_HOST") or package + ".startos"
    port = int(os.environ.get(prefix + "_PORT") or "50001")
    if not host or not 1 <= port <= 65535:
        raise ValueError("Invalid indexer endpoint")
    return host, port
