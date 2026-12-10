# Camus Station desktop candidate

The desktop app opens the same local learning workspace as the browser. The current candidate connects to installed Camus learning services; automatic installation of a complete new engine runtime is still being finished. It is not a self-contained fresh-install release yet.

## Open an existing workspace

1. Keep Docker Desktop running with Linux containers.
2. Install and open Camus Station. The app resumes its verified installed services when needed.
3. Connect AI in Settings → Connections & models. Your existing saved account and model remain on the local service; no local sign-in is required.

Closing the desktop window leaves the learning services and running jobs active. The app does not import browser storage or move conversations, provider credentials or learning data. Browser-only drafts remain in their original browser until an explicit preservation/migration path is completed.

Windows uses the existing shell.localhost:8081 workspace. The Mac candidate uses localhost:8081 because the native WebView uses the macOS hostname resolver. A fresh Mac runtime must have that same gateway authority and issuer; the installer does not silently reconfigure an existing workspace.

## If the workspace does not open

Start Docker Desktop, wait until its engine is running, and use Retry. The app starts only stopped services from its verified existing project. It does not create another account, reset volumes, replace an installed engine profile or discard data to repair startup.

A separate private offline runtime candidate has been built for the approved personal setup. Its engine images are not public release downloads while their distribution review remains open. Fresh platform configuration/bootstrap has been tested on the Windows host's Linux engine; full Mac Docker hardware acceptance and automatic desktop setup remain open. See [packaging status](execution/DESKTOP-PACKAGING-01.md) for the exact current scope.

## Remove or replace the desktop app

The Windows install/update/uninstall candidate preserves existing app data by default. Keep the optional app-data deletion choice off when preserving local browser state. Removing the Mac app preserves its separate app-data directory. Neither operation removes Docker workspace volumes or stops their jobs.

Candidates are not signed with a Windows publisher certificate or notarized with an Apple Developer ID. Operating-system verification may require your explicit installation decision. No updater, telemetry or operating-system autostart is enabled by this native host.
