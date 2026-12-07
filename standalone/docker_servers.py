"""Standalone wallet server selection. A Compose mount takes precedence over UI settings."""
import asyncio
import json
from pathlib import Path

from aiohttp import web
from jinja2 import Environment, FileSystemLoader, select_autoescape

from basicswap.ui.docker_login import owner_password
from backup_web import same_origin
from electrum_settings import check_selection, selection
from setup_wallets import atomic_file

MOUNT = Path("/data/electrum.json")
SAVED = Path("/data/orderbook/wallet-servers.json")
LOCK = web.AppKey("wallet_server_lock", asyncio.Lock)
TEMPLATE = Environment(loader=FileSystemLoader(Path(__file__).parent),
                       autoescape=select_autoescape()).get_template("servers.html")
CHOICES = {"public": "Public or custom Electrum servers", "fulcrum": "Local Fulcrum",
           "fulcrum-pruned": "Local Fulcrum (pruned)", "electrs": "Local Electrs",
           "electrs-pruned": "Local Electrs (pruned)", "rpc": "Local node (RPC)"}


async def settings(request, client, upstream):
    if request.method not in ("GET", "POST"):
        raise web.HTTPMethodNotAllowed(request.method, ["GET", "POST"])
    if request.query_string or not request.cookies.get("basicswap_session_id"):
        raise web.HTTPUnauthorized(text="Sign in to BasicSwap.")
    headers = {"Origin": upstream, "Cookie": request.headers["Cookie"]}
    async with client.post(upstream + "/json/heartbeat", headers=headers, allow_redirects=False) as auth:
        if auth.status != 200 or (await auth.json()).get("success") is not True:
            raise web.HTTPUnauthorized(text="Sign in to BasicSwap.")
    message, status = "", 200
    if request.method == "POST":
        if not same_origin(request):
            raise web.HTTPForbidden(text="Open wallet connections in BasicSwap.")
        if MOUNT.exists():
            raise web.HTTPConflict(text="Wallet connections are managed by the mounted /data/electrum.json file.")
        if request.content_type != "application/x-www-form-urlencoded":
            raise web.HTTPUnsupportedMediaType()
        form = await request.post()
        if not owner_password(form.get("password", "")):
            raise web.HTTPForbidden(text="Enter the Docker service password.")
        selected = {coin: form.get(coin, "") for coin in ("btc", "xbt")}
        async with request.app[LOCK]:
            try:
                await asyncio.to_thread(check_selection, selected)
            except Exception:
                message, status = ("Check the server address, chain, and sync status. Each local index must serve its wallet’s chain. "
                                   "For RPC, first save the node login. Before leaving RPC, switch to Light Wallet in BasicSwap."), 400
            else:
                atomic_file(SAVED, json.dumps(selected))
                message = "Connections saved. Finish active swaps before restarting BasicSwap."
    return web.Response(content_type="text/html", status=status,
                        text=TEMPLATE.render(selected=selection(), choices=CHOICES,
                                             mounted=MOUNT.exists(), message=message),
                        headers={"Cache-Control": "private, no-store",
                                 "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'self'"})
