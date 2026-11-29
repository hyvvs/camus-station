# Merge-kit status

**Active phase:** Phase 1 — owner explicitly instructed continuation after the native-usage documentation checkpoint. **Gate:** Phase 1 work authorized; remaining G1 technical evidence and individual ADR/license/patch decisions are not implicitly approved. G2 remains mandatory; no merge or release.

## 2026-11-29 · Owner decisions and vertical slice

- Accepted [ADR 0006](adr/0006-fastapi-caddy-vertical-slice.md): FastAPI gateway, Caddy proxy, gateway skill interception; proxy/SSO then real streamed Socratic chat before broader Hub/runner/compatibility/dispatch. No upstream dispatcher patches unless unavoidable and under 50 lines.
- Local license approvals recorded in [LICENSES.md](LICENSES.md) and THIRD_PARTY_LICENSES.md. PyMuPDF optional/off by default, development/personal only, not distributed; public release license review mandatory.
- Requested UI brief docs/20-ui-fidelity-brief.md absent from this checkout. Production 1440×900 screenshots required, not mockups. Model/provider and key storage choice requested; no credentials in chat or repository.

## 2026-11-29 · Phase 1 unified foundation · HANDOFF

- Branch `phase1/unified-foundation`, based on `f22c712` (`docs: native usage parity for skills`). First-party implementation only; upstream trees unchanged. Phase 1 in progress, G2 not reached.
- [Shell](../apps/shell/README.md): Next.js 16.3.3 / React 19.2.3, exact lock; direct-origin navigation and health checks, loopback listener, truthful Skills status page. Windows `npm test` 10/10; `npm run build` passed; four actual HTTP smoke requests returned 200. Upstreams were unavailable during smoke, not integrated; test server stopped. Initial local npm install/build inadvertently included optional LGPL Sharp Windows/WASM dependencies, discovered in final lock audit. No distribution; further shell installation/build is gated pending owner license decision ([LICENSES.md](LICENSES.md)).
- [Contracts](../packages/contracts/README.md): typed native invocation, quoted args, flags, completion, help, reserved-command preservation, explicit selection and deterministic lexical suggestions (not semantic classification). Three source-pinned starter UI manifests and schema, no third-party skill execution. 29 Windows tests passed; full JSON Schema validation and real config adapter still needed.
- [Gateway](../services/gateway/README.md): inert source parsing; bounded ZIP inspection; reviewed local ZIP install/update/read/remove; immutable SHA-256 content versions, owner-private registry and workspace enablement; persistent ordered chat binding metadata, per-skill capability consent, settings/rules/defaults, and composition into an approved turn selection plan. No public HTTP, provider call, real chat transcript, external installer, Git fetch, automatic compatibility translation, or sandbox tool execution. Review objects must be produced by a trusted authenticated adapter. Single-process atomic file storage is a local implementation choice, not an upstream data migration; cross-process transactions and runtime permission enforcement still needed. Local Allow is chat-scoped and Always allow workspace-scoped; version/envelope changes require review. Initial ZIP limits documented in gateway code. No real starter or corpus installed/executed.
- Windows: gateway 62 passed, one skipped (symlink creation privilege); contracts 29 passed; shell 10 passed (101 total pass, one skip). `docker compose -f deploy/compose.contract-tests.yaml config --quiet` and `docker compose -f deploy/compose.contract-tests.yaml run --rm --no-deps contract-tests` passed: 92 Python tests, including Windows-skipped symlink test, non-root, read-only, offline test container. This is not the merged deployment or native-usage suite; all 119 corpus usage groups still Untested. Docker responds, but full upstream Docker/baseline runs remain incomplete.
- Next: authenticated gateway/SSO/routing/settings and actual shell UI; verified pinned Git/folder import, full compatibility parsing, runner and real model/session adapters; starter flows and corpus usage test expansion/execution. Keep existing license, upstream patch, migration, video, auto-update/telemetry, OAuth and distribution decisions separate. No G2 or parity row verified by these component results.

## 2026-11-29 · Native usage requirements · HANDOFF

