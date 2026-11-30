# MERGE-PROGRAM: DeepTutor + OpenMAIC in one place

Goal: one product that does everything both upstreams do (see `PARITY-MATRIX.md`), built so it can keep absorbing upstream improvements. Product name: Camus Station (ADR 0012); upstream names remain attribution and technical identifiers.

## 1. Facts about the two upstreams (verify at pinned tags in Phase 0)

| | DeepTutor | OpenMAIC |
|---|---|---|
| Repo | HKUDS/DeepTutor | THU-MAIC/OpenMAIC |
| License | Apache-2.0 | MIT (root); `packages/mathml2omml` is LGPL-3.0-or-later; `pptxgenjs` MIT |
| Backend | Python 3.11 to 3.14, FastAPI, `deeptutor` package and CLI | Next.js API routes (TypeScript), long-running Node server |
| Frontend | Next.js 16, React 19 (`web/`) | Next.js 16, React 19, Tailwind 4 |
| Data | File/SQLite tree under `data/` (optional PocketBase) | PostgreSQL 16 required; optional S3 for media |
| Config | `data/user/settings/*.json` (Settings UI/CLI) | `openmaic.yml` + `.env.local` |
| Run | `deeptutor start`, Docker image `ghcr.io/hkuds/deeptutor`, ports 3782 (web) / 8001 (API) | `pnpm dev`, `docker compose up`, port 3000; `pnpm db:up` for Postgres |
| Auth | Optional multi-user, admin, grants, learner/guardian | Owner modes: single user, shared (ACCESS_CODE), anonymous, custom (documented signed-JWT gateway recipe) |
| Release pace | Weekly (v1.6.15 at last check) | Frequent (v1.4.2 stable, v1.5.0-rc.1 at last check) |
| Own agent rules | `AGENTS.md`, `SKILL.md` | `AGENTS.md`, `skills/openmaic/` |

Overlaps needing one source of truth: provider/model config, identity, knowledge base, memory/learner data, quizzes/question banks, i18n, theme, skill library and workspace enablement.

## 2. Architecture decision (proposed; confirm at G1)

```
                          Browser
                             |
                    Reverse proxy (Caddy/Traefik)  <- single origin, single TLS
        +--------------------+---------------------+
        |                    |                     |
  apps/shell (Next.js)   /tutor/*              /classroom/*
  unified home, nav,     DeepTutor web         OpenMAIC app
  unified settings,      + FastAPI backend     + Postgres (+ render-service)
  account menu
        |
  services/gateway: sessions/SSO (signed JWT), settings sync (generates both configs),
                    event bridge (learning events, materials), health/status
```

- **Shell** is the only thing we write from scratch for UI: navigation, home, unified Settings, account. It presents both products as sections of one app. Both upstream UIs stay intact initially, reached via path-based routing on one origin (or subdomains with a shared parent-domain cookie if `basePath` is not workable; decided by the Phase 0 spike).
- **Gateway** owns identity and configuration. It issues the signed JWT OpenMAIC's documented gateway recipe accepts, and bridges DeepTutor's auth (via its supported config or a minimal patch). It generates `openmaic.yml` and DeepTutor model settings from one unified provider/model configuration.
- **Event bridge** carries cross-product data through a small versioned contract in `packages/contracts`: materials (DeepTutor KB/Reading sources to OpenMAIC session materials), classroom artifacts, and learning events (quiz attempts, completion) into DeepTutor Memory/Mastery.
- **Deployment**: one `deploy/compose.yaml` runs proxy, shell, gateway, DeepTutor, OpenMAIC, PostgreSQL, and optional render-service, sandbox runner, and local model services.

Rejected alternatives: (a) rewriting one in the other's language (huge, permanently divergent from upstream); (b) a single merged Next.js app absorbing OpenMAIC routes into DeepTutor's frontend (possible later for the UI, but only after parity and contracts are stable); (c) iframe-only embedding (breaks deep links, auth, and accessibility).

