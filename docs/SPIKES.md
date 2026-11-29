# Phase 0 integration spikes — static findings and runtime test plan

**Scope (2026-11-29):** DeepTutor v1.7.4 at `upstream/deeptutor/` and OpenMAIC v1.5.0 at `upstream/openmaic/`, as pinned in the current merge-kit checkout. This is a **source inspection plus read-only Git checks**. No upstream files, dependencies, branches, commits, service configuration, or running deployments were changed. All five integration spikes below remain **runtime unverified**; the prime agent will run and record the measurements, screenshots, and integration tests. Do not treat feasibility notes or CLI examples as successful tests.

**Gate:** Phase 0 only; stop before G1 approval. This file proposes choices for ADRs; it does not authorize integration, upstream patches, licensing changes, provider-account access, or public deployment.

## 0. Evidence and exact source pins

The following commands ran at `/merge-kit` in PowerShell and produced the outputs quoted below (line breaks abbreviated only between distinct commands):

~~~text
git rev-parse HEAD
a886deaa84d39a9b56672f9d525ad4f3cc3eb6d6

git ls-tree -d HEAD upstream/deeptutor upstream/openmaic
040000 tree 958010d07ab7ea47d24fc2378148d519dc29e009 upstream/deeptutor
040000 tree b352d0cf5b95242513d2a7acf7f0a323744fdaf3 upstream/openmaic

git rev-parse 'v1.7.4^{tree}'
958010d07ab7ea47d24fc2378148d519dc29e009

git rev-parse 'v1.5.0^{tree}'
b352d0cf5b95242513d2a7acf7f0a323744fdaf3

git show --no-patch --format="%H %s" 8c262e96ed31cf488052b2d1e2172bf55da1d072
8c262e96ed31cf488052b2d1e2172bf55da1d072 Squashed 'upstream/deeptutor/' content from commit 341af37

git show --no-patch --format="%H %s" a45e65c6c22f3c84d406bcc602c930e8bc9e2ede
a45e65c6c22f3c84d406bcc602c930e8bc9e2ede Squashed 'upstream/openmaic/' content from commit 98a57eb
~~~

This confirms **tree equality to the pinned tags**, not runtime parity. Both imports use *squashed* subtree content. `git remote -v` showed `upstream-deeptutor` → `https://github.com/HKUDS/DeepTutor.git` and `upstream-openmaic` → `https://github.com/THU-MAIC/OpenMAIC.git` for fetch/push. Read-only `rg -n 'basePath|assetPrefix' upstream/deeptutor/web/next.config.js upstream/openmaic/next.config.ts` returned **exit code 1 (no matches)**. There is no checked-in `docs/SPIKES.md` predecessor. Local working-tree changes belonging to other Phase 0 workers remain untouched.

## S1. Same-origin path-prefix routing

**Static observation.** Both frontends are standalone Next.js applications (`upstream/deeptutor/web/next.config.js:93-133`, `upstream/openmaic/next.config.ts:4-11`). Neither currently declares a `basePath` or `assetPrefix` in its Next config. Each expects root-level page paths and `/_next/*` assets. DeepTutor's `web/proxy.ts:51-108` and `web/lib/proxy-policy.ts:25-39` forward its root `/api/*`, `/ws*` and `/files/*` to FastAPI; `/auth/callback` is an exact OAuth callback mapping (`proxy-policy.ts:9-17`). Its client URL helpers (`web/shared/api/client.ts:12-36` and `web/lib/workspace-scope.ts:46-56`) add workspace scope, **not** an app URL prefix. OpenMAIC has root `/api/*` routes (`app/api/`), root-relative fetches (e.g. `components/workbench/workspace/WorkspaceShell.tsx`), and middleware for access-code and anonymous-owner cookies (`middleware.ts:25-75`). It also emits `/vendor/interactive/*` assets and frame-ancestor policy (`next.config.ts:8-10,77-100`). An external proxy stripping `/tutor` and `/classroom` alone cannot establish that all browser requests, redirects, WS upgrades, and assets will stay in the correct prefix. A forwarded-prefix header has no visible Next config consumer.

