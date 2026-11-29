# Phase 0 upstream inventory

Inspected 2026-11-29 against **unchanged, squashed Git subtrees**. This is a source inventory, not a claim that all features operate on this machine. See [STATUS](STATUS.md) for runtime results, [PARITY-MATRIX](PARITY-MATRIX.md) for individual surfaces, [LICENSES](LICENSES.md) for components with separate terms, and [SPIKES](SPIKES.md) for architecture probes.

| Upstream | Git remote | Stable release and source commit | Integration location |
| --- | --- | --- | --- |
| DeepTutor | https://github.com/HKUDS/DeepTutor.git | `v1.7.4` · `341af371bf8143b2da3569084edf8e6cb46d7404` | `upstream/deeptutor/` |
| OpenMAIC | https://github.com/THU-MAIC/OpenMAIC.git | `v1.5.0` · `98a57ebedc3e311e669de17366adb1c20129b7cc` | `upstream/openmaic/` |

Releases verified through GitHub's latest-release API and `git ls-remote --tags`. The seed program's DeepTutor v1.6.15 / OpenMAIC v1.4.2 estimates are outdated. OpenMAIC v1.5.0-rc.1 through rc.3 are excluded in favor of v1.5.0.

## DeepTutor: modules, entry points and data

### Runtime and capability layout

- Python 3.11 backend and CLI: `deeptutor_cli/main.py` (Typer), `deeptutor/api/main.py` (FastAPI), `deeptutor/api/routers/unified_ws.py` (streaming WebSocket), and `deeptutor/app/` (durable SDK/application service).
- The `TurnApplicationService` persists and replays turns into `TurnEngine` / `ChatOrchestrator`; tools and multi-stage capabilities are registered separately. See `upstream/deeptutor/AGENTS.md` and `deeptutor/runtime/`, `agents/`, `tools/`, `capabilities/`, `core/`.
- User-toggleable tools: brainstorm, web/paper/Zotero search, reason, GeoGebra analysis, imagegen, videogen. Contextual tools cover RAG/knowledge, memory, exec and sandbox, notebooks/questions, skills and deferred tools, workspace and subagents. Manifest list: `deeptutor/tools/builtin/__init__.py`.
- Core capabilities include chat, ask_questions, deep_question, deep_research, deep_solve, visualize, mastery_path, immersive_reading, math_animator and video_lesson. These are a mix of full, optional, gated and provider-dependent behavior.
- Teaching and content modules in `deeptutor/`: `knowledge/`, `learning/`, `reading/`, `book/`, `co_writer/`, `video_learning/`, `notes/`, `partners/`, `multi_user/`, `skills/`, `plugins/`. The v1.7 module catalog and manifests are in `deeptutor/modules/`; source dependency groups are generated into `requirements/{core,full,modules/*}.txt`.
- The `web/` folder is a separate Next.js 16 / React 19 frontend with a package-lock, API proxy in `web/proxy.ts`, route definitions under `web/app/`, and its own Node/Vitest/Playwright suites. `apps/desktop/` contains Windows/macOS desktop distribution; `deeptutor_web/` holds the Python distribution packaging for the web app.
- Noteworthy surfaces beyond the original seed: Calendar/ICS/scheduled actions (`api/routers/calendar.py`), learning journal (`learning_journal.py`), video learning (`video_learning.py`), math animator, video lesson, module/plugin control plane and desktop. The parity matrix tracks these separately.

### API and extension seams

- 50 Python files under `deeptutor/api/routers` (includes helpers and `__init__.py`): domains include auth, sessions/chat, books, reading/media, knowledge, notebook, quiz, mastery, calendar, task board, model settings, partner integrations, skills, plugins, modules, workspace, memory, admin and voice. Route registration, startup and health: `deeptutor/api/main.py`; `GET /health/live` and `/health/ready` are defined here.
- WebSocket turn transport: `deeptutor/api/routers/unified_ws.py` at `/ws`. Browser access goes through configured API base URL; the frontend has a Next proxy (`web/proxy.ts`), server-client model settings and public env injection (`web/next.config.js`).
- Integrations: built-in tool/capability registries, skills, MCP, CLI apps, external agent backends, knowledge engines and parsing adapters. Extension manifests and module availability live in `deeptutor/modules/manifests/`; not every optional integration ships ready on Windows.
- CLI exposes initialization, server/start, module/plugin management, agent run/chat, knowledge, memory and diagnostics; `upstream/deeptutor/AGENTS.md` lists the supported commands. Machine protocol includes JSON/NDJSON in addition to the interactive CLI.

