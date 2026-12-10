# Maintaining the three packages

| Component | Source of truth | What belongs there |
| --- | --- | --- |
| BasicSwap with XBT | [connorslab/basicswap, dev](https://github.com/connorslab/basicswap/tree/dev) | Swap protocols, wallet behavior, market maker, web application and their tests |
| Common Linux runtime | [Dockerfile.runtime](Dockerfile.runtime) and [runtime/](runtime/) in this repository | Engine pin, dependencies, coin binaries, wallet bootstrap, admin commands and service launcher |
| Standalone Docker | [Dockerfile](Dockerfile), [standalone/](standalone/) and [compose.yaml](compose.yaml) | Loopback web access, public wallet-server defaults and the persistent volume |
| StartOS | [basicswap-startos adapter](https://github.com/connorslab/basicswap-startos/tree/packaging/shared-runtime) | StartOS configuration, dependencies, service actions, backup hooks and package metadata |
| Umbrel | [paperclip-umbrel-app-store adapter](https://github.com/connorslab/paperclip-umbrel-app-store/tree/packaging/shared-runtime/images/basicswap) | Umbrel authentication, available node connections, app proxy and store metadata |

### Updating BasicSwap

1. Merge application changes into `connorslab/basicswap:dev` and run its tests. The shared release branch can include shipped features outside the scope of the upstream XBT pull request.
2. Update the commit and source archive checksum together in `Dockerfile.runtime`. Build and test the runtime once. A release pins a full commit and a SHA-256, so advancing the branch does not change older releases.
3. Build each platform adapter from the same runtime manifest digest. Test clean startup and preserved wallet data through an upgrade. Release each adapter on its own schedule. When releasing Umbrel, record the engine commit in the store's `upstream.json`. Advance its `main` and `packaging/shared-runtime` branches to the same tested commit. For StartOS, advance `main`, `startos-dev` and `packaging/shared-runtime` together.
4. For the standalone release, export the tested runtime and final images as OCI archives. Record both registry references and manifest digests in `images.lock`. Make a Docker-format archive of the final image for offline installation. Sign the release asset checksums with the Paperclip release key.
5. Upload the signed assets to a draft release and run the **Publish signed Docker images** workflow for its tag. Verify both images can be pulled without signing in, test the published Compose configuration and publish the release.

The first shared build uses [BasicSwap commit 403272b1](https://github.com/connorslab/basicswap/commit/403272b1f952dd6d12ce19750d16c2e78b31ed8f). The commit incorporates the engine patches from StartOS revision 17 and the Umbrel beta 14 Electrum balance fix. The SHA-256 for its source archive is `41e6f0cd365f9e9b881a1d68e360ddf012ac68b703a6976e3730715575865534`.
