# BasicSwap for Docker

Run the native BasicSwap browser UI on an amd64 Linux container host. Compose publishes port 12701 on IPv4 loopback. BTC and XBT use public Electrum servers by default. The runtime verifies a restricted, synchronized mainnet Monero RPC endpoint, connects to Nostr relays, and keeps its internal Particl wallet offline.

Fix missing XBT spend references in completed USDC (Arc) and ETH swaps when transaction reporting is enabled. This applies to new redemptions and keeps your existing privacy settings. Finish active swaps and back up before updating.

## Trading pairs

New mainnet installations report completed swaps across all 14 pairs by default. Maker and taker reports, per-swap reporting keys and XBT transaction references are enabled. Only XBT pairs include transaction references. Public reports reveal amounts and timing, and transaction references can link wallet activity.

**Existing installations must opt in to expanded reporting.** In **Settings > General**, select **Include all trading pairs in future reports** and click **Save reporting preference**. Until then, reporting stays limited to XBT/BTC, XBT/USDC (Arc) and XBT/XMR. Upgrades preserve disabled reporting and your existing preferences.

The `0.19.7-paperclip.40` Docker release supports **19 pairs** on direct connections. Each pair below works in either offer direction. XBT is Bitcoin Blake2b, BTC is Bitcoin on the SHA-256 chain, and USDC (Arc) is native USDC on Arc mainnet (`USDC_ARC` in the API).

| Swap type | Pairs |
| --- | --- |
| Additional XBT swaps (direct connections) | XBT/BCH, XBT/DOGE, XBT/DASH, XBT/FIRO, XBT/PIVX |
| Adaptor-signature swaps | XBT/BTC, XBT/XMR, XBT/LTC, BTC/XMR, BTC/LTC, LTC/XMR |
| Ethereum contract escrow | XBT/ETH, BTC/ETH, LTC/ETH, XMR/ETH |
| Arc contract escrow | XBT/USDC (Arc), BTC/USDC (Arc), LTC/USDC (Arc), XMR/USDC (Arc) |

The escrow protocol requires exactly one contract-chain asset per swap, which rules out a direct ETH/USDC (Arc) pair. Available liquidity depends on the offers currently on the order book.

XBT follows the standard swap rules for configured public wallets. The package does not install additional full nodes such as Bitcoin Cash. The internal Particl wallet stays offline and needs no chain sync.

## Start and sign in