**Target to test.** One TLS origin, root shell, `/tutor/*` → DeepTutor Next, `/classroom/*` → OpenMAIC Next; preserve the apps' FastAPI `/ws` upgrade and OpenMAIC Server Action/API paths. Prototype exact Next `basePath` builds and proxy routes in an isolated environment; record every necessary upstream change before proposing a patch. DeepTutor build-time `NEXT_PUBLIC_API_BASE` selection in `web/next.config.js:47-76` and the production launcher (`deeptutor/runtime/launcher.py:1573-1648`) must be checked for prefix handling. OpenMAIC's `NEXT_PUBLIC_*` feature flags are build-time arguments (`docker-compose.yml:8-24`). Cross-origin OAuth callbacks, JWE session handoff, Next image optimizer, font assets, POST body uploads, streaming, HMR and SSE need explicit checks. Never weaken CSP or request-header filtering to make an experiment appear to pass.

**Proposed PowerShell/browser probes (after the prime provides a disposable proxy deployment):**

~~~powershell
# Run from /merge-kit; substitute the actual test origin and published paths.
$origin = 'http://127.0.0.1:8080'
curl.exe -sS -D - -o NUL "$origin/tutor/chat"
curl.exe -sS -D - -o NUL "$origin/tutor/api/auth/status"
curl.exe -sS -D - -o NUL "$origin/classroom/"
curl.exe -sS -D - -o NUL "$origin/classroom/api/health"
# In browser/Playwright: follow page links, confirm /_next and asset requests stay in
# their namespace, hydrate fully, stream a turn, WS Upgrade, SSE, upload, and reload.
# Capture requested URL, response Location, Set-Cookie Path/Domain, CSP and failures.
~~~

**Runtime gap / pass condition.** No test proxy, build, HTTP trace, WebSocket handshake, redirect capture, screenshot or browser hydration run is recorded. Passing requires end-to-end paths including deep links and streaming, with two users and no conflicting `/_next`, `/api`, cookies or local storage keys. Merely receiving HTML 200 is insufficient.

**ADR choices.** (1) Preferred *only if proven*: basePath-aware builds and a thin, single-origin gateway, retaining both upstream UIs. (2) Fallback: distinct `tutor.example.test` and `classroom.example.test` subdomains linked by one shell and shared identity; this sacrifices literal same-origin but avoids unreviewed wholesale path rewrites. Review cookie Domain/Path, anonymous owner cookie injection, OAuth callback routing and frame-ancestor policy (`upstream/openmaic/packages/docs/content/docs/hosting.mdx:716-726`). (3) Treat response-body/JS URL rewriting at the proxy as a last resort: it is brittle for chunks, scripts, WebSocket and assets.

## S2. External identity / SSO feasibility

**DeepTutor static observation.** Authentication defaults off; turning it on uses `dt_token` HttpOnly JWT or Bearer tokens (`upstream/deeptutor/deeptutor/api/routers/auth.py:403-505`, `web/lib/proxy-policy.ts:9-11`). The backend checks its **own signing secret** with `jose.jwt.decode`, or validates a PocketBase token through a refresh call if that optional mode is enabled (`deeptutor/services/auth.py:260-345`). It populates the request-local account/workspace context (`api/routers/auth.py:434-452`), with a warning that missing this step can silently select the admin workspace. WebSocket auth checks `?token=` or the cookie **before accepting** (`api/routers/auth.py:597-632`). The Next proxy's JWT shape/expiry inspection is only an early redirect heuristic, not signature verification (`web/lib/proxy-policy.ts:64-90`). Its `/session-handoff` exchange is a *same-app private/public origin handoff*, not a general external-issuer SSO adapter (`api/routers/auth.py:1032-1200`). No supported generic trusted gateway identity reader was found in these entry points. Root `README.md` documents PocketBase as a single-user integration in multi-user constraints (`README.md:673-699`).

