# Camus Station desktop

The first-party Tauri 2 host opens the continuous Camus workspace on Windows x64, macOS Apple Silicon and macOS Intel. Both original learning engines remain services, including their native Chat, Classroom, tools and advanced options. The personal workspace opens directly; AI access is connected in Settings.

## Run and set up

Docker Desktop with Linux containers is required. Existing checked services resume without replacement or data migration. On a fresh machine, **Set up workspace** selects the complete reviewed offline runtime bundle; the native controller verifies/imports its original images, prepares private identity state and starts all ten services. No host Python, source checkout or terminal is required. Linux/AMD64 container emulation is required on Apple Silicon.

The full personal engine bundle remains private under its separate distribution approvals. Public native installers do not include or fetch those images. [Complete setup/recovery guide](../../docs/DESKTOP-SETUP.md), [recorded verification and remaining limits](../../docs/execution/DESKTOP-PACKAGING-01.md).

Setup refuses foreign/changed installed resources and settings instead of recreating them. Retry retains completed bootstrap stages, signing keys and data. A completed installation resumes without retaining the archive. Closing the window leaves services and jobs active. Removing/replacing the app preserves app data by default; Docker volumes remain separate. Browser storage and browser-only drafts are not silently imported.

## Build and verification

Use Node22+, Rust1.94.0, Python3.11+ for the standard-library build notice collector, and the platform build tools. Rust and npm graphs are locked. Run npm ci --ignore-scripts --prefix apps/desktop, cargo test --locked --manifest-path apps/desktop/src-tauri/Cargo.toml, then node apps/desktop/scripts/build.mjs --bundles nsis on Windows or --bundles app,dmg on macOS. CAMUS_BUILD_PYTHON can select an existing build interpreter. Output stays under .phase0-artifacts; Windows builds retain at least10GiB free on C:.

Every build verifies original source hashes/notice provenance and includes complete notices and all five unmodified MPL source archives. Complete dependency sources accompany the installers. The [exact241-package native profile](../../docs/execution/desktop-client-candidate.json) has owner distribution approval; personal engine-image distribution restrictions remain.

scripts/check-platform.py exercises the actual hidden native WebView against a synthetic loopback server. scripts/check-windows-installer.py and check-macos-installer.py verify actual package lifecycle/data preservation. deploy/desktop/check_native_setup.py exercises the same native provisioning function on a fresh no-egress project, including bootstrap interruption/retry and archive-free recovery. It uses no real provider/OAuth or owner desktop input. Full Mac Docker hardware and complete learning journeys are separate from native builds/probes.

The --runtime-probe option is a read-only health check. Startup-only privileged commands require the exact bundled page and are denied to learning/generated content. Docker subprocesses have time/output bounds. The build workflow stages an existing exact-commit draft only; it cannot publish. Windows installers are unsigned; Mac installers are not Developer-ID notarized. This host has no automatic updater, telemetry or OS autostart.
