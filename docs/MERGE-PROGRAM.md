# MERGE-PROGRAM: DeepTutor + OpenMAIC in one place

**26 December 2026** · [Research](adr/0102-research-interface.md) is the owner's requested visual detour. It changes the default presentation in the candidate, preserves the original interface as Classic and retains the shared Settings, provider, draft, Skills and recovery contracts. The [execution plan](EXECUTION-PLAN.md) retains the Work 4 checkpoint during visual review.

Goal: one product that does everything both upstreams do (see `PARITY-MATRIX.md`), built so it can keep absorbing upstream improvements. Product name: Camus Station (ADR 0012); upstream names remain attribution and technical identifiers.

## Required learning behavior agreed 2026-12-12

[Library and personal teacher](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md) specifies how both engines use the existing knowledge, context, Skills, Memory, Mastery and planning requirements. Require upload-once Library reuse, grounded long-book and cross-book study, a per-conversation source boundary, an editable general and subject-specific learner profile, consent for sensitive or uncertain observations, easy opt-out, composable teaching methods and proactive review. Keep teaching manner optional. Ordinary-chat participation is undecided. [ADR 0023](adr/0023-learning-materials-and-personal-teaching.md) records the decision. Work orders 2–8 carry L1–L12 to acceptance without replacing any original parity requirement.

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
| Pinned release (local verified source; see INVENTORY/ADR0005) | v1.7.4 (341af371bf8143b2da3569084edf8e6cb46d7404) | v1.5.0 (98a57ebedc3e311e669de17366adb1c20129b7cc) |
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


## 9. Seamless integration completion plan - 2026-12-01

Owner-authorized execution plan following the 2026-12-01 instruction to implement the entire audit. [EXECUTION-PLAN.md](EXECUTION-PLAN.md) is the task/status/evidence register; requirements remain governed here and by PARITY-MATRIX. This orders the work already required by the original roadmap and all 118 parity rows. It adds completion criteria; it does not mark any implementation complete, remove scope, replace G2 or authorize unreviewed migrations/licenses/patches. The three learning journeys are equally required. The owner authorizes implementation and source collaboration at hyvvs/camus-station, with backup, no feature loss and no bloat; existing concrete safety/license/visual/release gates remain.

### Working method

Use the existing parity matrix as the completion ledger. For each requirement identify its native implementation, merged entry point, runtime/configuration dependencies, canonical data owner, acceptance scenario and evidence. Keep current partial evidence distinct from full acceptance. Resolve the known Classroom suite failures/crash and incomplete optional backend baseline as explicit work; previous counts never substitute for current checks.

Preserve the native engines, advanced controls, data and standalone behavior. Central shared services own shared concerns; lossless, versioned adapters integrate native capabilities. Preserve unknown native settings and original resource grants. Avoid parallel user-facing libraries or independent writable copies of the same concern. Prefer existing native stores/APIs as authoritative where suitable, with canonical IDs and references; new migrations require a concrete reversible plan under the existing gate.

Deliver small tested checkpoints on the current suitable checkout/branch, isolated recorded upstream patches and reproducible production images. Keep the existing deployment usable and a rollback available. Checks run with each relevant change; the final stage adds complete journey/parity acceptance. The owner authorizes source pushes to the supplied GitHub repository; merges and packaged/public releases remain gated.

### Stage 1 - Stabilize the deployed foundation

Fix static/runtime configuration divergence on Skills and inspect every exposed navigation destination, including advanced native routes and deep links. Establish the exact installed-image baseline, backup/restore procedure and feature/runtime readiness ledger. Reproduce and classify existing failures. Correct route labels and stale origin/port assumptions without changing native permissions or removing features.

**Pass condition:** production routes/deep links consistently resolve through the deployed edge, with no development-port fallback; installed images and persistent state are identifiable/restorable; every remaining baseline failure and unavailable module has an explicit requirement/repair entry. This checkpoint does not claim optional modules work.

### Stage 2 - Establish continuous navigation and session lifecycle

Reuse valid target sessions; ordinary same-engine navigation must use native in-app routing, and cross-engine authentication must occur only when required. Preserve CSRF, host/resource ownership, expiry/revocation and replay protections. Provide recoverable expiry/reconnect behavior without losing user work. Retain drafts, selected resources, workspace, scroll, Back/Forward and deep links.

Complete a targeted frontend integration spike early: evaluate how a persistent Camus application frame and coherent route lifecycle can retain all native screens/components. Current separate-origin full-document navigation cannot become persistent merely by hiding the callback message. Choose the smallest demonstrably complete approach; record an ADR if it changes the accepted frontend strategy. Do not select an iframe-only solution or rewrite/drop native features to conceal the boundary.