**OpenMAIC static observation.** Every owner-scoped route delegates to `lib/server/identity/`, with a documented custom `OwnerAuthMethod` registered once in `instrumentation.ts` (`upstream/openmaic/packages/docs/content/docs/hosting.mdx:374-420,471-560`, `lib/server/identity/index.ts`). Its signed-JWT gateway example (`hosting.mdx:561-683`) is **documentation for host-owned code**, not a bundled authenticator. Validate issuer/audience/algorithm/expiry/signature and use a stable subject → stable owner id. An invalid credential must return `invalid`, never silently fall back to anonymous; host methods can disable anonymous fallback and pre-minting. Built-in `OWNER_SINGLE_USER` and `PERSISTENCE_SHARED_OWNER_ID` cannot serve individual SSO users. Existing anonymous owner data requires an explicit claim strategy (`hosting.mdx:685-733`); silent merging is unsafe. The storage owner id is durable (`hosting.mdx:462-465`).

**Proposed isolated test.** Gateway proves a signed identity and maps stable principal IDs and least-privilege roles for both runtimes. Test a fresh admin, standard user and learner/guardian, both HTTP and WS auth, logout/session expiry, forged/replayed/expired bearer, direct-backend bypass, owner partition on courses/KBs and file/media access, switching users in one browser, an anonymous-to-account claim, and authorization after a restart. Do not copy raw IdP access tokens into app logs or share DeepTutor's JWT signing secret with the gateway by default. Probe authenticated endpoints in an **isolated** test environment using provisioned test accounts, never production credentials.

~~~powershell
# Read-only probes on a deployed test stack; expected response depends on auth config.
curl.exe -sS -D - -o NUL http://127.0.0.1:3782/api/auth/status
curl.exe -sS -D - -o NUL http://127.0.0.1:8001/health/ready
curl.exe -sS -D - -o NUL http://127.0.0.1:3000/api/health
# Test suites to run AFTER provisioning (not executed in this inventory):
# DeepTutor: relevant tests/api auth and WS authentication tests.
# OpenMAIC: tests/server/identity/cookie-guard.test.ts plus owner-auth tests.
~~~

**Runtime gap / ADR choices.** No external issuer, test gateway, session exchange or principal-mapping test was run. (1) Investigate a supported external-user-store strategy, but confirm PocketBase's single-user limit and user/grant mapping first. (2) Preferred for unified multi-user identity if no supported adapter exists: **small, reviewed** DeepTutor auth boundary adapter that verifies a separately signed gateway assertion in both HTTP and WS and installs the existing request-local user context. It is a proposed upstream patch subject to size/security approval and change documentation; no code change is authorized yet. (3) Independent app logins with navigation integration as an interim G1/G2-limited fallback. An OpenMAIC identity method alone does not create DeepTutor SSO. Extending DeepTutor's experimental Codex OAuth account-based model access is **out of scope** and approval-gated.

## S3. One canonical provider/model configuration

**DeepTutor static observation.** Its runtime settings live under `data/user/settings/*.json`, with the model catalog managed by the runtime service (`upstream/deeptutor/deeptutor/services/config/runtime_settings.py`, `README.md:615-641`). `deeptutor config apply FILE --check --home HOME` validates **only LLM, embedding, search and ports**, and `--check` does not write or contact providers (`deeptutor_cli/config_cmd.py:18-82`, `deeptutor_cli/setup_config.py:25-62,106-187,219-243`). This CLI is not a full voice/video/task-model/capability or per-user settings interface. The Settings API exposes an admin-only catalog draft/apply flow, `GET /api/settings/catalog` and service/model endpoints (`deeptutor/api/routers/settings.py:970-986,1823-2059`); use the supported model-catalog service and avoid hand-editing live JSON or raw credentials. Runtime effective settings may change on reload/restart, to be measured.

**OpenMAIC static observation.** `openmaic.yml` (or `OPENMAIC_CONFIG`) is loaded and validated at boot; provider credentials are environment variable references (`upstream/openmaic/lib/server/model-config/openmaic-yml.ts:1-12,529-551`). It defines deployment providers, default slot assignments, locked slots and `allowUserKeys`. Once the file exists, its provider/slot policy supersedes legacy environment defaults (`lib/server/model-config/deployment-layer.ts:129-188`). Each owner's saved overrides live in PostgreSQL and are surfaced by revisioned `GET/PUT /api/model-config`, where PUT rejects stale revisions with 409 (`app/api/model-config/route.ts:1-10,44-49,86-145`). A generated YAML file cannot model arbitrary per-owner overrides by itself; configuration migration must make this distinction explicit.

