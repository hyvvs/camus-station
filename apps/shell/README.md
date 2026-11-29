# Unified learning shell — Phase 1 vertical slice

This Next.js shell offers home, sign-in, skill entry and an authenticated Socratic conversation UI backed by the FastAPI gateway. Caddy is the reverse proxy, with separate hostnames because the upstream root routes overlap. Follow [deployment instructions](../../deploy/README.md) for functional sign-in and chat. Model settings currently use the native DeepTutor Settings page; unified model sync, marketplace/import UI, native dispatch on other surfaces and full parity remain unfinished. No iframe-only integration or fabricated model output.

The shell uses **Next.js 16.3.3**, **React 19.2.3** and **React DOM 19.2.3**, pinned exactly in `package.json` and `package-lock.json`. The owner approved local Sharp/libvips development/build use subject to unmodified, dynamically linked LGPL terms; public distribution still requires license review. See [license analysis](../../docs/LICENSES.md). Node **22.19+** required. No host installer is involved: `npm ci` installs local dependencies only.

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

Next's dependency footprint is three exact direct dependencies plus their locked transitive dependencies. It provides the framework used by both upstream UIs without copying upstream code. The local Docker proxy publishes loopback only. See `docs/STATUS.md` and accepted ADR 0006 for the latest evidence and remaining gates.
