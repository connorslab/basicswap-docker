# BasicSwap for Docker

Run the native BasicSwap browser UI on an amd64 Linux container host. Compose publishes port 12701 on IPv4 loopback. BTC and XBT use public Electrum servers by default. The runtime verifies a restricted, synchronized mainnet Monero RPC endpoint, connects to Nostr relays, and keeps its internal Particl wallet offline.

## Start and sign in

Create a directory for this installation and download its [release Compose file](https://github.com/connorslab/basicswap-docker/releases/download/v0.19.5-paperclip.1/compose.yaml). Use Docker with Compose v2.

```sh
mkdir paperclip-basicswap && cd paperclip-basicswap
curl -fLO https://github.com/connorslab/basicswap-docker/releases/download/v0.19.5-paperclip.1/compose.yaml
docker compose pull basicswap
docker compose up -d --no-build
docker compose ps
docker compose exec basicswap bsx-health
```

On first start, leave the volume attached while BasicSwap verifies the Monero endpoint and prepares the wallets. Wait for the locked-wallet health message. Run the following command in a private terminal and enter its output on the login screen at [http://127.0.0.1:12701](http://127.0.0.1:12701).

```sh
docker compose exec basicswap bsx-admin web-password
```

When the UI asks to unlock the wallets, use the separately generated wallet password.

```sh
docker compose exec basicswap bsx-admin wallet-password
```

`bsx-health` also checks the offline Particl wallet and native UI. After unlock, it checks the orderbook relay and wallet synchronization. A newly unlocked wallet can take time to sync.

## Configuration

| Setting | Default | Purpose |
| --- | --- | --- |
| `BSX_PORT` | `12701` | Host loopback port and browser origin port |
| `BSX_XMR_URL` | `https://xmr.triplebit.org:443` on a fresh volume | HTTPS Monero daemon origin, without credentials or a path |

Set these in a local `.env` file and run `docker compose up -d` to apply changes. The Monero endpoint must pass the runtime’s mainnet, genesis, restriction and synchronization checks. An existing verified endpoint can be retained during an outage.

Open the UI using `127.0.0.1` or `localhost` at the configured port. The gateway verifies the request Host and browser origin and requires the native session for live updates at `/ws`. For a remote Docker host, forward the same loopback port over SSH and open the local address in your browser.

```sh
ssh -N -L 127.0.0.1:12701:127.0.0.1:12701 user@docker-host
```

## Wallet data and recovery

Compose stores the complete installation in its project-scoped `wallets` volume mounted at `/data/orderbook`. Reuse the same project name or directory for restarts and updates. The service runs as UID and GID 1000. It generates private wallet and web credentials, writes its initialization plan before creating wallets, and retains the original wallet stage across restarts. If startup reports incomplete records, stop and restore a complete backup. Removing the volume, including with `docker compose down -v`, deletes this installation’s wallets.

In **Wallets → Back up wallets**, download the encrypted recovery file and save the wallet password separately. You can also display the recovery phrase in a private interactive terminal with `docker compose exec basicswap bsx-admin recovery-phrase`. Keep a full stopped-volume backup for the Nostr identity, database, active swaps and signed refunds.

To back up on a POSIX host, run the commands below in a private directory. The tar archive contains credentials and recovery material. Move it to encrypted storage and record its location. The command preserves the relative `data` symlink and its target.

```sh
umask 077
archive=$(mktemp ./basicswap-wallets.XXXXXXXX.tar)
docker compose stop basicswap &&
  docker compose run --rm --no-deps -T --entrypoint tar basicswap -C /data/orderbook -cf - . > "$archive" &&
  tar -tf "$archive" > /dev/null &&
  docker compose start basicswap
```

To restore, stop the original installation first. Use a new Compose project name. The following command checks that the destination volume is empty before extracting. Keep using the restore project name for this installation.

```sh
docker compose -p basicswap-restored run --rm --no-deps -T --entrypoint sh basicswap \
  -ec 'cd /data/orderbook && test -z "$(ls -A)" && tar -xf -' < "$archive" &&
  docker compose -p basicswap-restored up -d --no-build
docker compose -p basicswap-restored exec basicswap bsx-health
```

## Install from the signed release archive

The [release](https://github.com/connorslab/basicswap-docker/releases/tag/v0.19.5-paperclip.1) includes the tested Docker image as a compressed archive. Download the release assets into a dedicated directory to verify them with GnuPG and GNU coreutils. The Paperclip release key has primary fingerprint `AC12 1D21 CE3B B408 763D D608 1651 28AF 9E2F 3216`.

```sh
gpg --show-keys --fingerprint paperclip-release-signing-key.asc
gpg --import paperclip-release-signing-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS && sha256sum --check SHA256SUMS
```

After verification, load the image and start it alongside the downloaded Compose file. First-time wallet setup still needs outbound network access.

```sh
docker load --input basicswap-docker-0.19.5-paperclip.1-linux-amd64.docker.tar.gz
docker compose up -d --no-build --pull never
```

## Build locally

From this checkout, build the final Dockerfile with the repository root as the build context. It uses the pinned common runtime and installs the adapter from `standalone/`. Choose the local image when starting Compose.

```sh
docker compose build basicswap
docker compose up -d --no-build --pull never
```

For packaging details, see [PACKAGING.md](PACKAGING.md).

## Packaged smoke test

On a Linux test host, provide Docker or Podman, Bash, Python 3, curl, Node.js, the Node `playwright` package and its Chromium browser. Use an already loaded image. The test creates random volumes, binds a temporary loopback port and removes its fixture on exit. Fresh wallet setup requires the normal outbound network connections.

```sh
bash qa/smoke.sh ghcr.io/connorslab/basicswap-docker:0.19.5-paperclip.1
```

Set `CONTAINER_ENGINE=podman` for Podman, `CHROME_BIN` for an existing Chromium executable, or `BSX_QA_SCREENSHOTS` to a private directory to retain rendered views. The suite checks access policy, generated file modes, login, unlock, websocket upgrade, sorting, filtering, clearing, encrypted recovery download, container recreation and stopped-volume restoration. Its UI actions use an unfunded fixture.