**Mapping proposal.** Define a versioned canonical schema for provider credentials/references and model roles (language, task, embeddings, speech/ASR, image/video, search, document parsing, per-capability slots). Generate a locked-down `openmaic.yml` plus injected secrets from that schema for deployment defaults; use DeepTutor's supported Settings/catalog service for the equivalent defaults. Record a capability-by-capability mapping table: DeepTutor model services ≠ OpenMAIC slot names, and not every provider supports the same transport, fallback, thinking, voice, or media capability. For account-specific OpenMAIC changes, respect per-owner API revisions/locks; for DeepTutor user grants and per-owner authentication, use its existing permission system. Keep generated outputs reproducible, atomic, versioned with rollback and scrubbed from diagnostic logs. A gateway-owned revision must detect out-of-band edits; decide whether to reject drift or sync back rather than overwriting it.

| Canonical model role | DeepTutor source surface | OpenMAIC source slot(s) | Mapping gap |
|---|---|---|---|
| Default chat | Model catalog LLM service | `llm`; `classroom`, `agent`, `course.*` inherit unless overridden | OpenMAIC agent slot requires tool calling and refuses thinking effort |
| Background task / title | Settings Task models | `agent.title`, `course.outline`, `course.actions` | Tasks and teaching stages do not correspond one-to-one |
| Speech and generated media | Voice / multimodal model services | `tts`, `asr`, `image`, `video` | Adapter options, language, voice catalogs and credentials differ |
| Search / retrieval | Search service and web fetch settings | `webSearch`, `webFetch` | DeepTutor embeddings and versioned KB indexing have no equivalent OpenMAIC model slot |
| Parsing and embeddings | Embedding service and parsing settings | `document` | OpenMAIC document slot is not a replacement for DeepTutor KB embeddings; optional parser licenses must be checked |

Source: `upstream/openmaic/lib/config/model-slots.ts:20-28,57-85,96-116`, `upstream/deeptutor/README.md:615-641`, `upstream/deeptutor/deeptutor_cli/setup_config.py:25-62`.

**Proposed safe validation and isolated write tests:**

~~~powershell
# Requires a prepared DeepTutor runtime; no install was performed here.
deeptutor config providers
deeptutor config apply .\spike-setup.json --check --home .\spike-runtime
# Use a file with harmless local-model settings and paths in an isolated home.
# For OpenMAIC: check a scratch YAML against its existing schema/test harness.
# In a disposable running stack, compare GET /api/model-config effective slots,
# then test PUT with the returned revision and a second PUT with a stale revision
# (expect 409). Never send an API key in a URL or write a real credential to Git.
# Read-only effective-model views:
curl.exe -sS -D - -o NUL http://127.0.0.1:3000/api/model-config
curl.exe -sS -D - -o NUL http://127.0.0.1:3782/api/settings/catalog
~~~

**Runtime gap / ADR choices.** No generated config, provider probe, revision-conflict test, restart, or cross-app model invocation was run. (1) Recommended ADR path: gateway schema plus generated deployment config, supported per-app APIs for runtime/application state, deterministic reconciliation. (2) Temporary Phase 1 deployment-default-only generator with explicit UI limitations and no promise of account-wide sync. (3) Raw dual-file writes are fragile and conflict with source-of-truth requirements; do not adopt without an ADR and safe migration. Keep Codex OAuth experimental; any GPL/AGPL/LGPL/unknown plugin or parser remains opt-in pending human license approval.

## S4. Resource footprint mechanisms

**Static topology.** DeepTutor's Compose defines `redis` (AOF), `pocketbase`, `deeptutor` (Next + FastAPI image) and an isolated `sandbox-runner` (`upstream/deeptutor/docker-compose.yml:26-43,45-72,77-143,155-208`). PocketBase is deployed in that Compose file even if its integration is not configured. Its runner has `mem_limit: 1g` and `pids_limit: 256`; these are limits, **not observed consumption**. The upstream full app is served on 3782/8001 by default and its runner health is checked internally; DeepTutor data and Redis/PocketBase paths are stateful. It can optionally load local model services and heavy knowledge/parsing dependencies.

