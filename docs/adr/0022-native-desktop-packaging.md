# ADR0022: native desktop host over the continuous workspace

Status: accepted implementation direction within the owner's2026-12-04 Windows/macOS packaging instruction; release acceptance remains open.2026-12-10.

Use a small first-party Tauri2 host in apps/desktop and the existing continuous frontend. Keep both engines, their APIs, formats, grants, tool/provider settings and original standalone deployment sources. This adds an operating-system window and packaging; it does not port Python to TypeScript or reimplement native business features. The original upstream desktop is Electron-based; its source and capabilities remain preserved, and whole desktop/upstream parity is not inferred from this new host.

The canonical existing loopback workspace opens directly. Bundled startup alone can request service readiness/start; remote workspace/generated content receives no privileged startup bridge. Host navigation stays on the canonical local origin, deliberate external links use the system browser, and actual popup proxies, downloads and HTML file handling must be verified per platform. Preserve opaque HTML/CSP. Never import account credentials or copy browser storage silently.

Existing-runtime resume starts only stopped, verified project container IDs. No container recreation/image pull, account change, service shutdown on window close, updater, telemetry or OS autostart is introduced. Fresh full-runtime provisioning, source-bind removal/portable data location, browser-only draft migration, installer lifecycle and signing/distribution remain explicit acceptance work. Personal-only engine images are not public release artifacts.

Pinned Tauri2.13.0/build2.8.0/CLI2.13.0 have a reviewed239-package Windows/macOS target graph with known permissive and MPL2.0 declarations; retain original notices and corresponding source before distribution. The installer uses zlib NSIS compression. Build outputs live on the project drive and retain the existing10GiB C: headroom guard. Unused build cache may be reclaimed; installed/rollback images, volumes, accounts and backups stay protected.

Reproduce actual hidden native tests through the bounded NATIVE_DESKTOP_UI_ONLY fixture or check-platform.py. Mac compilation/platform checks are distinct from configured engine and complete journey acceptance. All118 requirements/32 tasks remain; packaging precedes the requested return to active UI-COH-01/work-order1. No source merge or public release is inferred from this ADR.
