# Camus Station desktop client

The first-party Tauri2 host opens the existing continuous Camus workspace. Both learning engines remain unchanged services; the desktop client does not replace Chat, Classroom, tools or their advanced controls. Personal workspaces open directly and AI access remains in Settings.

This is an in-progress packaging candidate. Windows x64 builds exist; Mac builds and complete release/distribution acceptance are pending. It currently attaches to an existing local Camus deployment at http://shell.localhost:8081. **Fresh learning-service provisioning is not packaged yet.** The installer is not a self-contained replacement for the full runtime and must not be presented as one.

## Existing local workspace

Start Docker Desktop in Linux-container mode. From this checkout run the existing `deploy/provision_local_owner.py start` with the project Python environment; this preserves installed service/container configuration and volumes. The desktop client can also resume stopped containers belonging to the existing `merge-kit-local-owner` project. It never recreates services, pulls images, changes providers or stops the engines when its window closes. A missing installation receives an actionable startup error rather than a replacement empty workspace.

Existing server-side conversations, materials, settings and connections are reused. Browser profiles remain separate: browser-only unsent drafts are not silently imported into the native WebView. Preserve the existing browser profile and use the existing export/import mechanisms when an explicit migration is desired. Uninstall/update preservation and fresh-runtime setup remain acceptance gates.

## Build and verification

Use Node22+, Rust1.94.0 and the platform build tools documented by Tauri. Exact Rust and npm graphs are locked. Run `npm ci --ignore-scripts --prefix apps/desktop`, `python apps/desktop/scripts/collect-notices.py`, `cargo test --locked --manifest-path apps/desktop/src-tauri/Cargo.toml`, then `node apps/desktop/scripts/build.mjs --no-bundle`. The build wrapper keeps compiled output under the workspace's private .phase0-artifacts directory and refuses a Windows build with less than10GiB free on C:.

The `--runtime-probe` executable option is a read-only loopback health check. `scripts/check-platform.py` runs actual hidden native WebView diagnostics against a fixed synthetic server. The larger `scripts/check-native.cjs` runs only inside the disposable two-engine integration fixture; it does not operate the owner's desktop, use real AI/OAuth or open the owner's browser. All diagnostic profiles are isolated, their downloads stay in their private test directory, and startup commands are unavailable to learning content.

Native platform builds run on Windows2025, macOS15 Apple Silicon and macOS15 Intel. A passing build is not full provider/journey acceptance. No installer is published by the build workflow. Signing/notarization, notices/corresponding sources, fresh setup and complete compatibility require their recorded release checks. No auto-update or OS autostart is enabled.


The packaging wrapper requires Python 3.11+ for the standard-library notice collector (`CAMUS_BUILD_PYTHON` can select an existing interpreter). Each build verifies the exact target graph, registry archive checksums and supplemental notice provenance, then embeds notices and the five unmodified MPL source archives. Complete third-party source archives are generated beside the candidate in the private build output. [Profile and review scope](../../docs/execution/desktop-client-candidate.json). This does not clear the separately installed engine images for redistribution.

Startup CLI inspection/start operations are bounded by time and output limits; a stalled Docker process is terminated and reaped so Retry can recover. Closing the workspace still leaves the learning services and running jobs intact. Diagnostics log stage numbers and local origins only, and use no real provider or account.


The Mac client uses plain `localhost:8081` because WKWebView uses the macOS resolver for hostnames. The packaged runtime explicitly supports that loopback alias; existing Windows installations keep `shell.localhost:8081`. The fresh private packaging recipe chooses one matching platform authority/issuer and retains the strict native transport, origin and CSRF checks. Existing Windows installations are not reconfigured. Native hostnames and ports are fixed, not selected by remote content. Browser storage is not copied or silently migrated.