OpenMAIC's default Compose starts `openmaic` and PostgreSQL 16, with a loopback-published 3000 port (`upstream/openmaic/docker-compose.yml:1-89`); MP4 `render-service` starts only with `--profile video-export` (`docker-compose.yml:92-161`). The render default cgroup limit is **8 GiB**, with a documented **4 GiB low-memory** profile; it also sets `shm_size: 2gb`. These are configuration ceilings, **not RAM usage measurements**. PostgreSQL keeps persistent data; media may use an optional S3 backend. Frontends use standalone Next.js builds (`upstream/deeptutor/web/next.config.js:114-122` and `upstream/openmaic/next.config.ts:4-7`). No reliable whole-stack RAM, CPU, disk, cold-start, peak or latency numbers exist in this report.

**Prime's proposed measurement protocol.** Use two clean Compose projects plus a neutral proxy; record actual container count, image/disk sizes, memory/CPU at cold start, 5-minute idle, first successful Chat and generated classroom, concurrent small requests, and optional image/video export. Record Windows Docker Desktop/WSL memory and CPU separately from container RSS/cgroups; track Redis, PostgreSQL, optional PocketBase, Python/Node, sandbox and MP4 render independently. Measure with and without the optional profile and with identical model endpoints/config; never interpret an idle number as a generation peak. Save sanitized outputs, configuration hashes, and the full environment description in Phase 0 evidence.

~~~powershell
# AFTER the prime has started and provisioned both stacks:
docker compose -f upstream/deeptutor/docker-compose.yml ps
docker compose -f upstream/openmaic/docker-compose.yml ps
docker stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}\t{{.PIDs}}"
docker system df
Get-Process -Name 'vmmemWSL','com.docker.backend' -ErrorAction SilentlyContinue |
  Select-Object ProcessName, CPU, WorkingSet64
# Confirm health endpoints and save timestamps around start/generation/export.
# Do not run docker compose down -v: persistent test datasets matter.
~~~

**Runtime gap / ADR choices.** No containers were started or measured by this worker. Decide (1) all default services vs optional Compose profiles for sandbox, PocketBase and renderer; (2) minimum supported Windows hardware after real peaks; (3) per-service memory limits, data volumes, and backups. Any full-stack 16 GiB estimate elsewhere in planning is a sizing hypothesis until measurements exist.

## S5. Upstream sync dry-run design

**Static observation.** Two upstream Git remotes are configured, tags v1.7.4/v1.5.0 exist locally, and path trees exactly match those releases (Section 0). The latest imports are **squash subtree merges**, so the rehearsal should use `git subtree pull --squash`, not a rewrite of checked-in upstream files or a source-tree copy. Strategy and patch bookkeeping are governed by `AGENTS.md` and `docs/MERGE-PROGRAM.md:99-105`; no patches exist in the scoped current work. A release's availability, new license, security advisory and compatibility must be reviewed before selecting a future tag.

**Disposable rehearsal (proposed only; not executed; creates temporary Git history only inside the clone):**

~~~powershell
# From /merge-kit, with a prime-selected upstream tag newer than the recorded pin.
$trial = Join-Path $env:TEMP 'merge-kit-sync-rehearsal'
git clone --no-hardlinks . $trial
git -C $trial remote add upstream-deeptutor https://github.com/HKUDS/DeepTutor.git
git -C $trial remote add upstream-openmaic https://github.com/THU-MAIC/OpenMAIC.git
$base = git -C $trial rev-parse HEAD
# Replace <reviewed-tag> with an existing release after checking advisories/licenses.
git -C $trial fetch upstream-deeptutor tag <reviewed-tag>
git -C $trial subtree pull --prefix=upstream/deeptutor upstream-deeptutor <reviewed-tag> --squash -m 'spike: test DeepTutor subtree sync'
git -C $trial diff --stat $base HEAD -- upstream/deeptutor
git -C $trial status --short
# Repeat for OpenMAIC only after inspecting the DeepTutor outcome; preserve the trial.
# No change, branch or commit is made in the original /merge-kit checkout.
~~~