### State and identity

- By default settings live under **`data/user/settings/*.json`**, including `system.json`, `auth.json`, `integrations.json`, model catalog and parsing settings. The actual paths resolve via `deeptutor/services/path_service.py`; read/normalize/write via `deeptutor/services/config/runtime_settings.py` and `deeptutor/services/config/model_catalog.py`. Project-root `.env` is not DeepTutor's authoritative runtime settings surface.
- Content and state live below `data/` (file/SQLite layouts); admin data below `data/user`, per-user data below `data/users`, auth/grants and audit below `data/system`, partner state below `data/partners`. Optional PocketBase persists account/media data, Redis coordinates durable runtime streams in the compose profile. See `docker-compose.yml`, `deeptutor/multi_user/paths.py`, `deeptutor/runtime/coordination/`.
- Auth is optional (`auth.json: enabled=false`). FastAPI issues/validates its own session token with cookie `dt_token`; `deeptutor/api/routers/auth.py` and `deeptutor/services/auth.py` implement local login, devices, multi-user roles, learner/guardian and handoff. No documented external JWT verifier equivalent to OpenMAIC's owner hook was found at this pin; adapter feasibility is a Phase 0 spike. Codex account OAuth is experimental and is not to be extended or activated without a separate approval.
- Runtime ports default to frontend **3782** and API **8001**. `deeptutor start` manages both; `deeptutor serve` runs only API. `docker-compose.yml` additionally runs Redis, optional PocketBase, and a restricted `sandbox-runner` on internal port 8900; the runner has no Docker socket or access to system secrets.

## OpenMAIC: modules, entry points and data

### Runtime and classroom surfaces

- Node >=22.19, pnpm 10.28.0 (exact pin in root `package.json`), Next.js 16 / React 19 app plus API routes; Node server process and PostgreSQL 16 required. `app/` includes classic home, classroom, evaluation, workbench, project workspace and PBL v3. The *new* v1.5.0 workbench is **off by default** (`NEXT_PUBLIC_WORKBENCH_ENABLED` and `OPENMAIC_AGENT_RUNTIME_ENABLED` are separate build/runtime toggles).
- The `lib/` tree contains orchestration, AI/provider dispatch, persistent agent sessions, generation, media parsing, whiteboard, interactive content, TTS/audio, knowledge/materials, sandbox, quiz and PBL. There are 111 `app/api/**/route.ts` files at the pin. Packages under `packages/@openmaic/` include `dsl`, `geometry`, `generation`, `storage`, `importer`, `renderer`, and `editor`; `packages/docs/` is separately published documentation. `render-service/` provides optional MP4/Chromium/ffmpeg export.
- Route domains: `/api/generate-classroom`, `/api/generation-runs` with events/outline confirmation, `/api/stages` and `/api/folders` for course library, `/api/persistence` for embedded document/asset/runtime storage, `/api/agent` for workbench, `/api/materials`, `/api/skills`, `/api/pbl/v2` and `/api/pbl/v3`, `/api/sandbox`, `/api/export-video`, `/api/model-config`, `/api/identity`, `/api/access-code`, media and health endpoints. Source: `app/api/` and `lib/server/`.
- Skills and third-party harness integration: `skills/openmaic/` and `skills/agent-runtime/`. Classroom player supports slideshow/whiteboard, quiz, media narration, interactive HTML, project-based learning, editor, export (PPTX, offline HTML, ZIP, optional MP4), import and guided discussions. Generator and persistence use SSE for progress and events.

### State, configuration and identity

