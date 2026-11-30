# Camus Station learning workspace

[Camus Station branding](../../docs/BRAND.md) is defined once in lib/brand.json and applied through shared components and generated icons.

This Next.js shell offers home, sign-in, skill entry and an authenticated Socratic conversation UI backed by the FastAPI gateway. Caddy is the reverse proxy, with separate hostnames because the upstream root routes overlap. Follow [deployment instructions](../../deploy/README.md) for functional sign-in and chat. Model settings currently use the native DeepTutor Settings page; unified model sync, marketplace/import UI, native dispatch on other surfaces and full parity remain unfinished. No iframe-only integration or fabricated model output.

The shell uses **Next.js 16.3.3**, **React 19.2.3** and **React DOM 19.2.3**, pinned exactly in `package.json` and `package-lock.json`. The owner approved local Sharp/libvips development/build use subject to unmodified, dynamically linked LGPL terms; public distribution still requires license review. See [license analysis](../../docs/LICENSES.md). Node **22.19+** required. No host installer is involved: `npm ci` installs local dependencies only.

## Glass Home checkpoint (2026-11-30)

Home uses the owner-authorized moonlit-city background, shared glass tokens, a floating dock, actual saved skill-chat links, and an owner-scoped plan stored on this device. Plan tasks can be added, completed, reopened, filtered and deleted; the weekly chart and ring derive from those actions. No example progress or model response is generated. Actual credential-backed chat data comes from the gateway.

The shared desktop provides three presets and nine live controls: surface opacity; independent panel, navigation and dialog blur; background brightness/blur/tint; border and inner highlight. Panel/navigation blur default to 3 px. Reduce transparency, commands, quick open, shortcut help and real tool links use this same component on every integrated origin. Implemented shortcuts are centralized in lib/desktop.mjs; normal typing is preserved. Theme import/export, background replacement, shortcut customization, global content search, terminal and full custom appearance management remain mandatory future acceptance work (C49-C54). The gateway now persists owner-scoped, revisioned appearance shared by all three origins (refreshed on focus). The remaining Settings categories still use their native functionality until their lossless adapters are built. This checkpoint does not establish whole-product parity.

Motion 14.14.0 and Lucide React 1.84.0 are pinned alongside the existing framework dependencies. Full notices are in docs/licenses. Home uses seven blur groups (five panel groups, header and dock), with no per-control filters; overlays suspend the panel/dock groups. The approximate six-layer target and broader performance/accessibility acceptance remain open under C42. The source uses the unprefixed backdrop-filter declaration so the production compiler emits both supported variants correctly. Parent entrance motion uses transform/opacity to preserve backdrop compositing.

Run actual Home interaction acceptance with the existing isolated native production images available:

```powershell
docker build -f deploy/Dockerfile.shell -t merge-kit-glass-shell:local apps/shell
$env:HOME_UI_CHECKS = '1'
.venv-deeptutor/Scripts/python.exe -B -u deploy/tests/check_combined_native_sso.py
# Then measure the newly printed artifact directory:
.venv-deeptutor/Scripts/python.exe -B apps/shell/scripts/measure-contrast.py .phase0-artifacts/<printed-directory>
```

Run those commands from the repository root. The script uses a disposable synthetic owner and port 18105, actual native services and pinned starter downloads, no model inference, and no response mocks. Do not run other disposable container jobs concurrently with its preservation snapshot. The 8080 preview, 8081 owner state and existing volumes are preserved. Selected review screenshots and the report belong in docs/qa/.

## Start on Windows / PowerShell

From this folder (`apps/shell`), for local development:

```powershell
npm ci
npm run dev
```

Open **http://127.0.0.1:4100**. The Next development listener is explicitly bound to `127.0.0.1` (not the LAN). Upstream applications must be started **separately** following their own setup instructions, with their required services; the shell does not start them.

Default explicit upstream origins:

| Setting | Default | Use |
| --- | --- | --- |
| `SHELL_DEEPTUTOR_URL` | `http://127.0.0.1:3782` | Direct tutor page links; page HTTP check at `/chat` |
| `SHELL_DEEPTUTOR_API_URL` | `http://127.0.0.1:8001` | Read-only API readiness probe `/health/ready` |
| `SHELL_OPENMAIC_URL` | `http://127.0.0.1:3000` | Direct classroom links and `/api/health` probe |
| `SHELL_SKILLS_GATEWAY_URL` | *unset* | Configured gateway enables SSO navigation; browser requests use same-origin `/gateway/*` via Caddy |
| `SHELL_SMOKE_URL` | `http://127.0.0.1:4100` | URL for the local smoke script only |

To change a service origin **before** starting the shell, use PowerShell:

```powershell
$env:SHELL_DEEPTUTOR_URL = 'http://127.0.0.1:3782'
$env:SHELL_DEEPTUTOR_API_URL = 'http://127.0.0.1:8001'
$env:SHELL_OPENMAIC_URL = 'http://127.0.0.1:3000'
npm run dev
```