Run each rehearsal from a fresh disposable clone or reset only the disposable clone after retaining the conflict report. Inspect changes confined to the intended subtree, compare release tags/trees and transitive licenses, test both upstream baselines, full Compose startup, shell contracts and parity scenarios, then document conflicts and the exact source-backed patch carry-forward. Record advisory/security patch deltas before approval. Never silently discard a capability to resolve a conflict.

**Runtime gap / ADR choices.** No fetch, pull, Git merge, conflict resolution, test or sync against a newer tag occurred here. (1) Recommended ADR: scheduled pinned subtree sync with `--squash`, isolated rehearsal clone, baseline and contract checks, then a reviewable PR. (2) Alternative: independently pinned Git submodules; simpler updates but changes the current source layout and packaging assumptions and requires an ADR. (3) Direct copy-over is not an auditable upgrade mechanism.

## G1 decisions and evidence still required

1. **Routing ADR:** demonstrate viable `/tutor/*` and `/classroom/*` prefixes with browser hydration, streaming, websocket/SSE, asset, upload and redirect evidence, or select the documented subdomain fallback.
2. **Identity ADR:** decide source of stable user IDs and signed gateway verification, including a reviewed DeepTutor HTTP+WebSocket boundary and OpenMAIC owner methods; test isolation, logout, role grants and anonymous claims.
3. **Configuration ADR:** pick canonical schema, role/slot mapping, secret handling, generated defaults, per-owner overrides and drift/rollback behavior. Keep experimental account-based access gated.
4. **Deployment ADR:** base minimum memory/CPU/storage requirements and optional service profiles on measurements taken by the prime on Windows + Docker.
5. **Sync ADR:** show a scratch subtree rehearsal and actual regressions/conflicts, compare release licensing/advisories, record pinned SHAs and permit no silent feature loss.

## 2026-11-29: Prime-run Windows probes (partial runtime evidence)

These commands were run on the actual Windows 11 Pro host, from `A:\merge-kit` and its pinned upstream directories. Their outputs supplement the **source-only** worker investigation above. No merged proxy, gateway, app/identity patch or integration code exists, so these are boundary and baseline probes, **not successful end-to-end integration spikes**.

### S1 — Actual root and prefixed URL behavior

After starting each source frontend through its upstream `dev` script (OpenMAIC on port 3000; DeepTutor Next auto-selected port 3001 because 3000 was occupied), and DeepTutor's Python backend on port 8001, HTTP probes returned:

~~~text
http://127.0.0.1:3001/chat                      HTTP 200
http://127.0.0.1:3001/tutor/chat                HTTP 404
http://127.0.0.1:3000/                          HTTP 200
http://127.0.0.1:3000/classroom/                HTTP 308 -> /classroom -> HTTP 404
http://127.0.0.1:3000/api/health                HTTP 200
http://127.0.0.1:8001/health/live               HTTP 200
http://127.0.0.1:8001/health/ready              HTTP 200
~~~

The two apps serve their own root namespaces, and guessed prefix paths are not mapped. This **does not prove that a properly configured external reverse proxy cannot work**, only that no built-in prefix route has been configured. Browser hydration behind a common-origin reverse proxy, Next chunk paths, authenticated redirects, WebSocket and SSE remain untested. Two unmodified source servers can coexist on distinct **ports**.

### S2 — Native auth status available; external sign-in still untested

~~~text
GET http://127.0.0.1:8001/api/auth/status         HTTP 200
GET http://127.0.0.1:3000/api/access-code/status   HTTP 200
~~~

These are successful unauthenticated status endpoints under the upstream local defaults; they do **not** confirm the ability to accept an external signed JWT or share a session. No gateway, issuer, user accounts, WS-auth test or tenant-isolation assertion was built or run. DeepTutor's default authenticated single/multi-user behavior remains source-reviewed only.

### S3 — Read-only config endpoints work separately