**Pass condition:** navigation across Home, Chat, Skills, Library, Classroom and Settings does not repeatedly show a login callback or discard context. Cross-section persistent-frame behavior is demonstrated, including drafts, Back/Forward, direct entry, expiry and reload. The architectural decision and native feature-preservation check are reviewable before larger frontend changes.

### Stage 3 - Give shared state one owner

Define canonical account/workspace/content/conversation identifiers and a common selected study context: subject/course, materials, learning goal and relevant preferences. Establish one authoritative owner for each shared concern: provider/capability settings, skill registry, materials/output references, task/plan/calendar state and learning events/progress. Decide Memory/Knowledge ownership through the required ADRs before changing stores. Project references/settings into native engines without broadening permissions or silently replacing their formats.

Unify settings behavior as well as navigation: one search/category vocabulary, understandable scopes, consistent save/draft feedback, validation and readback. Preserve per-model/task/service options and native locks. Transition browser-local Home plan data only with backup, explicit data mapping and reversible migration; do not overwrite or delete it.

**Pass condition:** changing a shared preference or selected context is consistently reflected by both engines, with no competing source of truth; authorized workspace isolation, native advanced options, unsaved edits and rollback are tested.

### Stage 4 - Complete runtime and provider capability readiness

Finish the reviewed module/dependency/service matrix and implement required native modules, parsing/indexing, search, generation/media, memory/learning and external-agent integrations. Preserve each upstream's optional deployment choices and original features. Review unknown/copyleft dependencies under existing approvals before activation. A settings panel or copied source file does not establish a working module.

Extend the existing encrypted provider service and lossless adapters from chat defaults to required roles/capabilities: chat/research/planning, embeddings, search, image, voice, video and other native task services. Retain existing ChatGPT connection/defaults, local/API/OpenRouter paths and native provider choices. Use supported capabilities under authorized account scope; unsupported services need a clear guided setup route before execution. Add one readiness view with actionable recovery, supported model/service choices and understandable usage/limit feedback.

**Pass condition:** every required native capability has an actual tested execution/configuration path; missing user-supplied credentials or optional services are identified before starting an incompatible action. Provider switching, permitted tool calls, refresh/expiry/limits/error paths and local-model acceptance have direct evidence. Exposing setup is not sufficient to mark a feature verified.

### Stage 5 - Complete one centralized Skills system

