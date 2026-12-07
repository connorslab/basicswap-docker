"""Integrate the standalone policy at the r17 service and gateway entry points.

Run once as root in the final image. Fail the build on an incompatible base.
"""
from pathlib import Path
from shutil import copyfile

runtime = Path("/opt/runtime")
engine = Path("/opt/basicswap/basicswap")
modules = engine / "static/js/modules"


def replace(path, before, after):
    source = path.read_text()
    if source.count(before) != 1:
        raise RuntimeError(f"Unexpected r17 integration point in {path}: {before!r}")
    path.write_text(source.replace(before, after))


copyfile(Path(__file__).with_name("policy.py"), runtime / "standalone_policy.py")
replace(runtime / "service.py", "        run_args = native_start_args(start_relay)",
        "        from standalone_policy import prepare_volume\n"
        "        prepare_volume(ROOT)\n"
        "        run_args = native_start_args(start_relay)")
replace(runtime / "setup_wallets.py", 'config.setdefault("secure_cookies", True)',
        'config["secure_cookies"] = False')
replace(runtime / "setup_wallets.py", 'url = choice.read_text().strip() if choice.exists() else "https://xmr.triplebit.org:443"',
        'url = os.environ.get("BSX_XMR_URL") or (choice.read_text().strip() if choice.exists() else "https://xmr.triplebit.org:443")')
replace(runtime / "electrum_settings.py", 'DEFAULTS = {"btc": "fulcrum", "xbt": "electrs-pruned"}',
        'DEFAULTS = {"btc": "public", "xbt": "public"}')
replace(runtime / "gateway.py", "    require_browser_origin(request)",
        "    from standalone_policy import require_origin\n    require_origin(request, STATE)")
replace(runtime / "gateway.py", 'headers["X-Forwarded-Proto"] = "https"', 'headers["X-Forwarded-Proto"] = "http"')
replace(runtime / "gateway.py", '"X-Forwarded-Proto": "https"', '"X-Forwarded-Proto": "http"')

for name in ("websocket-manager.js", "summary-manager.js"):
    replace(modules / name, "wss://${window.location.host}/ws", "ws://${window.location.host}/ws")

templates = engine / "templates"
replace(templates / "wallets.html",
        "You can find it in the StartOS “Show wallet password” action or by running <code>bsx-admin wallet-password</code> in the Umbrel app terminal.",
        "In a private terminal, run <code>docker compose exec basicswap bsx-admin wallet-password</code>.")
replace(engine / "basicswap.py",
        "Select Local node (RPC) in StartOS and restart BasicSwap first.",
        "Set Local node (RPC) in Wallet connections and restart BasicSwap first.")


adapter = Path(__file__).parent
copyfile(adapter / "docker_login.py", engine / "ui/docker_login.py")
copyfile(adapter / "docker_servers.py", runtime / "docker_servers.py")
copyfile(adapter / "servers.html", runtime / "servers.html")
replace(engine / "http_server.py", "                session_id, cookie_header = self._create_session()\n\n                if is_json_request:",
        """                session_id, cookie_header = self._create_session()
                if not is_json_request and form_data.get("unlock_wallets") == ["1"]:
                    from .ui.docker_login import unlock_after_login
                    try:
                        unlock_after_login(swap_client, password)
                    except Exception:
                        swap_client.log.warning("Docker wallet unlock requires manual attention.")
                        self.send_response(302)
                        self.send_header("Location", "/unlock")
                        self.send_header(cookie_header[0], cookie_header[1])
                        self.end_headers()
                        return b""

                if is_json_request:""")
replace(templates / "login.html", "Please enter the password to access BasicSwap.",
        "Sign in with the Docker service password to unlock the trading wallets for all users.")
replace(templates / "login.html", "{% block submit_button %}",
        '{% block form_hidden_fields %}<input type="hidden" name="unlock_wallets" value="1">{% endblock %}\n\n{% block submit_button %}')
replace(engine / "ui/page_encryption.py", "            swap_client.unlockWallets(password)",
        "            from .docker_login import owner_password, wallet_password\n"
        "            swap_client.unlockWallets(wallet_password() if owner_password(password) else password)")
replace(templates / "unlock.html", "Enter your password to access your wallets",
        "Enter the Docker service password or the wallet encryption password.")
replace(templates / "settings.html", "Manage your BasicSwap client and coins settings.</p>",
        'Manage your BasicSwap client and coins settings.</p>\n'
        '      <a class="text-blue-600 dark:text-blue-400 underline" href="/docker/wallets">Wallet connections</a>')
replace(runtime / "gateway.py", "import asyncio", "import asyncio\nimport docker_servers")
replace(runtime / "gateway.py", '        if request.path == "/wallets/recovery-backup":',
        '        if request.path == "/docker/wallets":\n            return await docker_servers.settings(request, client, HTTP)\n'
        '        if request.path == "/wallets/recovery-backup":')
replace(runtime / "gateway.py", "    app[backup_web.EXPORT_LOCK] = asyncio.Lock()",
        "    app[docker_servers.LOCK] = asyncio.Lock()\n    app[backup_web.EXPORT_LOCK] = asyncio.Lock()")
replace(runtime / "electrum_settings.py", 'def selection(path=Path("/data/electrum.json")):',
        'def selection(path=None):\n    if path is None:\n'
        '        path = Path("/data/electrum.json")\n        if not path.exists():\n'
        '            path = Path("/data/orderbook/wallet-servers.json")')
replace(runtime / "electrum_settings.py", '    return f"{package}.startos:50001:t"',
        '    from standalone_policy import index_endpoint\n    host, port = index_endpoint(package)\n'
        '    return f"{host}:{port}:t"')
replace(runtime / "electrum_settings.py", '    with socket.create_connection((package + ".startos", 50001), timeout=5) as conn:',
        '    from standalone_policy import index_endpoint\n    with socket.create_connection(index_endpoint(package), timeout=5) as conn:')
