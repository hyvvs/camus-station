# Unified learning shell — local Phase 1 foundation

This is a **reversible Next.js entry/navigation shell**, not a reverse proxy, SSO service, Skills Hub, or a claim of merged parity. It opens the pinned upstream applications at their *own* explicitly configured origins. No iframes, provider/model writes, token forwarding, database mutations, skill installation/execution, or shared sign-in are implemented.

The shell uses **Next.js 16.3.3**, **React 19.2.3** and **React DOM 19.2.3**, pinned exactly in `package.json` and `package-lock.json`. These three direct dependencies are MIT-licensed, but the final lock audit found optional Sharp/libvips entries with LGPL terms, including installed Windows x64 and WASM packages. The initial local build preceded this discovery; further shell dependency installation/build and distribution are gated on the owner's license decision. See [license analysis](../../docs/LICENSES.md). Node **22.19+** required. No host installer is involved: `npm ci` installs local dependencies only.

## Start on Windows / PowerShell

After resolving the dependency license gate, from this folder (`apps/shell`):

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
| `SHELL_SKILLS_GATEWAY_URL` | *unset* | Display-only gateway endpoint on `/skills`; not wired/probed |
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

The smoke script makes real HTTP requests to `/`, `/skills`, `/api/health` and `/api/upstream-status`, checks status codes and response contracts, and **does not require upstream services to be running**. Missing upstreams are reported as `unreachable`, not as fake success. The home page and JSON endpoint perform live read-only HTTP checks on the configured origins; a response means only the named HTTP path responded, not that model providers, user authentication, generation, routing or the entire app works.

The local health API returns truthful negative flags: `sharedSignIn: false`, `prefixRoutingVerified: false`, `skillsHubWired: false`.

## Integration boundaries

- **Routing:** neither pinned Next frontend has a verified `basePath`. Links directly open upstream root URLs, preserving their separate `/_next`/API paths. No `/tutor/*` or `/classroom/*` proxy is installed.
- **Identity:** each upstream still manages its own cookies/accounts. The shell creates no session and cannot bridge DeepTutor's `dt_token` or OpenMAIC's owner identity.
- **Settings:** the shell does not read, generate or mutate DeepTutor JSON settings, OpenMAIC YAML or PostgreSQL model preferences.
- **Skills:** `/skills` is a **connection status page** and links to DeepTutor's real native skills manager. It is not the required unified Skills Hub, skill compatibility layer or sandbox; it never runs imported code. Setting `SHELL_SKILLS_GATEWAY_URL` displays the operator-supplied endpoint but does not connect it.
- **Compliance:** all upstream license gates remain open, notably OpenMAIC LGPL `mathml2omml` and DeepTutor full-profile AGPL/commercial PyMuPDF. No full/production deployment, Docker exposure, or gated integration is authorized.

Next's small dependency footprint here is three exact direct dependencies plus their locked transitive dependencies. It is still heavier than a Node standard-library server, but provides the same framework used by both upstream UIs for future shell components, accessibility and tested Next routing without copying upstream code. No Docker or public bind settings are included in this increment. See `docs/INVENTORY.md`, `docs/SPIKES.md`, `docs/STATUS.md` and the proposed routing/identity ADRs.