## 3. Phases

### Phase 0: Fork, baseline, inventory, spikes (then gate G1)
1. Create the new repo (not the Lyceum repo). Fork or subtree both upstreams at the latest stable release tags (record exact tags and commit hashes; note whether OpenMAIC's 1.5.0-rc is excluded). Keep upstream remotes.
2. Run each upstream **unmodified** locally (Windows + Docker). Record versions, ports, resource usage, and baseline test results (their unit/e2e suites).
3. Read both repos' docs, AGENTS.md, LICENSE and THIRD_PARTY_NOTICES, package manifests, route tables, and data layouts. Produce `docs/INVENTORY.md`: modules, APIs, data stores, config files, auth flows, extension points, known issues.
4. Re-verify and complete `PARITY-MATRIX.md` against the pinned tags.
5. **License report** `docs/LICENSES.md`: every component and optional integration with license and constraints (explicitly check optional parsers/engines and LGPL packages). Flag anything that needs a human decision.
6. **Spikes** (each ends with a written result): (a) can each app run behind one origin under a path prefix (`basePath`, middleware, websockets/SSE, cookies)? (b) can DeepTutor accept an external signed identity, or what minimal patch is needed? (c) can both configs be generated from one source (DeepTutor settings API/CLI, `openmaic.yml`)? (d) resource footprint of the full stack on a developer machine; (e) upstream sync dry run (simulate pulling a newer tag).
7. Write ADRs: architecture, routing, identity, config sync, upgrade strategy. **Stop at G1.**

### Phase 1: Unified shell and single deployment (then gate G2)

Current owner updates: ADR 0011 sets the functional work order; ADR 0012 selects Camus Station and direct personal workspace access, with optional AI connections in Settings; ADR 0014 selects full native DeepTutor chat as the single ordinary/skill conversation interface, with per-conversation skill bindings and all native functionality retained. See [current roadmap audit](ROADMAP-REVIEW-2026-11-30.md) for evidence and unfinished work. The following dated sequence is retained as historical requirements; no remaining requirement is dropped.

- Owner-directed order (2026-11-30, supersedes previous sequencing; ADR 0007): (1) record UI/ChatGPT/desktop requirements and assets; (2) rebuild Home plus theming/embedding spike, production 1440x900 screenshot and rubric, stop for owner visual approval; (3) FastAPI+Caddy migration if needed (already implemented, verify); (4) official Continue with ChatGPT and internal provider bridge, mock tests, owner real login; (5) skin tutoring/classroom under the shared chrome, side-by-side production evidence and owner approval; (6) real streamed persistent Socratic skill chat through the bridge plus local Ollama 7-8B acceptance; (7) Hub UI; (8) separate contained skill runner, compatibility and native usage on all surfaces; (9) remaining native pages, appearance/shortcuts/palette/centralized settings, corpus and every parity row, security/license/final verification. All new visual screens require approval before proceeding. UI-STANDARD.md, DESKTOP-EXPERIENCE.md and CHATGPT-LOGIN.md are binding. C39-C54 extend scope; no previous row is removed.
- Repo structure, CI, compose stack, reverse proxy, shell app, gateway skeleton.
- SSO: sign in once, both products recognize the user (C2). Shared theme/language preference (C7).
- Unified home and navigation to every DeepTutor and OpenMAIC surface (C1). No dead links.
- Unified Settings v1: one provider/model form generating both configs (C3), including local providers.
- Owner clarification (ADR 0013): Phase 1 must present one coherent Settings/navigation experience covering both engines, with every advanced control retained, native edits/drafts/save behavior preserved and actual readback/reload evidence. Separate Camus/Tutor/Classroom Settings layouts are incomplete integration. Full canonical mapping and cross-feature workflows remain mandatory; Phase 3 is not permission to leave the user-facing application fragmented.
- Acceptance: from a clean clone, one command starts everything; all parity rows `baseline works` through the shell; both upstream test suites still pass; screenshots captured.

### Phase 2: Cross-feature bridges
- C4 shared materials library: files/KBs in DeepTutor selectable as OpenMAIC materials, and generated classrooms/artifacts discoverable from DeepTutor.
- C5 "Teach as a classroom" capability inside DeepTutor chat/Reading/Book that calls OpenMAIC generation and opens the result.
- C6 learning events: classroom quiz/PBL results recorded into DeepTutor Memory and Mastery Path.
- Acceptance: contract tests for each bridge; an end-to-end scenario per bridge; no upstream feature regressed.

### Phase 3: Consolidation
- Remove duplicated UX where safe: one Settings, one account system, one materials/KB UI, one i18n source, one theme/design system (apply the glass design language from the Lyceum project here, if desired).
- Decide per overlap (knowledge base, question bank, memory) which system is the source of truth; migrate the other to be a client. Each decision is an ADR with a migration and rollback plan.
- Acceptance: parity matrix unchanged (all rows still verified); fewer duplicated surfaces; documented data migration.

### Phase 4: Hardening and release readiness
- Security review (SSRF, sandbox boundaries, auth, secrets, CSP), dependency and advisory audit for both stacks, license review, backup/restore, observability, load check, upgrade runbook, docs.

### Phase 5: Full parity verification
- Walk every parity row in the merged build; automate what can be automated (Playwright flows, API contract tests); attach evidence. Publish the final matrix.

### Skills Hub workstream (owner requirement; C9–C38)

[SKILLS-HUB.md](SKILLS-HUB.md) is the governing specification. Skills must be easy to discover, install and run without a terminal, config files or memorized commands, AND every documented native mode must work (§2d). The Hub, forms and persistent skill chats (§3b) are additional paths, not replacements. The canonical skills service belongs in the gateway; existing upstream skills must remain available through adapters. Pin archive installs and treat skill content as untrusted. Network and permitted workspace access are allowed after once-per-skill approval (trusted pack/source pre-approved; Trust all skills setting); scans inform rather than block, secrets remain unreachable, and commands run inside a contained non-root runner with container memory/time/process limits. All rows must be fully implemented and verified, not stubbed or deferred without written owner approval; phases order the work.

- **Phase 0 (before G1):** Read the three real reference skills' `SKILL.md` files and LICENSEs; investigate how DeepTutor stores and loads skills and how OpenMAIC stores user skills; run `am.mjs` in the skill runner with Node >= 20 and render its output in a sandboxed frame (offline spike remains evidence, not a network ban); check book-study's license; inventory Claude Code skills/plugins, Codex skills and Cursor rules from official documentation and draft the tool-name mapping table; assemble the first corpus of 50 real skills; extract every documented usage from the three starters and pinned corpus README/SKILL.md examples into the usage-test list. Record source pins, expected behavior, actual results and blockers. No Hub implementation in this research step.
- **Phase 1:** Native usage v1 (command parser with arguments/flags, natural-language activation, plain-chat mode, rules screen, config commands), skill chats v1 (start from Hub and composer, keep-active, skill bar, persistence), Skills Hub v1 (browse, marketplace search, install from URL/zip, enable per workspace, launcher forms, chat palette), universal compatibility layer v1 (SKILL.md, tool mapping, commands, variables), and the three starters working. Start corpus smoke and documented-usage testing. Typed commands and forms invoke the same validated operations across chat, IM and CLI; preserve session/workspace permissions.
- **Phase 2:** Compatibility layer v2 (plugins, subagents, MCP, hooks policy, rule import), skill builder, versioning, skill-specific views (skill map, page viewer and library, reading dashboard), bridges to Memory/Practice, run history, unified library across both runtimes; corpus at 90% or more Full/Adapted. Complete other-agent sync, recurring commands/notifications, classroom/IM question and skill bindings, native CLI/API/MCP, skill chat continuity and remaining usage modes according to §§2c–2d, 3b and 7.
- **Phase 3+:** Polish, safety review, update flow, more starter skills, design-language pass.

The spec's acceptance criteria apply in addition to the existing gates: three clicks or fewer from Hub to first result for each starter; offline capability except model calls plus approved-network operation; hostile-skill isolation tests; removal preserving user outputs; Windows and Compose runs; every C9–C38 row fully verified; 50+ installed and smoke-tested skills with >=90% Full/Adapted; >=90% of all documented usages passing and 100% for the three starters in a committed report; a Claude Code plugin with commands and a subagent runs without manual editing; persistent skill chats survive a full day, restart, compaction and model switch with at most one permission prompt and no jargon; one-click sync to Claude Code and Codex works unchanged. No phase ordering constitutes scope removal. Book-study license, network/exec outside sandbox, auto-update/telemetry, third-party bundling, video export and upstream skill-storage patches require approval per §9.

## 4. Local environment prerequisites (Windows)
Docker Desktop (with WSL2), Git, Node >= 22.19, pnpm >= 10, Python 3.11 to 3.14 (3.11 recommended by DeepTutor docs for conda/venv), ffmpeg on PATH (OpenMAIC local audio/video extraction and some DeepTutor speech paths), enough RAM for Postgres + two Node servers + Python backend (plan for 16 GB or more; more if running local models or heavy RAG engines).

## 5. Ask-first list (human decides)
License questions; removing/disabling any upstream feature; larger upstream patches; data format changes; account-based provider access beyond the authorized official flow in CHATGPT-LOGIN.md (see ADR 0007); choosing which system owns knowledge bases/memory in Phase 3; naming/branding; any public release or hosting for other users.

## 6. Risks
| Risk | Mitigation |
|---|---|
| Upstreams move weekly; patches rot | Thin layer, minimal patches recorded in `patches/`, scheduled upstream sync with regression suite, offer patches upstream |
| Two runtimes and two data stores increase ops complexity | Single compose stack, health dashboard in the shell, documented backup/restore |
| `basePath`/SSO not supported cleanly | Phase 0 spikes; fall back to subdomains + shared-domain cookie, then to a minimal documented patch |
| Security debt inherited from upstream | Track advisories for both; pin and update Next.js; run audits in CI; keep upstream sandboxes intact |
| License surprises in optional integrations | Phase 0 license report; ask-first rule; keep optional pieces opt-in |
| Resource footprint on dev machines | Measure in spike; profiles in compose to enable heavy parts only when needed |
| Feature drift: "everything" is a moving target | Pin tags; matrix is versioned; new upstream features enter the matrix only at planned syncs |
| Config divergence between the two systems | Generate, never hand-edit; contract tests that compare effective config |

## 7. Upstream sync procedure
1. Subscribe to releases and security advisories of both repos.
2. On a schedule (and immediately for security fixes): create `sync/<upstream>-<tag>`, pull the new tag, rebase or reapply `patches/`, run the upstream suites plus our contract/e2e tests and the parity checks, update the matrix and `THIRD_PARTY_LICENSES.md`, record in `docs/STATUS.md`.
3. If a patch no longer applies, prefer removing it by using a new upstream extension point; otherwise ask first.

## 8. Reporting
Each phase ends with: what was done, real command outputs, screenshots, updated matrix rows with evidence, patches added, open questions. Keep `docs/STATUS.md` truthful.

## Current cohesion priority (owner 2026-11-30)

Use [PROJECT-MAP.md](PROJECT-MAP.md) for canonical concern ownership and the current work order. [ADR 0008](adr/0008-shared-desktop-integration-priority.md) prioritizes responsive shared chrome/appearance inside both native apps before official account access; it drops no requirement. Preserve pinned engines and small recorded hooks instead of reorganizing upstream source. All 118 parity rows, centralized settings, custom appearance and complete native feature acceptance remain mandatory. Production visual review precedes the next new screen.
