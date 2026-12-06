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
        "The standalone package uses light wallets for BTC and XBT.")