[Concurrent draft recovery](adr/0101-concurrent-skill-recovery.md) covers edits during submission, partial saves, course revisions and competing retries. The owner requested a separate full redesign in [Work 6](EXECUTION-PLAN.md#6-complete-shared-discovery-and-the-final-interactionvisual-sweep).

[Recovering course and slide messages](adr/0100-course-message-recovery.md) covers existing-course sends, slide checks, compressed tab drafts and interrupted delivery receipts.

[Reopening interrupted skill messages](adr/0099-reopening-skill-messages.md) covers stale retries, delivery confirmation in another tab, workspace separation and recovery with missing files.

[Retrying a skill message](adr/0098-retrying-skill-messages.md) covers changes after Send, explicit retry after a refusal, lost acknowledgements and attachment identity in both engines.

[Skill changes in open drafts](adr/0097-open-skill-drafts.md) covers the time between adding a skill and sending. Keep both editors usable when the selection expires, require a fresh selection for the replacement and preserve saved copies.

[Concurrent skill updates and switch recovery](adr/0096-skill-switch-recovery.md) binds each switch to the exact version, session and permissions. Serialize competing saves and recover a lost response by reading the active version. Keep prior versions and offline rollback available.

[Reviewed GitHub updates and folder moves](adr/0095-reviewed-github-updates.md) identifies installed, staged and earlier versions in Skills. Verify the original publisher and require a unique match before presenting a moved folder for review. Keep switching explicit and preserve rollback and local access.

[Source selection and offline skill installation](adr/0094-skill-directory-discovery.md) groups GitHub and skills.sh matches by publisher and repository. Keep source selection explicit, recheck the selected package and keep local installation available during search outages.

[Recovering exports and comparing portable skills](adr/0093-portable-skill-recovery.md) covers interrupted single and group exports, matching each skill on reimport and comparing incoming edits with retained versions. Preserve grants, inactive files and notices on the original installation. Require new review at the destination.

[Resuming a collection and checking linked work](adr/0092-resuming-skill-collections.md) requires explicit review for each unfinished entry, withdrawal of stale confirmations, access to installed files during a source outage and in-place recovery of original links. Keep independent copies available.

[Recovering skill creation and package imports](adr/0091-skill-creation-and-import-recovery.md) records how to recover incomplete creation, recheck native destinations and preserve independent outputs across reinstall. Keep the common actions visible on small screens and reveal secondary controls in place.

Use one canonical catalog/install/version/permission authority and common skill identities for built-ins, native user skills and imported packages. Integrate both native inventories through adapters, resolve name/version collisions, and reconcile account/workspace selection so the Hub, chat picker and Classroom reflect the same authorized availability. Show friendly names and useful capability requirements; never force duplicate installation or expose three separate collections.

Complete discovery/search, reviewed pinned installs from all specified sources, enablement, update/rollback/removal, launchers, builder/export and chat-to-skill conversion. Implement full prompt/tool/stateful execution through the contained runner and compatibility layer. Preserve all documented native modes, commands/flags/help, CLI/API, agent/IM/classroom paths, progressive loading, permissions and safe hooks/tool mapping. Finish up to three ordered active/paused conversation skills, config/state views and continuity through restart, compaction and model changes. Complete Socratic diagnostics/practice/review/skill map, Book study commands/dashboard/state and HTML rendering/Pages/Reply-to-chat using the original specified safety boundaries.

**Pass condition:** one installed skill is discoverable and usable in every applicable surface without a separate installation; workspace grants remain enforced. All three starters pass 100% of documented usages, the 50+ skill corpus reaches >=90% Full/Adapted, all documented usage tests reach >=90% overall, and runner isolation/removal/output-preservation and continuity tests pass. No component-test shortcut completes these requirements.

### Stage 6 - Connect materials and every learning journey

Create a common materials/output index over authoritative native stores: upload/import once, preserve permissions/citations/provenance and reuse authorized materials in Reading, Chat, Books and Classroom. Carry generated classrooms, slides, notebooks/pages, exports and other outputs back into the same discoverable library. Add Teach as a classroom from relevant tutor surfaces and reliable return links retaining the study context.

Bridge classroom quiz/PBL and tutoring/practice events to the chosen learning-memory/progress authority. Connect task board, plan, calendar/review schedule and meaningful Home activity. Unify searchable conversation/resource/output history, retaining native conversations and all export/branch/favorites capabilities. Distinguish the materials Library from the learning-activity hub in navigation.

**Pass condition:** all three complete journeys pass with actual configured engines and saved outputs/state: (1) Book/PDF to study chat to lesson to quiz to progress; (2) question to research chat to classroom to practice; (3) subject/course workspace to materials to ongoing tutor to study plan. None is secondary; each includes native advanced features, citations/context, reopening and correct progress/history.

### Stage 7 - Refine the complete interaction and visual system

Apply shared semantic tokens and interaction conventions across every native feature, including menus, editors, diagrams, tables, reading/annotation, tool traces, output viewers and empty/error/loading states. Fix dark/light/forced-dark problems, unreadable chips, sparse or weak form/composer containment and inconsistent typography/spacing/radii. Keep the owner's live material controls functional everywhere. Group advanced native functionality without losing access.

Finish context-aware global search/commands, rebinding/conflict handling, correct breadcrumbs and vocabulary, focus/keyboard/zoom behavior, common language/i18n and responsive layouts. Add restrained transform/opacity motion for meaningful state changes and loading/scroll transitions, with reduced-motion/transparency fallbacks and blur/performance budgets. Motion cannot mask missing data or failed navigation.

**Pass condition:** production captures and working interactions cover 1440x900 and 320/390/768/1024 widths, light/dark/system/material extremes, long content and dialogs. Full relevant accessibility/contrast/performance checks accompany the UI-standard 17+/20/no-zero rubric and existing owner review gate for each new screen. Prior bounded screenshots do not certify new surfaces. Independent functional work continues while visual review is pending.

### Stage 8 - Complete recovery, operation and full acceptance

Deliver reliable one-action startup of the existing services with readiness checks and clear recovery when Docker or a native service is stopped. Preserve durable generation/indexing/tool jobs across navigation/disconnects/restarts; cancellation, retry, duplicate prevention, status/output discovery and recovery must be consistent. Verify provider reconnection without credential loss. Complete backup/restore, safe upgrade rehearsal, observability without secrets/learner-content leakage, dependency/advisory/license review, sandbox/SSRF/CSP/auth tests and documented Windows operation.

Run relevant checks throughout and finish full upstream suites, contract tests, real workflow tests and every one of the 118 parity rows in the merged build. Exercise normal, empty, long-content, slow/error/offline, draft, cross-tab, Back/Forward, reload/restart, model switch and cancellation/retry cases. Re-run all three equally required journeys after integration and refinement, recording exact source/images and production evidence. Classify credential/hardware-gated features honestly; complete required acceptance before whole-row promotion.

**Pass condition:** every requirement has direct merged-build evidence; upstream regressions and known baseline failures are resolved; all three real journeys and durability/recovery/backup/upgrade checks pass; owner visual/G2 and release gates are satisfied as applicable. A release cannot be declared ready from a shared header, passing unit tests or one successful tool turn.

The immediate implementation checkpoint would cover Stage 1 deployment-link repairs and Stage 2 session reuse/navigation analysis, while preparing the shared ownership contracts needed by the remaining stages. The current installed build and all owner data remain preserved until a tested replacement is ready.