- Owner revision of [SKILLS-HUB.md](SKILLS-HUB.md) verified by SHA-256 `E7530CCC7C7F3FAE9E269739C13123D4951C0028350D32619B9C4BEC004BE1A0`. Matrix now has 102 mandatory rows, including C22–C28 continuous skill chats and C29–C38 native usage; none of the new rows is verified. Network allowed after once-per-skill approval inside the contained runner, not banned. No stubs or scope reductions.
- [SKILLS-NATIVE-USAGE.md](SKILLS-NATIVE-USAGE.md) audits pinned upstream CLI, IM, chat, rules, settings, scheduler, question handling and MCP seams; static evidence only. [SKILLS-USAGE-TESTS.md](SKILLS-USAGE-TESTS.md) covers all 50 pinned skills with 119 first-pass usage groups; all untested. Remaining reference/flag/mode expansion is necessary before freezing the case denominator. Do not claim C38 complete.
- Both upstream tree hashes still match release tags (`958010d07ab7ea47d24fc2378148d519dc29e009`, `b352d0cf5b95242513d2a7acf7f0a323744fdaf3`). No upstream edits or new dependency approvals.
- Owner's latest instruction authorizes reversible Phase 1 implementation, superseding the earlier stop-at-G1 instruction; ADRs remain Proposed where individual decisions are unresolved. No license clearance for book-study, LGPL/AGPL or other flagged packages; no upstream skill-storage patches, large patches, data migrations, provider-account OAuth, third-party bundling, release or merge authorization. Historical handoffs below retain their original context.
- Next: build tested canonical invocation and session contracts, shell/gateway integration and adapters; finish the usage-case extraction and execute the suite as dependencies/permissions allow; record open gates and do not assert full parity at G2 without evidence.

## 2026-11-29 · Phase 0 Skills Hub addition · HANDOFF

