# Camus Station desktop

Camus Station opens the same continuous local learning workspace on Windows x64, macOS Apple Silicon and macOS Intel. Both original learning engines and their advanced controls remain. Docker Desktop with Linux containers is required. AI is connected in Settings → Connections & models; the personal workspace opens directly.

## Existing workspace

Install and open Camus Station with Docker Desktop running. The app resumes its checked installed services when needed. It does not import browser storage, move conversations, replace the engine profile or change provider credentials. Closing the window leaves services and learning jobs active.

Windows uses shell.localhost:8081. Mac uses localhost:8081 because its native WebView uses the macOS hostname resolver. An existing workspace is not silently reconfigured to change its authority or issuer.

## First-time setup

1. Start Docker Desktop and wait for its Linux engine. On Apple Silicon, enable support for linux/amd64 containers; the current full runtime uses those original images.
2. Open Camus Station and choose **Set up workspace**.
3. Select **manifest.private.json** from the complete approved offline runtime bundle. Keep its original camus-runtime-images.tar and both runtime-*.compose.json files together during setup.
4. Camus verifies the exact manifest, recipes and archive, imports any missing images, prepares private signing/internal authentication state and starts all ten services. No terminal, source checkout or host Python installation is needed. It then opens the shared workspace.

The full personal engine bundle remains private under its recorded distribution approvals. Public desktop downloads do not include or fetch those engine images. These are native installers with automatic setup from the reviewed offline bundle, not self-contained public full-engine downloads. Full integration and the 118-requirement repair program remain in progress.

Setup keeps a disk reserve and refuses existing foreign project data, unknown settings or changed installed images. It never pulls a replacement image or resets a volume to repair an error. Retry resumes completed setup stages with the same keys, credentials and data. A completed installation can restart without retaining the large offline archive; do keep its private setup settings and Docker volumes.

## Recovery and removal

If Docker is unavailable, start it and use **Try again**. If first-time setup was interrupted, keep the original bundle in place and retry. If settings or installed resources changed unexpectedly, review or restore the existing installation; setup refuses to overwrite it.

Removing or replacing the desktop app preserves app data by default. Keep the optional Windows app-data deletion choice off when preserving local browser state. Removing the Mac app preserves its separate app-data directory. Neither operation removes Docker workspace volumes or stops their jobs. Browser-only drafts remain in their original browser until an explicit preservation/migration path is completed.

Windows installers are unsigned; Mac installers are not notarized with an Apple Developer ID. Operating-system verification may require your explicit installation decision. This host has no automatic updater, telemetry or operating-system autostart. [Verification and current limits](execution/DESKTOP-PACKAGING-01.md).