- `DATABASE_URL` is mandatory for the Node server. The Compose service starts PostgreSQL 16; `pnpm db:up` uses a separate `docker-compose.db.yml` development database bound to loopback. Persistent tables/documents and API contracts are in `packages/@openmaic/storage/` and `lib/persistence/`; uploaded assets can use a disk/data directory and optional S3. `data/instance-secret.key` protects saved provider keys (must be backed up with DB).
- Config has three sources (`packages/docs/content/docs/configuration.mdx`): operator `openmaic.yml` (server defaults/slots/locks, read at startup), `.env.local` (secrets, instance and owner flags, read at startup), and users' live per-owner model settings in PostgreSQL. `OPENMAIC_CONFIG` selects an alternate operator YAML path. Provider secrets in YAML refer to `${ENV_VAR}`, not literal secrets. Missing YAML is supported; malformed YAML and missing required env variables stop startup.
- Owner identity under `lib/server/identity/`: anonymous HttpOnly cookie per browser by default, single-owner default in Compose, shared team with `ACCESS_CODE`, or a host-supplied ordered credential verifier registered with `configureOwnerAuthentication()` in `instrumentation.ts`. Its result is an owner id/principal with roles. Once an explicit credential fails, fallback is forbidden. `packages/docs/content/docs/hosting.mdx` documents the owner-hook contract and claim/migration behavior.
- Compose publishes the app to **127.0.0.1:3000**, Postgres only on the Docker network, render service opt-in. `ALLOWED_FRAME_ANCESTORS`, `NEXT_PUBLIC_*` build variables, host and cookie settings require review before routing on a common origin. The current `next.config.ts` has no configured `basePath`.

## Combined constraints and baseline questions

1. **Same-origin routing**: neither pinned Next config currently sets a `basePath`. Both emit root-relative client and API paths; DeepTutor also has a browser-configured API origin and WebSocket. Test path-prefix behavior before committing to `/tutor/*` and `/classroom/*`; subdomains are the safe fallback until verified.
2. **One sign-in**: OpenMAIC offers an explicit host auth-method hook. DeepTutor has an existing local-token and session handoff scheme and no confirmed generic external token hook. Do not impersonate either cookie or change identity formats until an ADR and tests establish a safe bridge.
3. **One provider settings model**: DeepTutor persisted JSON + API/CLI and OpenMAIC server YAML + per-owner settings represent different lifetimes and capabilities. An adapter must map the subset exactly, preserve all existing slots/overrides, keep secrets out of generated files and handle restart-required changes.
4. **One materials/memory library**: paths and ownership differ; a future contract must use supported APIs, verify owner permissions and maintain provenance. OpenMAIC's legacy browser import/owner claim can be one-way; do not trigger it experimentally.
5. **License constraints**: repository roots differ (Apache-2.0 vs MIT); OpenMAIC ships a separate LGPL math converter, and DeepTutor's full Python parsing requirements include AGPL PyMuPDF. See `docs/LICENSES.md` before enabling optional/full profiles.
6. **Security concerns**: preserve strict URL fetch guards, Next.js/React security updates, OpenMAIC sandbox and iframe CSP, DeepTutor executor sidecar isolation, API cookie security, and owner-scoped persistence; do not log model keys or learner data.

## Baseline suites and source runbooks

- DeepTutor `upstream/deeptutor/AGENTS.md`: `python -m pip install -r requirements/full.txt`, `pip install -e . --no-deps`, `deeptutor start`, `pytest` (test configuration under `pyproject.toml`). Frontend `web/package.json`: `npm ci --legacy-peer-deps`, `npm run test:node`, `npm run test:unit`, `npm run test:e2e:critical`, `npm run check:fast`.
- OpenMAIC `upstream/openmaic/README.md`, `package.json`: `pnpm install --frozen-lockfile`, `pnpm db:up`, `pnpm dev`, `pnpm test`, `pnpm test:e2e`, `pnpm check`, `docker compose up --build`. Requires `.env.local` or an alternative `DATABASE_URL`; no provider key needed for UI/health smoke tests.
- Tests which require a model account, cloud parsing, GPU/desktop or optional local service are not validated by source presence alone. Each matrix row remains unverified until a feature-specific run and evidence.
