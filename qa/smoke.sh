#!/usr/bin/env bash
# All containers and volumes belong to this run. Run on a Linux container host.
set -euo pipefail
engine=${CONTAINER_ENGINE:-docker}
image=${1:?Usage: bash qa/smoke.sh IMAGE}
qa=$(cd "$(dirname "$0")" && pwd)
suffix=$(python3 -c 'import secrets; print(secrets.token_hex(8))')
name=bsx-standalone-qa-$suffix
original=$name-wallets
restored=$name-restored
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
cleanup() {
    "$engine" rm -f "$name" >/dev/null 2>&1 || true
    "$engine" volume rm "$original" "$restored" >/dev/null 2>&1 || true
}
trap cleanup EXIT
"$engine" image inspect "$image" >/dev/null
"$engine" run --rm -i --pull=never --network none --entrypoint python \
    -e PYTHONPATH=/opt/runtime:/opt/basicswap "$image" - < "$qa/test_policy.py"
"$engine" volume create "$original" >/dev/null
"$engine" volume create "$restored" >/dev/null
start() {
    "$engine" run -d --pull=never --name "$name" --user 1000:1000 \
        --cap-drop=ALL --security-opt=no-new-privileges --stop-timeout=180 \
        -e "BSX_PORT=$port" -e "BSX_XMR_URL=${BSX_XMR_URL:-}" \
        -p "127.0.0.1:$port:12701" -v "$1:/data/orderbook" "${2:-$image}" >/dev/null
    for ((attempt=0; attempt<180; attempt++)); do
        if "$engine" exec "$name" bsx-health >/dev/null 2>&1 &&
            curl -fsS --max-time 5 -o /dev/null "http://127.0.0.1:$port/login"; then
            "$engine" exec "$name" bsx-health
            return
        fi
        if [[ $("$engine" inspect --format '{{.State.Running}}' "$name") != true ]]; then
            echo "Fixture exited during initialization or restart." >&2
            return 1
        fi
        sleep 2
    done
    echo "Fixture did not reach application readiness." >&2
    return 1
}
stop() {
    "$engine" stop -t 180 "$name" >/dev/null
    "$engine" rm "$name" >/dev/null
}
state() {
    "$engine" exec -i "$name" python - < "$qa/state.py"
}
start "$original" "${BSX_UPGRADE_FROM:-$image}"
expected=$(state)
if [[ -n ${BSX_UPGRADE_FROM:-} ]]; then
    stop
    start "$original"
    [[ $(state) == "$expected" ]]
fi
[[ $(curl -s -o /dev/null -w '%{http_code}' -X POST -H "Origin: http://127.0.0.1:$port" \
    "http://127.0.0.1:$port/json/heartbeat") == 401 ]]
if [[ -n ${BSX_QA_SCREENSHOTS:-} ]]; then mkdir -p "$BSX_QA_SCREENSHOTS"; fi
node "$qa/browser.cjs" "$engine" "$name" "$port" "${BSX_QA_SCREENSHOTS:-}"
stop
start "$original"
[[ $(state) == "$expected" ]]
stop
# Copy the complete stopped volume, preserving the stage symlink and private modes.
"$engine" run --rm --pull=never --network none --entrypoint bash \
    -v "$original:/source:ro" -v "$restored:/data/orderbook" "$image" \
    -o pipefail -c 'tar -C /source -cf - . | tar -C /data/orderbook -xf -'
start "$restored"
[[ $(state) == "$expected" ]]
stop
echo "PASS same-volume recreation and full stopped-volume restore retained wallet and recovery identity"