- **Branch / requirement checkpoint:** `phase0/upstream-baselines` @ `c504570` (`docs: add Skills Hub requirement`). Owner specification [SKILLS-HUB.md](SKILLS-HUB.md) read in full; C9–C21 added (85 rows total); Skills Hub workstream and untrusted-content/compatibility hard rules recorded. All 13 new parity rows remain not started.
- **Verified:** [SKILLS-CORPUS.md](SKILLS-CORPUS.md) pins 50 real distinct source paths across 14 repositories and reads three starter SKILL.md and license texts. [SKILLS-COMPATIBILITY.md](SKILLS-COMPATIBILITY.md) records native stores and source-backed vendor-tool mapping. [SKILLS-SPIKES.md](SKILLS-SPIKES.md) records real runner HTTP /exec and Chromium results: Node 22.23.5, no external network, read-only skill mount, 176920-byte HTML rendered in sandbox allow-scripts only, opaque origin, blocked parent DOM and fetch. Docker engine responds; C: ~38.8 GiB free and docker system df succeeded, after earlier outage.
- **Boundaries:** stock Compose runner still gated by PyMuPDF and lacks demonstrated per-run isolation; scratch test image used the exact runner server with a pinned Node runtime and 1 GiB physical cap, 4 GiB virtual address-space cap plus inline WebAssembly bounds checks. All 50 full compatibility smoke outcomes are Untested (CLI/frame subtest only). No Hub integration or upstream patches; no new skill enabled in a product.
- **Decisions:** no prior ADR accepted; L6 added to [LICENSES.md](LICENSES.md). Book-study root MIT verified but explicitly ask-first. HTML skill MIT/OFL-1.1, Temml/bundled notices unresolved. No third-party skill contents committed.
- **Post-commit continuation:** Native skill tests in [SKILLS-COMPATIBILITY.md §6](SKILLS-COMPATIBILITY.md#6-post-commit-native-skill-baseline-windows): DeepTutor 39 passed, 2 failed (Windows symlink privilege and missing POSIX `false`), 1 skipped; OpenMAIC 5 files / 80 passed. Both source trees remained pinned and unchanged.
- **Docker recovery verification:** Unmodified OpenMAIC `docker compose build openmaic` exited 0; production image `openmaic-openmaic:latest` ID `sha256:a7a317e547ad9f40b93faee14245de8ab95a0bfea98f4903390eae4ab04f129a`. Standalone container startup with a fresh `postgres:16` container, tmpfs database, private test network, loopback-only published port and synthetic database credentials: PostgreSQL accepted connections, Next.js 16.3.3 ready, generation runner started, `GET /api/health` and `GET /` both HTTP 200; final test exit 0. An initial attempt already passed health but the test harness tried to assign to PowerShell's read-only `$HOME`; renamed the variable and reran the isolated test successfully. Temporary containers and network removed. No provider invocation or full Compose integration claimed. Prior Docker failure is historical; DeepTutor full-profile build and upstream E2E remain pending. Build log: ignored `.phase0-artifacts/openmaic-docker-build-after-recovery.log`.
- **Next three actions:** (1) finish remaining unmodified upstream tests/E2E and DeepTutor full-profile validation when licensing permits; (2) resolve existing L1–L5 and L6 license/approval issues, runner isolation and stock resource limits; (3) review all proposed architecture decisions at G1. No-response default: remain Phase 0, no new integration, no distribution.

## 2026-11-29 · Phase 0 · HANDOFF

- **Branch / source checkpoint:** `phase0/upstream-baselines`; initial squashed-subtree import HEAD `a886deaa84d39a9b56672f9d525ad4f3cc3eb6d6`. The following local documentation checkpoint holds the Phase 0 evidence and Proposed ADRs (inspect `git log -1` for its exact hash). Neither imported upstream tree was intentionally patched or reformatted.
- **State:** Stable-tag imports, source/license inventory, parity expansion, five static and partial runtime spikes, and five proposed ADRs drafted; local source startup and targeted test baselines recorded. Full Compose application baseline and complete e2e/parity evidence are **blocked/incomplete**, with exact failures below.
- **Decisions made:** No architecture ADR accepted and no license exception granted; ADRs [0001](adr/0001-architecture.md), [0002](adr/0002-routing.md), [0003](adr/0003-identity.md), [0004](adr/0004-config-sync.md) and [0005](adr/0005-upstream-upgrades.md) remain **Proposed**.
- **Next three actions after human review:** (1) resolve the license gate for PyMuPDF and mathml2omml, plus version-specific optional packages; (2) repair host Docker storage, repeat the unmodified Compose build/start and baseline suites, capture Playwright UI evidence; (3) decide the ADR topology/auth/config choices and authorize the next phase at G1 if the baseline risks are accepted.
- **Gotchas:** The first `pnpm install` failed in `postinstall` because bare `pnpm` was not on PATH despite `corepack pnpm` working; a disposable Corepack shim fixed it without changing upstream. DeepTutor source `next dev` selected port 3001 when OpenMAIC occupied 3000. `next dev` generated an untracked `web/AGENTS.md`, which is a local runtime artifact and must not be committed as an upstream modification. Docker Desktop's internal content store returned filesystem I/O errors while the host's C: volume reported **0 GiB free**.
- **Open questions / G1:** License dispositions L1–L5 in [LICENSES.md](LICENSES.md), safe full baseline plan after host-storage repair, proposed routing topology (conditional prefixes vs subdomains), identity exchange (native DeepTutor support vs a reviewed minimal patch), model settings source-of-truth and future upstream sync policy. **No-response default:** maintain the pins, keep ADRs Proposed, do not implement integration or deploy/distribute a merged stack.

## Pinned upstream source provenance

| Source | Stable release | Git source commit | Squashed subtree |
| --- | --- | --- | --- |
| DeepTutor | `v1.7.4` | `341af371bf8143b2da3569084edf8e6cb46d7404` | `upstream/deeptutor` |
| OpenMAIC | `v1.5.0` | `98a57ebedc3e311e669de17366adb1c20129b7cc` | `upstream/openmaic` |

GitHub latest-release API and `git ls-remote --tags --refs` were checked on 2026-11-29; OpenMAIC's `v1.5.0-rc.*` tags were superseded by stable `v1.5.0`. Upstream remotes `upstream-deeptutor` and `upstream-openmaic` remain configured. `git ls-tree` confirmed that the two imported subtree object hashes exactly equal `v1.7.4^{tree}` and `v1.5.0^{tree}`; [SPIKES.md](SPIKES.md) quotes the exact hashes and commands.

Source imports committed separately as squashed subtree merges with no new application or gateway implementation. No `upstream/*` source patch was proposed, so `patches/` is not yet needed.

## Windows and Docker environment

| Check | Actual result |
| --- | --- |
| Host | Windows 11 Pro, 24 logical/virtual CPUs reported by Docker, approximately 64 GiB physical RAM; runtime working directory `A:\merge-kit` |
| `git --version` | `git version 2.53.0.windows.2` |
| `node --version` | `v22.20.0` |
| `python --version` | `Python 3.11.5` |
| `corepack pnpm --version` | `10.28.0`, after `corepack prepare pnpm@10.28.0 --activate` |
| Docker | Docker Desktop Linux engine `29.2.1`, engine memory allocation `32388554752` bytes (~30.16 GiB) |
| ffmpeg | Present via Windows WinGet install |
| `docker compose ... config --quiet` | Exit 0 for **both** upstream Compose manifests |
| Disk / Docker storage | Host `C:` free **0 GiB** and Docker containerd/BuildKit file I/O errors. `A:` had approximately 320 GiB free at the investigation point; Docker state was not pruned/reset |

**Source startup smoke (no provider keys configured):** OpenMAIC `pnpm dev` → Next `Ready in 3.7s` at `http://localhost:3000`, with PostgreSQL 16 development container healthy. DeepTutor Next `npm run dev` → Next `Ready in 3.7s` at `http://localhost:3001`; the pinned API started with its **core + server + calendar + permitted reading dependencies** in a Python 3.11 venv and logged `Application startup complete` and Uvicorn on port 8001. No model was configured, so DeepTutor warned `No active LLM model is configured`; LLM-dependent tutoring was not exercised.

```text
GET http://127.0.0.1:3000/                    HTTP 200
GET http://127.0.0.1:3000/api/health          HTTP 200
GET http://127.0.0.1:3000/api/model-config    HTTP 200
GET http://127.0.0.1:3001/chat                HTTP 200
GET http://127.0.0.1:8001/health/live         HTTP 200
GET http://127.0.0.1:8001/health/ready        HTTP 200
GET http://127.0.0.1:8001/api/auth/status     HTTP 200
GET http://127.0.0.1:8001/api/settings/catalog HTTP 200
GET http://127.0.0.1:3001/tutor/chat          HTTP 404
GET http://127.0.0.1:3000/classroom/          HTTP 308 -> 404 after redirect
```

The successful HTTP responses verify **local process startup and named read endpoints**, not generated-classroom quality, learner identity, model invocation, streaming or merged routing. The 404s demonstrate that guessed path prefixes are not wired into the unmodified apps. More details and resource samples are in [SPIKES.md](SPIKES.md).

**Docker results:** `docker compose -p openmaic-dev-db -f docker-compose.db.yml up -d --wait postgres` returned exit 0 and `openmaic-dev-db-postgres-1 Healthy`; idle memory snapshot `43.09MiB / 30.16GiB`. `docker compose build openmaic` returned **exit 1**. Pinned Next production build reported `Compiled successfully in 47s` and then failed to write `/app/.next/cache/.tsbuildinfo` (`TS5033: ... EIO: i/o error`); BuildKit also failed committing `/var/lib/docker/buildkit/containerd-overlayfs/metadata_v2.db` with `input/output error`. A later read-only `docker system df` failed to read a containerd blob with `input/output error`. **This is a confirmed Docker storage failure**, not evidence of a TypeScript source type error. After an attempted graceful PostgreSQL stop hung, a final `docker ps -a --filter name=openmaic-dev-db-postgres-1` failed with **`Error response from daemon: Docker Desktop is unable to start`**. The test container's final state could not be confirmed; do not assume it stopped. Preserve its volume during repair. No OpenMAIC full application image/container passed a production startup test. DeepTutor's normal full requirements/Docker profile was deliberately **not** installed/built: it requires PyMuPDF under AGPLv3 or a commercial license (approval pending).

## Test baselines — actual executions

| Upstream and command | Actual outcome | Interpretation |
| --- | --- | --- |
| DeepTutor web `npm ci --legacy-peer-deps` | Exit **0**; 993 npm packages installed, 994 audited | npm reported **30** inherited vulnerability findings (5 low, 17 moderate, 8 high); no upstream lockfile changes made |
| DeepTutor web `npm run test:node` | Exit **0**; **1,407 passed** | Node unit/contract baseline green |
| DeepTutor web `npm run test:unit` | Exit **0**; **262 files / 1,464 tests passed** | Vitest baseline green |
| DeepTutor Python `python -m pytest -q tests/cli/test_config_cli.py tests/core/test_config_manager.py` | Exit **0**; **8 passed in 1.19s** | Small core/config-only Python sample |
| DeepTutor Python `python -m pytest -q --maxfail=1` | Exit **1**, stopped at collection | First attempt lacked Pillow; after installing declared non-AGPL parser prerequisites it next stopped at `ModuleNotFoundError: slackify_markdown` in `tests/services/partners/test_channel_setup_status.py` (7 skipped, 2 warnings, 1 error in 18.17s). **Full Python test baseline incomplete** because full requirement profile is gated by the AGPL/commercial PyMuPDF decision |
| OpenMAIC `pnpm install --frozen-lockfile` | Exit **0** after putting the Corepack shim on PATH; 2,557 packages, postinstall package builds | Initially failed on Windows bare-`pnpm` postinstall lookup, corrected in local PATH; no upstream code fix |
| OpenMAIC `pnpm test` | Exit **1**, **1,247 files passed / 18 failed / 46 skipped**; **16,347 tests passed / 39 failed / 922 skipped**; **2 unhandled errors**; 270.88s | Unmodified Windows source baseline **not green**. Includes timeout-sensitive file scanners, a Bash CI shell-contract failure on Windows, and independent web-fetch `FetchUrlError` initialization errors; investigate failures before treating as regressions |
| OpenMAIC `pnpm exec vitest run tests/server/url-guard-unconditional-invariant.test.ts tests/lib/whiteboard/legacy-import.test.ts --no-file-parallelism --maxWorkers=1` | Exit **0**; **2 files / 17 tests passed** in 2.62s | Both failed source scanners from the broad run passed with one worker; supports contention/timeouts for **those two only**, does not clear 37 other failed tests |
| DeepTutor `npx playwright test tests/e2e/modules.audit.ts --project=ui-audit --workers=1` | Exit **1**, 2 browser launches failed before assertions | Installed Playwright expects `chromium_headless_shell-1200`; that browser binary is absent. Avoided downloading a new browser while C: had no free space |
| OpenMAIC `pnpm exec playwright test e2e/tests/home-library-skeleton.spec.ts --workers=1` | First attempt exit **1** at dev-server startup | Playwright config starts a separate Next dev server on 3002 while an existing `pnpm dev` held the same workspace's `.next/dev/lock` at port 3000 |
| OpenMAIC same Playwright file, rerun after stopping existing dev server | Exit **1**; **5 browser launches failed**, no assertions executed | Installed Playwright requires `chromium_headless_shell-1228`; it is absent. The machine has other Chromium revisions (1243, 1255). No new browser was installed while C: had no free space |

Raw local logs were saved under ignored `.phase0-artifacts/` to avoid committing giant logs with duplicate test output; this page records the actual outcome and counts so the repository remains a durable handoff. The E2E failures are **environment/setup failures before browser test assertions**; no UI E2E test passed. No successful image generation, classroom generation, heavy RAG, account provider login or cross-product request is claimed.

## Inventory, licenses, parity and spikes

- [INVENTORY.md](INVENTORY.md) maps both projects' modules, API/routes, data stores, authentication, configuration, extension points, runtime topology and known blockers at their pinned tags.
- [LICENSES.md](LICENSES.md) and [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md) preserve notices and identify legal review needs. The separate LGPL-3.0-or-later `mathml2omml` package is in the normal OpenMAIC package build; DeepTutor's **full** profile declares **AGPL/commercial PyMuPDF**; the exact rights for optional LiteParse, model weights, fonts, cloud parsers and redistribution remain unverified. No merged redistributable image may be approved from this preliminary analysis.
- [PARITY-MATRIX.md](PARITY-MATRIX.md) originally expanded the seed 48 rows to 72; the owner-added Skills Hub extends it to **85** (DeepTutor A1–A37, OpenMAIC B1–B27, integration C1–C21). **All 85 remain `not started`** in the matrix because full feature and merged-build parity evidence is absent. Source smoke tests do not automatically promote rows.
- [SPIKES.md](SPIKES.md) reports all five source-backed probes plus the actual HTTP prefix failures, native auth/config reads, partial resource observations, Docker failure and two successful **same-tag no-op** subtree pull rehearsals. **A newer-tag conflict rehearsal has not run**, because these are currently the newest stable release tags.
- [ADR proposals](adr/) cover architecture (0001), routing (0002), identity (0003), configuration (0004) and upstream upgrades (0005). Each is **Proposed**, conditional on G1 acceptance, and does not authorize Phase 1 code.
- Local `.agents/skills/lyceum-session-start` and `.agents/skills/lyceum-handoff` now supply merge-kit-adapted session workflow instructions. They were initially missing despite the root AGENTS.md reference.

## G1 human decision points and recommendation

1. **Architecture/routing/identity/config/upgrades:** accept the *five Proposed ADRs as a design direction* subject to additional runtime validations and any separately approved upstream patch. The recommended topology preserves both runtimes and subtrees, experiments with same-origin prefixes only if validated, defaults to subdomains while they are unproven, uses a gateway identity source with safe per-upstream verification, canonical provider config projections, and sequential pinned subtree updates. **No-response default:** all ADRs remain Proposed and no Phase 1 implementation starts.
2. **L1 — OpenMAIC LGPL equation converter:** retain unmodified as a separately replaceable package with full required notices/source/relink rights, or obtain counsel approval for the actual Next bundle/distribution, or select a separately licensed parity-preserving implementation. **Recommendation:** separate package and distribution model vetted against actual build artifacts. **Default:** no merged redistribution pending clearance.
3. **L2 — DeepTutor PyMuPDF full profile:** obtain commercial PyMuPDF licensing, approve an AGPL-compatible deployment/distribution route, or approve a separately licensed parity-preserving parser alternative through a future ADR. **Recommendation for a proprietary product:** commercial license; retain upstream parsing source meanwhile. **Default:** no full-profile install/merged image release until decision.
4. **L3–L5 — Optional unknowns and release assets:** require version-specific licenses for LiteParse/MinerU/other parsers, model weights, fonts/logos and transitive dependencies, plus an artifact-specific dependency SBOM; details in [LICENSES.md](LICENSES.md). **Default:** no new restricted/unknown integrations or public release.
5. **Runtime gate:** Docker recovered; OpenMAIC unmodified production build and isolated startup HTTP smoke passed (see latest handoff). Complete DeepTutor full-profile build when permitted and upstream E2E/baseline validation. Accept explicit known upstream Windows baseline failures only with a human-recorded disposition. **Recommendation/default:** keep G1 pending while the full Docker and test baseline is not green or formally waived.
6. **L6 — Skills Hub:** decide book-study MIT license acceptance, resolve Temml/other bundled notices and incomplete corpus licenses before install/enablement or redistribution; require a reviewed isolated runner design, no-network/default permission controls and stock runtime verification. **Default:** no Phase 1 or third-party skill bundling until approved.

**Phase boundary:** No `apps/shell`, `services/gateway`, `packages/contracts`, `deploy/` integration code, upstream patches, provider-account OAuth changes or public release were created in this session.