Origins must be absolute HTTP(S), with no credentials or path/query. Endpoint selection comes **only from operator environment**, not query parameters, incoming browser requests or untrusted documents; probes are fixed read-only GETs.

The pinned source paths corresponding to navigation are independently asserted by `tests/navigation.test.mjs`. DeepTutor has native `/chat`, `/learning`, `/learning/reading`, `/learning/books`, `/learning/practice`, `/knowledge-bases`, `/co-writer`, `/memory`, `/kanban`, `/settings` and `/space/skills` pages. OpenMAIC's `/` entry works with its default classic layout; `/workspace` **may redirect to home** while its workbench flags are off. Dynamic course URLs require actual IDs and are never fabricated.

## Test and observe

```powershell
npm test
npm run build
npm run start
# In another PowerShell, while the shell server is running:
npm run smoke
```

The smoke script checks the named shell pages and health endpoints. The JSON status endpoint performs live read-only checks; an HTTP response is not proof of model access or native SSO. For actual production screenshot capture, use `scripts/capture-production.cjs` through the running Caddy stack with an isolated test account and real installed skill. No demo responses or route interception. Screenshots are ignored local artifacts in `.phase0-artifacts/phase1-screenshots`.

The local health API returns truthful negative flags: `sharedSignIn: false`, `prefixRoutingVerified: false`, `skillsHubWired: false`.

## Integration boundaries

- **Routing:** Caddy uses separate local hostnames, preserving upstream root `/_next` and API paths rather than rewriting unverified `basePath` prefixes.
- **Identity:** gateway host-bound local sessions and native DeepTutor administrator sign-in are verified. The separate OpenMAIC owner patch passes isolated production HTTP SSO and revocation; combined persistent stack and actual classroom browser acceptance remain.
- **Settings:** the shell does not read, generate or mutate DeepTutor JSON settings, OpenMAIC YAML or PostgreSQL model preferences.
- **Skills:** the authenticated Socratic starter can be installed and opened through the gateway. The full unified Skills Hub, compatibility layer, runner and real model acceptance remain incomplete.
- **Compliance:** only the recorded local-use license approvals apply; PyMuPDF is personal/development-only and optional. Public release requires license review and G2 approval.

The shell has five exact direct dependencies plus their locked transitive dependencies. It provides the framework used by both upstream UIs without copying upstream code. The local Docker proxy publishes loopback only. See `docs/STATUS.md` and accepted ADR 0006 for the latest evidence and remaining gates.

## Shared desktop integration

One component (`components/desktop.jsx`), route registry (`lib/navigation.mjs`), validated appearance schema (`lib/appearance.schema.json`) and material stylesheet (`app/globals.css`) own the desktop. `scripts/build-desktop.mjs` bundles the native entry with pinned esbuild and scopes the chrome CSS with pinned PostCSS. Generated public/desktop assets are ignored and rebuilt by npm build/dev. Native lesson/slide content does not receive the chrome CSS reset.

Caddy serves /desktop from this shell on each native origin, after native host authentication. Tiny opt-in layout hooks load the assets; native React trees and providers stay mounted. The Tutor tools button opens the existing history/workspace sidebar as a contextual drawer; Escape/scrim close it. Its mobile inert handling stays native. This avoids a second permanent global rail.

Authenticated appearance writes use Origin + CSRF, strict shared-schema validation and optimistic revisions. The new desktop.sqlite3 is additive under private gateway state; it changes no identity, provider, native or skill format. Stale writes fail with reload/retry, rather than overwriting another window. Anonymous choices stay device-local; prior local choices are a fallback only when no canonical record exists. Changes apply immediately; Done flushes pending saves. No credentials or arbitrary URLs are appearance settings.

Build the gateway, integrated Tutor web (MERGE_DESKTOP=1 build arg), opt-in classroom (MERGE_DESKTOP=1 runtime) and shell images as described in docs/qa/2026-11-30-desktop/REVIEW.md. Then run the isolated suite with DESKTOP_UI_CHECKS=1; add HOME_UI_CHECKS=1 for every Home interaction. It checks canonical preferences both directions, native tools, palette, boundaries and 20 viewport combinations. These tests do not establish full native feature/settings parity.


Appearance uses the same full component at /settings/appearance, in the quick dialog and in the native Tutor Appearance slot. Full built-in palettes include system, dark, light and cream modes. Custom palettes support live edit, duplicate, rename, JSON import/export and deletion. Private local background copies support preview/cancel/apply, visibility, position, fit, scale and deletion; 46 native editor styles plus Auto retain their original identifiers. Native font/wrapping/line-number controls remain accessible. Settings category links preserve native capabilities until supported API adapters consolidate them. No provider synchronization or real model success is inferred from theme integration.
