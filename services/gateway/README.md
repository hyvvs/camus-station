# FastAPI gateway — Phase 1 vertical slice

`app.py` is the FastAPI application factory (not a generic proxy). Caddy
owns routing and streaming transport. `identity.py` provides explicit
single-local-owner identity, host-bound cookies, CSRF, revocable sessions
and one-use cross-host handoff. Native DeepTutor sync uses only the actual
native login API for a preprovisioned same-credential admin; no token
forging, provider-account OAuth or user migration. OpenMAIC has an opt-in
signed owner verifier recorded in patches/openmaic/0001-gateway-owner-auth.md.

`chat_api.py` authenticates reads and writes, fixes the first-slice
workspace to the local personal workspace, installs the reviewed pinned
Socratic starter and creates a persistent binding. `deeptutor_client.py`
projects that prompt-only skill via the supported native skill API, validates
the installed body, intercepts its invocation, and consumes native v2
WebSocket turn events. DeepTutor remains the transcript and model authority;
the gateway persists its authenticated upstream-assigned session ID.
No general proxy, arbitrary tool execution, or simulated model replies.
Model configuration uses native Tutor Settings for this slice; unified
model/config sync and additional skill/surface adapters are still required.
Run the local stack following [deploy/README.md](../../deploy/README.md).
For Windows tests use the venv with the exact requirements lock. The
synthetic contract fixtures are not a real model acceptance test.

## Existing domain foundation

`skill_chats.py` is the durable control-plane store for ordered, pinned
skill-chat bindings. It uses Python 3.11 standard library only. An authorized
caller can create a normal chat or a kept-active Hub chat, enumerate its own
workspace chats, attach up to three skills, pause/resume/end, reorder and
change the chat model. Each edit requires the current revision. Active
bindings are returned in priority order for a future runtime adapter.

Run on Windows PowerShell from the repository root:

```powershell
$env:PYTHONPATH = (Resolve-Path packages/contracts/python).Path + ';' + (Resolve-Path services/gateway).Path
python -B -m unittest discover -s services/gateway/tests -v
```

The JSON records are inspectable, versioned and written atomically; the
gateway metadata root is private, not mounted in the skill runner. The
user's notes, files and skill-created progress remain in the separately
authorized workspace content directory. This store assumes a single
gateway process and a trusted storage root, not shared multi-process writes.

The store is not itself an authentication or permission system. The
first-slice HTTP adapter derives owner from the verified gateway identity
and fixes the workspace; general multi-workspace adapters must authorize
membership, never trust raw caller-supplied IDs. Attachments must be resolved
against the canonical enabled registry, and every turn must revalidate
permissions and the pinned revision before loading instructions or executing
anything. General context compaction, model execution, permission prompts
and stateful starter workflows remain acceptance work; these domain tests
alone do not satisfy C22–C28.

`skill_sources.py` parses GitHub/skills.sh URLs and pasted ecosystem
installer commands into inert source references; it never starts a host
installer. A later fetcher must resolve refs (including ambiguous branch
paths) and verify immutable commit provenance before import.

`skill_archives.py` inspects ZIPs in memory, including actual decompressed
sizes and CRC checks, rejecting traversal, special files, ambiguous Windows
paths and collisions. It identifies skill, license and executable-candidate
files without executing or extracting them. The initial limits are 16 MiB
compressed, 64 MiB expanded, 4096 entries and 1 MiB per SKILL.md. These
limits and the private single-writer store are implementation choices, not
owner-approved scope reductions; large repositories need a bounded selected
package fetch path. Preview is not install, license clearance or a safety
verdict. Source resolution, actual install/enablement, permission enforcement,
marketplace search, folder input and runtime adapters remain outstanding.

`skill_registry.py` implements reviewed local ZIP install, immutable
owner-private content versions, workspace enablement, exact byte reads,
update and removal. Local content versions are SHA-256 digests, explicitly
not Git commits. ReviewedImport is an internal trust boundary and must not
be exposed as a public JSON request or inferred from archive metadata.
No real third-party install or license approval is included.

`skill_permissions.py` records a single consent envelope per skill version
and declared capabilities. Allow is durable within a chat; Always allow
applies throughout the workspace. Not now suppresses that chat's access.
Trust-all and trusted verified sources never grant host execution, secrets
or any capability outside the declared set; the contained runner still has
to enforce the actual policy. An expanded envelope or version needs a fresh
explicit grant unless the user's trust setting applies.

`skill_preferences.py` persists non-secret typed config, auto activation,
dismissal, workspace/subject rule references and defaults with revision
checks. The reviewed schema and rule references are internal adapter input.
No raw imported frontmatter can enable itself. A changed config version
requires an explicit migration instead of silently reinterpreting values.

`skill_turns.py` combines the owner-private enabled registry, reviewed
manifest resolver, parser, chat state, preferences and permission policy.
Suggestions do not load bodies. Selected approved guidance is read from
the exact version; disabled/removed/stale versions become visibly inactive.
This returns a selection plan, not a model response or execution receipt.
Rules remain references requiring runtime resolution. No runner or provider
is called, and the runtime must revalidate permission and pinned identity
before execution. The single-process metadata stores must not be shared
between gateway workers or mounted into skill containers.

Docker Compose test-only verification (from repo root; no upstream
services, no network, no provider keys):

```powershell
docker compose -f deploy/compose.contract-tests.yaml run --rm --no-deps contract-tests
```

## Shared appearance

`desktop.py` exposes authenticated GET /gateway/desktop and CSRF-protected POST /gateway/desktop/appearance. One JSON schema in apps/shell/lib defines defaults and permitted values; the gateway image copies that exact schema. Additive desktop.sqlite3 stores owner + revision + public appearance only. Transactions reject stale revisions with 409, bounded JSON and strict validation reject arbitrary destinations/code. No existing/native configuration is migrated. Tests cover host binding, CSRF/Origin, persistence, owner separation and conflicts.


The appearance context also returns owner-scoped custom themes and background metadata. POST /desktop/themes creates or updates a validated palette; /themes/delete requires its current revision. POST /desktop/backgrounds accepts a bounded raw PNG/JPEG/WebP body with CSRF and an optional X-File-Name display name; GET /backgrounds/{id} serves only the requesting owner's saved copy. POST /backgrounds/delete removes that copy and its selection. All paths below /gateway. Theme colours accept only six-digit hex values; raster dimensions/chunk structure are bounded. Old appearance records/clients remain compatible; see ADR 0009. Asset bytes and provider credentials never enter the browser paint cache.

## Personal desktop access

workspace.py implements the owner-selected direct loopback workspace mode. It verifies a normal token from the native issuer through the private deployment adapter, caches it encrypted, and opens host-only sessions with Origin/CSRF and trusted-edge checks. Native owner IDs/data are preserved. User-facing local password login/logout are disabled in this mode; AI access is optional in Connections. See ADR 0012 and docs/ROADMAP-REVIEW-2026-11-30.md for current scope. The opening paragraph above documents the older/general account mode.