~~~text
GET http://127.0.0.1:8001/api/settings/catalog   HTTP 200
GET http://127.0.0.1:3000/api/model-config       HTTP 200
~~~

DeepTutor logged `Failed to initialize LLM client at startup: No active LLM model is configured` while still reaching `Application startup complete` and exposing readiness. No provider credentials were configured or exercised; no writes, generated config reconciliation, 409 revision-conflict test or cross-app model operation was performed. This confirms only that each **read** endpoint is available.

### S4 — Measured partial resource footprint and Docker build attempt

Windows host: Node **v22.20.0**, Python **3.11.5**, Git **2.53.0.windows.2**, Docker Linux engine **29.2.1** with **24 virtual CPUs** and ~**30.16 GiB** allocated to its engine. `docker compose -f upstream/openmaic/docker-compose.yml config --quiet` and the DeepTutor equivalent both returned exit code 0. OpenMAIC PostgreSQL 16 started via `docker compose -p openmaic-dev-db -f docker-compose.db.yml up -d --wait postgres` and reported `Healthy`. A later single `docker stats --no-stream` sample showed:

~~~text
openmaic-dev-db-postgres-1  43.09MiB / 30.16GiB  0.22%
Windows process python (DeepTutor API PID 46472) working set 153088000 bytes
Windows process node (OpenMAIC Next PID 26688) working set 2887172096 bytes
Windows process node (DeepTutor Next PID 42020) working set 1586716672 bytes
~~~

These are **momentary per-process/container observations** with development servers and other activity, not steady-state whole-stack capacity figures or memory limits. There is no full DeepTutor container measurement because its normal full Python profile includes unapproved AGPL/commercial PyMuPDF. Attempted unmodified OpenMAIC `docker compose build openmaic`; dependency build progressed through the Next production compile but exited **1**. The end of the Docker output includes `ELIFECYCLE Command failed with exit code 1` followed by Docker BuildKit `write /var/lib/docker/buildkit/containerd-overlayfs/metadata_v2.db: input/output error`; Docker layer/host storage and any earlier Next errors require triage. **No OpenMAIC application container was successfully built or run.** The project Docker compose configurations alone cannot establish container runtime parity.

### S5 — Executed same-tag subtree sync rehearsal

Created a **disposable detached worktree** under ignored `.phase0-artifacts/sync-trial` from the imported head. From inside it, ran both actual subtree pulls; the output and exit codes were:

~~~text
git subtree pull --prefix=upstream/deeptutor upstream-deeptutor v1.7.4 --squash -m 'spike: rehearsal DeepTutor same-tag pull'
Subtree is already at commit 341af371bf8143b2da3569084edf8e6cb46d7404.
exit 0

git subtree pull --prefix=upstream/openmaic upstream-openmaic v1.5.0 --squash -m 'spike: rehearsal OpenMAIC same-tag pull'
Subtree is already at commit 98a57ebedc3e311e669de17366adb1c20129b7cc.
exit 0

git status --short --branch
## HEAD (no branch)
~~~

The current release tags are already the newest verified stable releases, so this is a **successful same-tag no-op rehearsal only**. The newer-tag delta/conflict path remains untested. Neither pull altered the primary checkout; both imported source trees matched the tag source-tree hashes before the trial.

**Phase 0 outcome:** All five spike questions have source-backed findings. The prime ran concrete root-path, read-only auth/config, partial resource and same-tag sync probes. **None of the proposed merged-stack routing, SSO, settings reconciliation or full-stack resource scenarios has passed an end-to-end runtime acceptance test.** The outcome is a reviewable set of constraints and choices for G1, with explicit full-stack Docker/license and baseline-test blockers.

## Owner-added Skills Hub workstream

[SKILLS-SPIKES.md](SKILLS-SPIKES.md) records the additional Phase 0 results required by [SKILLS-HUB.md](SKILLS-HUB.md): reference skills and licenses, native storage/loader and vendor-format research, pinned 50-skill corpus, and the offline CLI and frame test. The isolated runner probe passed, but the stock runner and all Hub integration remain unverified. G1 is still pending.