Create a directory for this installation and download its [release Compose file](https://github.com/connorslab/basicswap-docker/releases/download/v0.19.7-paperclip.40/compose.yaml). Use Docker with Compose v2.

```sh
mkdir paperclip-basicswap && cd paperclip-basicswap
curl -fLO https://github.com/connorslab/basicswap-docker/releases/download/v0.19.7-paperclip.40/compose.yaml
docker compose pull basicswap
docker compose up -d --no-build
docker compose ps
docker compose exec basicswap bsx-health
```

On first start, leave the volume attached while BasicSwap verifies the Monero endpoint and prepares the wallets. Wait for the locked-wallet health message. Run the following command in a private terminal and enter its output on the login screen at [http://127.0.0.1:12701](http://127.0.0.1:12701).

```sh
docker compose exec basicswap bsx-admin web-password
```

Signing in with this service password unlocks the trading wallets for all authenticated users. Enabled trading automation can resume. Wallets stay locked after a restart until an operator unlocks them. If you set a separate website password in BasicSwap, sign in with it and use the service or wallet password at the unlock prompt. API login only opens a session.

For encrypted backups or manual unlock, retrieve the existing wallet encryption password in a private terminal.

```sh
docker compose exec basicswap bsx-admin wallet-password
```

`bsx-health` also checks the offline Particl wallet and native UI. After unlock, it checks the orderbook relay and wallet synchronization. A newly unlocked wallet can take time to sync.

## Configuration

| Setting | Default | Purpose |
| --- | --- | --- |
| `BSX_PORT` | `12701` | Host loopback port and browser origin port |
| `BSX_XMR_URL` | Monero One (us.node.monero.one:443), then Seth For Privacy (node.sethforprivacy.com:443) if verification fails on a fresh volume | HTTPS Monero daemon origin, without credentials or a path |

Set these in a local `.env` file and run `docker compose up -d` to apply changes. The Monero endpoint must pass the runtime’s mainnet, genesis, restriction and synchronization checks. An existing verified endpoint can be retained during an outage.

Open the UI using `127.0.0.1` or `localhost` at the configured port. The gateway verifies the request Host and browser origin and requires the native session for live updates at `/ws`. For a remote Docker host, forward the same loopback port over SSH and open the local address in your browser.

```sh
ssh -N -L 127.0.0.1:12701:127.0.0.1:12701 user@docker-host
```

## Use your own wallet server

Choose the connection separately for **Bitcoin (BTC)** and **Bitcoin Blake2b (XBT)**. If you already run Fulcrum or electrs, the simplest option is to point the light wallet at that indexer. BasicSwap keeps the wallet keys in its Docker volume. Direct node RPC uses named wallets on your node and requires the additional setup below. Each server must be synced to the mainnet for the coin you select.

### Select a local indexer

Open **Settings → Wallet connections**. BTC and XBT each default to **Public or custom Electrum servers**, which keeps any list you already saved under **Settings → Coins**. Each wallet also offers local Electrs, Electrs Pruned, Fulcrum, Fulcrum Pruned, and direct node RPC. The local indexer must serve the selected chain. BasicSwap checks its fork checkpoint when saving and again at startup.

For example, if BTC Electrs Pruned and XBT Fulcrum already share a Docker network with BasicSwap, set their addresses in `compose.override.yaml`:

```yaml
services:
  basicswap:
    environment:
      BSX_ELECTRS_PRUNED_HOST: btc-electrs
      BSX_ELECTRS_PRUNED_PORT: "50001"
      BSX_FULCRUM_HOST: xbt-fulcrum
      BSX_FULCRUM_PORT: "50001"
```

Use `BSX_ELECTRS`, `BSX_ELECTRS_PRUNED`, `BSX_FULCRUM`, or `BSX_FULCRUM_PRUNED` with the suffix `_HOST` or `_PORT`. Each defaults to its package hostname (for example, `electrs-pruned.startos`) and plain TCP port 50001. Use these presets on a trusted private network. For a TLS endpoint, use the custom list below. Finish active swaps before recreating the container to load new environment settings. Verify and save the two choices, then restart to apply them. If you already mount `/data/electrum.json`, that file controls the selection and the browser displays it read-only.

### Custom Electrum server lists

1. Open **Settings → Coins**, expand the coin, and leave **Connection Type** set to **Light Wallet (Electrum)**.
2. Under **Electrum Servers → Clearnet**, replace the prefilled list with your endpoint, one per line. Use the Electrum protocol port. The examples below show a BTC indexer on a private Docker network and a separate XBT indexer with TLS. Substitute your own addresses.

   | Wallet | Example entry | Transport |
   | --- | --- | --- |
   | BTC | `btc-fulcrum:50001:t` | Plain TCP on a trusted private network |
   | XBT | `xbt-indexer.example.org:50002:s` | TLS |

3. With Tor off (the default), enter just your endpoint and set **Kept Connected** to `1` to use only that indexer for this wallet. If you use Tor, also review the **TOR (.onion)** list. Select **Apply Changes** for the coin. Once active swaps have finished, run `docker compose restart basicswap`.
4. Unlock the wallets and open **Wallets → Manage Wallet** for that coin. Check that **Server** names your indexer and **Electrum Wallet Synced** shows a height close to your node’s tip. To restore the built-in servers, clear the custom server lists, apply, and restart.

**Which address can the container reach?** For a server elsewhere on your LAN, use its LAN address. For another container, join both services to the same Docker network and use its service name and internal port. For a server on the Docker host, use a LAN address it listens on, or add `extra_hosts: ["host.docker.internal:host-gateway"]` under the `basicswap` service in `compose.override.yaml` and run `docker compose up -d --no-build`. The host service must listen on an address reachable from that network. Inside BasicSwap, `127.0.0.1` means the BasicSwap container itself. [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/)

### Direct Bitcoin Core or Knots RPC

In `0.19.7-paperclip.40`, the packaged RPC client uses two fixed destinations. Map the applicable name to your node and make its RPC listener reachable at the indicated port. BTC and XBT can use different hosts.

| Wallet | Name inside the container | Required RPC port |
| --- | --- | --- |
| BTC | `bitcoind.startos` | `8332` |
| XBT | `knots-blake2b.startos` | `18443` |

**Before switching**, finish active swaps, back up the [wallet volume](#wallet-data-and-recovery), and start from an initialized Docker installation. Use a wallet-enabled node with descriptor support. BasicSwap checks a post-fork block hash and needs permission to list, create, load and use its own spending and watch-only wallets. Node RPC here uses HTTP Basic authentication. Keep it on a private network or encrypted tunnel and restrict access to the BasicSwap host or container network.

**1. Map the node and select the coin.** You can save the RPC login as described in step 2, then select **Local node (RPC)** for that wallet under **Settings → Wallet connections**. To manage the selection through Compose instead, create `wallet-servers.json`. This example prepares BTC for RPC and keeps XBT on its configured Electrum servers. Set either or both values to `"rpc"` as needed.

```json
{"btc":"rpc","xbt":"public"}
```

Add the following to `compose.override.yaml`. Replace the example IPs and omit the host entry for any coin staying on Electrum. Make the JSON file readable by UID 1000. It contains only the two selections.

```yaml
services:
  basicswap:
    extra_hosts:
      - "bitcoind.startos=192.0.2.10"
      - "knots-blake2b.startos=192.0.2.11"
    volumes:
      - ./wallet-servers.json:/data/electrum.json:ro
```

The host entries change only name resolution. If your node listens on a different port, provide a private port mapping at the required port. For nodes on a shared Docker network, you can instead assign the corresponding hostname as a network alias on each node service.

**2. Verify and save the RPC login before recreating the app.** Run this from an interactive terminal. It prompts for a dedicated RPC username and a URL-safe password, checks the chain and wallet RPC, and saves the login in the existing volume. Change the final argument to `xbt` for the XBT node. Repeat for each coin you set to RPC.

```sh
docker compose run --rm --no-deps --entrypoint python basicswap -c '
import getpass, json, subprocess, sys
login = {"coin": sys.argv[1], "user": input("RPC username: "), "password": getpass.getpass("RPC password: ")}
subprocess.run(["bsx-admin", "set-node-login"], input=json.dumps(login), text=True, check=True)
' btc
```

Check the complete selection while the existing app is still running. A successful check exits silently. For a connection refusal, check the node's listener and firewall. A wrong-chain error means the alias reaches the other chain's node.

```sh
docker compose run --rm --no-deps -T --entrypoint bsx-admin basicswap check-servers < wallet-servers.json
```

**3. Activate and verify.** Run `docker compose up -d --no-build --force-recreate basicswap` to load the selection. Unlock BasicSwap, then go to **Settings → Coins → the selected coin → Full Node (RPC) → Apply Changes**. Review the mode-switch dialog, including any option to transfer funds, before confirming. Run `docker compose restart basicswap`, unlock again, and check **Wallets** for the **Full Node** badge, the expected wallet seed, and a synced height. The remote node now holds a wallet with spending keys. Include its wallets in your backups.

**To return to Electrum**, keep the RPC node reachable. First switch the coin to **Light Wallet (Electrum)** in BasicSwap, apply, confirm, and restart. Then change its entry in `wallet-servers.json` to `"public"` and run `docker compose up -d --no-build --force-recreate basicswap`. You can now select your indexer as described above.

## Wallet data and recovery

Compose stores the complete installation in its project-scoped `wallets` volume mounted at `/data/orderbook`. Reuse the same project name or directory for restarts and updates. The service runs as UID and GID 1000. It generates private wallet and web credentials, writes its initialization plan before creating wallets, and retains the original wallet stage across restarts. If startup reports incomplete records, stop and restore a complete backup. Removing the volume, including with `docker compose down -v`, deletes this installation’s wallets.

In **Wallets → Back up wallets**, download the encrypted recovery file and save the wallet password separately. You can also display the recovery phrase in a private interactive terminal with `docker compose exec basicswap bsx-admin recovery-phrase`. Keep a full stopped-volume backup for the Nostr identity, database, active swaps and signed refunds.

If you are upgrading an XBT wallet from coin ID 23, finish or recover pending XBT swaps, revoke your open XBT offers or let them expire, and back up the stopped volume. The upgrade moves the records to coin ID 22 and preserves the wallet derivation index and receive addresses.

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

The [release](https://github.com/connorslab/basicswap-docker/releases/tag/v0.19.7-paperclip.40) includes the tested Docker image as a compressed archive. Download the release assets into a dedicated directory to verify them with GnuPG and GNU coreutils. The Paperclip release key has primary fingerprint `AC12 1D21 CE3B B408 763D D608 1651 28AF 9E2F 3216`.

```sh
gpg --show-keys --fingerprint paperclip-release-signing-key.asc
gpg --import paperclip-release-signing-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS && sha256sum --check SHA256SUMS
```

After verification, load the image and start it alongside the downloaded Compose file. First-time wallet setup still needs outbound network access.

```sh
docker load --input basicswap-docker-0.19.7-paperclip.40-linux-amd64.docker.tar.gz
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
bash qa/smoke.sh ghcr.io/connorslab/basicswap-docker:0.19.7-paperclip.40
```

Set `BSX_UPGRADE_FROM` to the previously released image to initialize a test wallet on that version and upgrade it before browser verification. Set `CONTAINER_ENGINE=podman` for Podman, `CHROME_BIN` for an existing Chromium executable, or `BSX_QA_SCREENSHOTS` to a private directory to retain rendered views. The suite checks access policy, generated file modes, login, unlock, websocket upgrade, sorting, filtering, clearing, encrypted recovery download, container recreation and stopped-volume restoration. Its UI actions use an unfunded fixture.

## Additional XBT markets

On direct connections, BCH, DOGE, DASH, FIRO and PIVX use lightweight public indexes and sign locally. Each trades with XBT in either direction. Use standard transparent deposits. FIRO Spark, mining rewards and staking rewards are unsupported in these wallets. No extra blockchain download is needed.

Public services can associate address or script lookups with your IP. Two sources must agree before spending. Under **Settings → Coins → Backup RPC nodes**, you can add a read-only node to verify a payment if one public source is unavailable. At least one public index must still work. RPC credentials are stored in the service data and may be included in backups. Use a dedicated read-only login.

Keep a full service backup, including the internal wallet, address counters and active swap records. Finish swaps before switching network modes. These five wallets require direct access and do not operate over Tor.
