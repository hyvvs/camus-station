# Camus Station execution plan

Consolidated **2026-12-02** after the owner's request to stop piecemeal development and account for every remaining requirement and critique. This is the single execution-order/task-status authority. Requirements remain in [MERGE-PROGRAM](MERGE-PROGRAM.md), [all118 parity rows](PARITY-MATRIX.md), [Skills specification](SKILLS-HUB.md), [Desktop experience](DESKTOP-EXPERIENCE.md), [UI standard](UI-STANDARD.md), [ChatGPT specification](CHATGPT-LOGIN.md) and accepted ADRs. Historical checkpoints remain in STATUS, evidence documents and Git; they are not competing current plans.

## Required outcome

One Camus Station application: one navigation/frame, coherent controls, one Settings/configuration authority, one Skills system and connected study materials/context/history/progress. Both original engines retain every capability, advanced option, data format, grant and supported deployment mode. Integration may change presentation and add useful connections; it cannot silently remove functionality or substitute a simpler implementation. Additions need an observed user benefit; no speculative bloat.

**A feature is integrated only when it works, fits Camus, preserves native capabilities/state, and passes its interaction and recovery checks.** Appearance, redundancy, branding, responsiveness and element correctness are checked during every feature increment. Stage7 is the final cross-product consistency sweep; it is not the first UI pass.

## Library and personal teacher — required, 2026-12-12

The [detailed design and implementation sequence](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md) and [ownership decision](adr/0023-learning-materials-and-personal-teaching.md) are part of this plan. Both engines must use the same authorized sources, learner controls and teaching choices. These are acceptance requirements, with implementation and proof still pending. They do not change the active UI work order.

| Work order | Required outcome |
|---|---|
| 2 | Validate native parsing, retrieval, generation, memory, provider capabilities and shared Settings before enabling controls. |
| 3 | One Library, five levels of long-book retrieval, traceable answers and per-chat source modes. One editable learner profile with subject-specific adaptation, confirmation of sensitive or uncertain observations and simple opt-out. |
| 4 | Compose learner profile → teaching approach → active skills → selected material → current request. Keep Materials, Skills and Personalization contextual. Teaching personality is optional and lower priority. |
| 5 | Verify both engines consume the choices across all three journeys. Connect evidence-backed review suggestions to Memory, Mastery, spaced repetition, plan and calendar. |
| 6–8 | Close discovery, accessibility, recovery, privacy and cross-engine evidence in the [L1–L12 ledger](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#acceptance-ledger). |

**Open owner decision.** Personalization of ordinary chats remains undecided. Preserve existing behavior without extending the learning profile into them by default.

## Current verified position

- 2026-12-19 · **Active · Work 3A, S3-01.** [Interrupted lessons and independent workers](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#interrupted-lessons-and-independent-workers--19-december-2026) covers interrupted planner jobs, worker replacement, alternative client routes and Memory exclusion. [ADR 0033](adr/0033-interrupted-lessons-and-memory.md) specifies how expired permission and lost work are handled. Native process checks and private configuration tests are separate from installation and live provider acceptance.
- 2026-12-19 · Work 3A, S3-01. [Restored guided study](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#restored-guided-study--19-december-2026) covers the earlier ten-service cold restore and independent permission removal.

- 2026-12-19 · **Active · Work 3A, S3-01.** [Source-bound Chat and saved lessons](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#source-bound-chat-and-saved-lessons--19-december-2026) covers a reviewed passage in the native Chat composer and an editable slide and quiz lesson. Restricted generation excludes agents, tools and memory. Background Chat snapshots filter both marked messages. [ADR 0031](adr/0031-source-bound-chat-and-lessons.md) records the guarantees and limits. Full native planning, tool participation and multi-source reasoning remain open.

- 2026-12-19 · **Active · Work 3A, S3-01.** [Reviewed passage generation](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#reviewed-passage-generation--19-december-2026) adds an explicit single-passage answer in Chat and recall exercise in Classroom with a one-use model review and no tools or memory. Extending the same policy across ordinary turns, agents and lesson generation remains open.

- 2026-12-19 · **Active · Work 3A, S3-01.** [Connected sources and scoped evidence](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#connected-sources-and-scoped-evidence--19-december-2026) covers generated lesson reuse through the actual API, recording playback and recovery, mixed scan extraction, explicit range enforcement and cross-engine quotation checks. [ADR 0029](adr/0029-scoped-study-evidence.md) defines the destination and authorization checks. Full enforcement at every model and tool call remains open. Private candidates only.

- 2026-12-18 · **Active · Work 3A, S3-01.** [Native collections and direct reuse](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#native-collections-and-direct-reuse--18-december-2026) covers the picker, assignment withdrawal, large stream checks, timed transcripts, physical slide numbering and a generated stage reused from its original test store. [ADR 0028](adr/0028-collections-and-direct-lessons.md) records how membership and authorization remain independent. Live stack acceptance remains open.

- 2026-12-18 · **Work 3A, S3-01.** [Generated lessons and edition recovery](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#generated-lessons-and-edition-recovery--18-december-2026) covers Classroom generation, saved scenes after restart, Word and PDF structure, interrupted edition replacement, selection changes and damaged index refusal. [ADR 0027](adr/0027-generated-lessons-and-editions.md) records compatibility and verification limits. These are private candidates.

- 2026-12-18 · **Active · Work 3A, S3-01.** [Notes, lessons and verified passages](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#notes-lessons-and-verified-passages--18-december-2026) covers native notebook and lesson search, storage recovery, distributed retrieval and rechecked pairs. [ADR 0026](adr/0026-verified-study-passages.md) defines the limits of verified text and original source access. This remains a private candidate.

- 2026-12-18 · **Active · Work 3A, S3-01.** [Native sources and comparison](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#native-sources-and-comparison--18-december-2026) covers original Books, supported non-PDF units, scoped keyword and optional semantic ranking and two-work evidence. [ADR 0025](adr/0025-native-document-comparison.md) records limits. Keep personal installations unchanged while completing recovery, access and interoperability checks.

- 2026-12-18 · **Active · Work 3A.** [The Work 2 implementation checkpoint](execution/SETTINGS-ROUTING-02.md#implementation-checkpoint--18-december-2026) covers the Chat controls, permission checks, optional workers and private desktop setup. [External and target-host acceptance](execution/SETTINGS-ROUTING-02.md#separate-acceptance-queue) stays separate. [Source identity](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#first-source-capture--18-december-2026) passed the mixed native upload and restart check. [PDF checkpoints and passage verification](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#pdf-checkpoints-and-page-evidence--18-december-2026) now cover the three supported PDF paths in isolated profiles. Preserve the personal installation while extending format coverage and verifying upgrade safety.

- 2026-12-18 · [Text routes and stream recovery](execution/SETTINGS-ROUTING-02.md#text-routes-and-stream-recovery--18-december-2026) covers the two newly authorized ChatGPT probes and installed gateway `d5d306a48c2b`. Both answers matched. Only Classroom verified the exact request count. Chat consumed its allowance despite a missed counter. Synthetic checks now cover both protocols on both engines, including terminal failures after partial output. No live allowance remains.

- 2026-12-18 · [Local provider recovery](execution/SETTINGS-ROUTING-02.md#local-provider-recovery-and-live-test-scope--18-december-2026) fixed misleading Matrix sync status in the private candidate, prevented unencrypted fallback and verified both graph cancellation paths. Six object storage tests passed locally. The restored clone and both 22-check upgrade recipes passed again. Keep the [live test approvals](execution/SETTINGS-ROUTING-02.md#live-test-approvals) separate from local test permissions.

- 2026-12-18 · [Isolated registry execution](execution/SETTINGS-ROUTING-02.md#isolated-registry-execution--18-december-2026) passed on the reviewed amd64 and emulated arm64 manifests with temporary data and a synthetic provider. All 18 Camus regressions passed across the three API builds. Both temporary images were removed individually.

- 2026-12-18 · [Restored installation and provider upgrades](execution/SETTINGS-ROUTING-02.md#restored-installation-and-provider-upgrades--18-december-2026) passed the disconnected eight-volume restore, activation, restart, rollback and reactivation. Both private operator configurations passed 22 checks. All three native packages preserved existing runtime files through same-version replacement, reopening and removal. Live service and out-of-host deployment evidence still has separate prerequisites.

- 2026-12-18 · [Private optional providers](execution/SETTINGS-ROUTING-02.md#private-optional-providers--18-december-2026) reached the original channel and graph implementations in a separate production API image. Each ten-service platform configuration passed 18 checks including API-only downgrade and reactivation. Live endpoints, actual operator rollout and platform-specific acceptance are open.

**18 December · Order 2** · Installed the [tested gateway](execution/SETTINGS-ROUTING-02.md#personal-gateway-rollout--18-december-2026) after an idle check and a verified state backup. Both engines retained their settings and service bindings.

- 2026-12-18 · [Isolated providers, storage and deployment](execution/SETTINGS-ROUTING-02.md#isolated-providers-storage-and-deployment--18-december-2026). Order 2. Three independent optional dependency sets passed the offline checks. The saved assignment survived restart and Undo worked in both platform configurations. PostgreSQL recovery and local S3 storage passed. The new gateway message is verified in private deployments only.

- 2026-12-18 · [Standalone, media and recovery checks](execution/SETTINGS-ROUTING-02.md#native-deployment-and-simultaneous-saves--18-december-2026). Order 2. Installed shell `28f3ba2467d9` keeps Settings responsive with four Classroom media jobs active. Both builds rejected the stale peer, preserved the jobs and received later calendar updates. Both CLI/Web profiles, six Compose configurations, original SDK suites and macOS parser and desktop checks passed within the recorded scope.

- 2026-12-18 · [Embedding changes and provider coverage](execution/SETTINGS-ROUTING-02.md#embedding-changes-and-provider-coverage--18-december-2026). Order 2. Both profiles retained citations through provider changes and recovered from a key revoked during rebuild. Saved provider workflows passed in both browsers. Original CLI, service and provider suites ran offline. Configured service and deployment acceptance remains open.

- 2026-12-18 · [Credential changes and active services](execution/SETTINGS-ROUTING-02.md#credential-changes-and-active-services--18-december-2026). Order 2. Stale choices are refused after a key-only edit. Active voice, image, video and cited search calls finished on their original providers and subsequent calls used the new selections. Rejected Classroom jobs passed a synthetic log disclosure check. Home keeps its current destinations and existing study data.

- 2026-12-18 · [Conditional saves and service recovery](execution/SETTINGS-ROUTING-02.md#conditional-saves-and-service-recovery--18-december-2026). Order 2. An intervening native choice survives a stale shared save, reset or undo in the supported single-worker deployment. Personal and packaged provider, document and media recovery checks passed. Private adapter tests found separate dependency conflicts. The original engine trees and Home layout are unchanged.

- 2026-12-18 · [Saved Classroom jobs](execution/SETTINGS-ROUTING-02.md#saved-classroom-jobs--18-december-2026). An interrupted lesson resumed and reopened correctly across independent test processes. Seven original PostgreSQL suites passed 102 tests with isolated step responses. Keep service lifecycle and configured acceptance open.

- 2026-12-18 · [Editor conflicts and job recovery](execution/SETTINGS-ROUTING-02.md#editor-conflicts-and-job-recovery--18-december-2026). Both profiles preserved newer native choices and handled concurrent shared saves. Rebuilding after cancellation and worker loss retained the source and top-ranked citation in a fresh reader. Isolated video failure and recovery passed. Stay in order 2.

- 2026-12-18 · [Live text, active requests and offline adapters](execution/SETTINGS-ROUTING-02.md#live-text-and-active-requests--18-december-2026). Both approved ChatGPT text checks passed. Installed API `ba1f214b` keeps a running agent turn alive during a default change. Personal and private packaged concurrency and recovery tests passed. Optional adapter checks ran in isolation. Keep order 2 active for conflicts, background work, optional dependency compatibility and configured provider acceptance.

- 2026-12-18 · [Provider switching, channel and Classroom recovery](execution/SETTINGS-ROUTING-02.md#provider-changes-and-recovery--18-december-2026). Gateway `44b3ea33` blocks removed managed models and safeguards restore across both engines. Native Partner, local channel and quiz grading tests passed in both disposable profiles. Keep live provider coverage, optional extras and deployment variants open under order 2.

- 2026-12-18 · [Chat sources and provider execution](execution/SETTINGS-ROUTING-02.md#document-sources-and-service-execution--18-december-2026) · Installed Shell `7611226c`. PDF source previews, saved-turn recovery, native indexing retry and three exact page lookups in a 1,500-page synthetic register passed. Tested provider assignments and selected native media workflows under isolated transport. Order 2 remains active. Optional providers, live calls and the full L2 book evaluation remain open.

- 2026-12-12 · [Home layout correction](execution/UI-COH-01.md#home-layout-correction--2026-12-12) · Shell `58746562` replaces `7a00618c` following owner feedback. Empty-library distribution, header clearance, weekly activity and bright-background readability checked. G2 review open. Continue order 2, SETTINGS-ROUTING-02.

- 2026-12-12 · [Existing Home](execution/UI-COH-01.md#library-and-recent-work-on-home--2026-12-12) · Installed Shell `7a00618c` supersedes `88ec2c7a`. Native links resume the saved chapter, Reading collection, notebook, Knowledge, Chat and Classroom. The device plan remains local. This supports S3-03 while order 2 continues with indexing, retrieval and a cited answer under SETTINGS-ROUTING-02. Order 3 still owns shared source identity, chat scope and editable learner controls.

- 2026-12-12 · [Native assignment review and recovery](execution/SETTINGS-ROUTING-02.md) installed in Shell `88ec2c7a` and Gateway `418ed0df`. The existing Settings surface now covers 8 services, 10 task kinds and 21 Classroom roles with native permissions and scoped edits. Desktop and mobile production runs passed against an isolated responder. Live provider and broader native execution acceptance remain open.

- 2026-12-12 · Installed Shell ecd1a6f9 with API b0efe3b6. The [conditional recovery pass](execution/UI-COH-01.md#conditional-recovery-and-review--2026-12-12) closes the reproduced failures for inaccessible links in the 21 dynamic route families, including missing children in a real Reading collection and book. The 95-destination inventory, preserved native controls, theme checks and restored-data rehearsal are recorded separately. Existing-screen engineering is complete for the reported and reproduced defects. Owner visual acceptance remains open. This leaves service-dependent and additional workflow variants explicitly unverified in the [coverage ledger](execution/UI-COH-01.md#dynamic-state-coverage-ledger--updated-2026-12-12).
- 2026-12-12 · Installed Shell e7d22a28 and API b0efe3b6. The [learning UI audit](execution/UI-COH-01.md#populated-learning-controls-and-recovery--2026-12-12) covers shared navigation, Knowledge confirmations, Books navigation and assessment, Reading keyboard controls, Classroom editing and Memory interruption. All 220 instrumented entry and related states passed on the broad run. A separate final comparison covers the Home, Chat and Classroom entry views and the affected labels. The [21-family ledger](execution/UI-COH-01.md#dynamic-state-coverage-ledger--updated-2026-12-12) retains the outstanding conditional paths. Earlier pins below are historical.

- Populated group continuity and scoped Memory Reset are installed: live native parallel replies/history/export/thread/Stop, transient refresh retention and authoritative denial, all 16 channel schema forms, and document-scoped confirmation/error/retry/double-activation checks pass. Final four profiles pass 10/22, 9/48, 18/53 and 9/18 checks/captures with zero contrast failures; 117 Shell / 59 original Python / 45 original Node tests pass. [Exact evidence, corrections and limits](execution/UI-COH-01.md#populated-partner-rounds-and-scoped-memory-confirmation-verified--2026-12-10). Fresh data backup/clone/upgrade/restart/rollback/installation and disk compaction preserve owner data/account/model and runtime resources; C: retains about 16.8 GiB. Work-order 1 remains active at the remaining populated native and conditional states; real channel delivery, all invocation variants, AI quality/API-restart job durability and full journeys remain open.

- Partner groups/channels and actual native Memory job coherence are installed: final five native profiles pass (6/17, 6/13, 9/18, 18/53, 10/24 checks/captures), each with 11 setup/recovery checks. Strict replay 871d1e4760 passes the 95-route/220-state inventory and 304 contrast captures/9,827 runs/zero failures; all 18 async-affected older verifiers are re-executed within their bounded scopes. [Evidence, corrections and limitations](execution/UI-COH-01.md#partner-groupschannels-and-memory-job-coherence-verified--2026-12-10). Fresh eight-volume backup/upgrade/restart/rollback and Shell-only installation preserve native data/account/model/settings/conversations/appearance/materials and other services. Work-order 1 remains active at the remaining populated native and conditional control/branding/error states; real Partner delivery/discussion, Memory quality/API-restart jobs and full journeys remain open.

- CoWriter import/Notebook insertion/conflict recovery is installed: nine new native checks / 18 captures / 266 text runs / minimum 5.36 / zero failures, plus strict awaited-state replay of both saved profiles. [Evidence, runner correction and limits](execution/UI-COH-01.md#cowriter-import-notebook-insertion-and-conflict-recovery-verified--2026-12-10). Original data/account/model and other nine services survive backup/upgrade/restart/rollback/installation. Next: Partner/Memory conditional execution UI and remaining native states, with older async persisted-state claims replayed before acceptance. Work-order 1 remains active.

- Saved CoWriter/Partners/Memory refinements are installed: contained menus/companion, retained title visibility, readable status/icons and responsive native forms/editors. Production 21508148b1 passes 18 behavior checks / 53 captures / 1,130 text runs / minimum 5.16 / zero failures, five opaque inverse-icon checks, plus exact-image Notebook regression. Fresh eight-volume Shell-only upgrade/restart/rollback and installation preserve workbench data, saved account/model/settings/conversations/appearance/materials and other nine services. [Coverage and limits](execution/UI-COH-01.md#saved-cowriter-partners-and-memory-coherence-verified--2026-12-10). Work-order 1 remains active; next conditional/error/tool-save/concurrency and configured Partner/Memory execution states, followed by remaining native UI ledger.

- Saved Notebook coherence is installed: visible selected filters/actions, contained keyboard menus and raised metadata/confirmation surfaces. Production 8558978eef passes 10 native behavior checks, 24 captures / 345 runs / minimum 4.83 / zero failures across five windows/three palettes; exact fresh-data Shell-only upgrade/restart/rollback and installation preserve account/model/settings/conversations/materials/appearance/eight volumes/other nine services. [Coverage and remaining work](execution/UI-COH-01.md#saved-notebook-controls-and-popup-containment-verified--2026-12-10). Work-order 1 stays active; subsequent saved CoWriter/Partners/Memory evidence follows above, with remaining dynamic audit still open.

- Owner priority2026-12-10 completed: [Windows/macOS0.1.0 native installers published](releases/0.1.0.md), automatic setup from the reviewed private offline bundle verified, all14 public asset hashes checked. Native dependency distribution review is approved; personal engine images remain private. UI-COH-01/work-order1 has resumed at saved Notebook, followed by CoWriter/Partners/Memory and the remaining control/state audit. Full integration/all118 requirements remain open.

- Owner priority2026-12-04 is fulfilled within its recorded scope: adaptive original backgrounds are installed; the Windows/macOS release is published, and UI-COH-01/work-order1 has resumed. [Release order](execution/INITIAL-RELEASE-ORDER.md), [background evidence](execution/UI-COH-01.md#adaptive-original-backgrounds-and-concurrent-settings-saves-verified--2026-12-04). No full integration or phase promotion.
- The current UI-COH-01 checkpoint follows the published desktop release on integration/seamless-foundation; draft PR1 remains unmerged. The current Shell is pinned in deploy/compose.continuous-local.yaml and the latest STATUS checkpoint; unchanged Gatewayf28114be / native APIe73624c4 (stock identity/system copy over original full25b17fc685) / Classroom2f6a2a4c and private worker1fd68c6b;25/25 native module packages ready. [Runtime/install](execution/NATIVE-RUNTIME-INSTALL.md), [capability Settings](execution/UNIFIED-CAPABILITY-READINESS.md), [materials and durable intent](execution/NATIVE-MATERIAL-CONTEXT.md).
- Owner-selected separated Chat composer and local image replacement are installed, preserving controls/native folding and explicit Apply.105 Shell tests, productionda4fb617de(38 measured captures/640 text runs/minimum5.42/zero failures), exact recovery and account/data preservation pass. [Bounded scope](execution/UI-COH-01.md#separated-chat-composer-and-local-background-replacement-verified--2026-12-04); no stage promotion.
- Saved native learning maps/editor add contained mobile header/footer, raised palette and readable controls. Production7c1e42ef13(29 measured captures/948 text runs/minimum4.52/zero failures) verifies original rename/override/draft/reopen UI; actual teaching/assessment and full module edits remain open. [Scope](execution/UI-COH-01.md#saved-learning-maps-and-contained-module-editor-verified--2026-12-04). Work-order1 stays active.

- Native video study in Reading retains its real player, transcript, timestamped notes and companion. Natural-height scrolling resolves unreachable match controls; note names and active/error/passage colors pass.104 Shell tests and production2ac0c28276(23 captures/484 text runs/minimum6.47/zero failures), exact recovery and Shell-only preservation pass. [Bounded scope and remaining video work](execution/UI-COH-01.md#native-video-study-transcript-and-notes-verified--2026-12-04). Native import/transcription/external players/legacy migration stay open; no stage promotion.
- Native Knowledge organization/panes are refined and installed. Four exact-source adapters retain native section/folder handlers; narrow panes remain reachable and folder keys/section semantics and shared palette contrast pass.104 Shell tests, production6ebe624fcc(23 captures/633 text runs/minimum4.51/zero failures) and exact recovery/Shell-only preservation pass. [Bounded scope and remaining Knowledge work](execution/UI-COH-01.md#native-knowledge-organization-and-responsive-panes-verified--2026-12-04). Upload/indexing/retrieval/jobs/grants remain open; work-order1 stays active.
- Saved native Book reader refinement is installed: header/footer/outline/Chat containment, native keyboard ownership and one header launcher preserve original controls and handlers.101 Shell tests and production8e352beb89(23 captures/497 text runs/minimum4.51/zero failures) verify actual text-page/bookmark/visit/reopen/outline/panel/Markdown operations. Exact recovery/Shell-only preservation passes. [Bounded scope and remaining Book work](execution/UI-COH-01.md#saved-book-reader-and-native-panel-coherence-verified--2026-12-04). Work-order1 remains active.
- Native Chat Stop/continue and cold session Cancel/Retry are verified; cancelled activity summaries now say Stopped using native status, preserving original transport/trace/content.98 Shell tests, production5322b270a3(10 recovery captures/203 text runs/minimum6.79/zero failures),666ae42be2(22 approval states/566 runs/zero failures) and exact recovery/Shell-only preservation pass. [Bounded scope and remaining work](execution/UI-COH-01.md#native-chat-interruption-loading-recovery-and-truthful-status-verified--2026-12-04). Work-order1 remains active.
- Classroom pane coherence is installed: the duplicate inner Home/brand is consolidated into the shared action, original rail controls remain and resizing is keyboard accessible. Shared palette tooltips dismiss on Escape with focus retained.94 Shell tests, production63da591cd2(50 Classroom/export captures/1,215 text runs/zero failures), e23e898e59(22 approval states/566 runs/zero failures) and exact recovery/Shell-only preservation pass. [Bounded scope and remaining work](execution/UI-COH-01.md#classroom-pane-and-shared-tooltip-coherence-verified--2026-12-04). Work-order1 remains active.
- Classroom runtime presentation is installed with the joined UI:12 guarded stock modules, canonical app attribution with original target/header policy, native diagnostics/context/export metadata and original Server Action/configuration retained.94 Shell plus final focused18 checks and307 original native tests(3 skipped) pass. Production07ddc56787 retains22 approval states/566 contrast runs; fac213603c verifies44 Classroom/export captures/1,077 runs/zero failures and seven further native downloads. Exact recovery/maintenance and dependency-tree byte/mode/link preservation pass. [Bounded scope and remaining work](execution/UI-COH-01.md#classroom-server-presentation-and-source-consistency-verified--2026-12-04). Work-order1 remains active.
- Native runtime/parser/connection copy is installed:118 stock files/224 exact expressions/234 occurrences, canonical seven-language CLI/consent/attribution/calendar defaults, preserved native algorithms/IDs/schemas/user data.15 identity checks/91 Shell/2,694 original tests(79 skipped) and actual118-file runtime hashes pass. Production5df5b649b3 verifies served descriptions/calendar download plus the existing approval/continuity/material/readiness profile:22 states/566 contrast runs/minimum5.16/zero failures. Exact eight-volume recovery and API-only maintenance preserve account/model/settings/conversations. [Scope and remaining states](execution/UI-COH-01.md#native-runtime-parser-and-connection-copy-verified--2026-12-04). Work-order1 stays active; no all-branding/UI/capability or step2 claim.
- Native course exports add33 Classroom/menu states and4 actual offline HTML states, with readable dark/light menus, a contained native success notification, canonical generator, native learner-content/CSP/sandbox preservation and wrong-answer/retry/correct grading. Production13302e87e9 passes37 contrast captures/874 runs/minimum4.76/zero failures; Shell87 and exact restored-data Shell-only maintenance pass. [Bounded coverage and remaining exports](execution/UI-COH-01.md#native-course-export-refinement-verified--2026-12-03).
- Seven further native export variants pass actual downloads, both PPTX/resource-pack choices, native portable schema and narration preservation in productionfdd148b322. Seven menu captures/154 text runs/minimum8.71/zero failures; actual Office renders3 documents/5 pages. A reproduced semi-transparent-description text loss is corrected with scoped opaque ink; exact source/data recovery and Shell-only preservation pass. [Limits and reproduction](execution/UI-COH-01.md#additional-native-export-variants-and-office-rendering-verified--2026-12-03).
- Backend system-copy expansion is installed:62 stock files/91 exact expressions,7 source/preservation checks,178 original cases (one product-copy expectation adapted in the test image), actual served API/rejected-callback checks and production1b06f30706 pass. Original engine version/CLI/IDs, all runtime/package layers and account/model/settings/conversations remain. [Exact coverage and remaining backend labels](execution/UI-COH-01.md#native-backend-system-copy-verified--2026-12-03). This is not all backend or callback visual acceptance.
- Stock backend identity now uses canonical Camus defaults in58 reviewed files/79 exact expressions, preserving native prompt algorithms, custom personas and learner content. Five adapter tests,35 original prompt/language/subagent tests, real isolated native prompt assembly, productionc2a779d897 and exact restored-data API-only maintenance pass. [Scope and remaining backend/export labels](execution/UI-COH-01.md#stock-backend-identity-refinement-verified--2026-12-03). This does not close work-order1.
- Saved Reading UI adds27 saved-data states/seven sizes, original PDF/collection/conversation creation/readback, native Companion draft/panel/focus/menu and both light palettes;265 measured runs/minimum4.73/zero failures. Original draft persistence is retained. [Exact coverage, recovery and remaining states](execution/UI-COH-01.md#saved-reading-ui-refinement-verified--2026-12-03). Remaining backend labels and emitted exports still require verification.
- Saved Classroom UI now has a separately installed bounded increment:26 saved-course states/nine sizes, original choice submission/report/SPA reopen, opaque HTML, responsive drafts, keyboard controls, presentation/return and light palettes;515 measured runs/zero failures. The full95-route/220-state core regression is retained with exact image/input differences recorded. [Evidence, limits and21-family dynamic ledger](execution/UI-COH-01.md#saved-classroom-ui-refinement-verified--2026-12-03). Remaining backend labels, emitted exports and saved/runtime variants keep work-order1 open.
- The expanded default UI audit now passes95 routes/220 states, source branding/asset review,117 contrast captures/4,172 text runs and native control/state regressions. [Exact scope and remaining states](execution/UI-COH-01.md#expanded-default-ui-and-system-branding-audit--2026-12-03). This is not all dynamic UI, all provider/runtime execution or whole parity.
- The original bounded Chat drawer/header/selection/branding defects are corrected and production b63ab9e11a passes six windows plus active phone states, notes/resize/side-chat/files/skill bindings, three palettes/234 measured text runs(minimum5.14), native continuity/readiness/context/material/CAS regressions and actual-data image rollback. [Exact coverage/remaining states](execution/UI-COH-01.md#production-refinement-verified--2026-12-02). Owner visual review is pending before another new screen; the remaining product-wide control/state/branding audit stays active.
- The bounded Settings increment [SETTINGS-SYNC-01](execution/SETTINGS-SYNC-01.md): explicit Chat/Classroom targets, native option preservation, drift/readback and safe restore history. Source270 gateway tests(one original skip) and75 Shell tests pass. Production e562c2da9e passes both-engine actual writes/options/conflicts/restores, five widths, three palettes/183 text runs(minimum4.77), and the original continuity/readiness/context/material/CAS regressions. Eight-volume no-egress upgrade/restart/image rollback and safe Shell/Gateway-only installation pass. Full canonical fields/service operations/lifecycle remain open.
- Continuous frame/navigation, many native draft/history/stream/expiry states, native file transports and selected-context/reference contracts are installed. One real ChatGPT reply and bounded Socratic/read_skill acceptance have saved/reopened evidence. Preserve the existing account and gpt-6.2-sol selection; no new real model turn is required for this Settings increment.
- All118 whole parity rows remain open. Package readiness is not configured execution; metadata lookup/persistence is not a shared picker/index or native material delivery; a common Settings sidebar is not complete canonical configuration; one skill turn is not a complete Skills system. Private source/data backups and rollback records remain separate from public source.

**Current work order · 2.** On 2026-12-12 the owner directed work to unified Settings, providers and native execution. Keep the existing UI engineering evidence, open visual review and G2 decision. Preserve the controls, data and engine-specific capabilities on every change.

Stage1 foundations are complete within their recorded scope. Stages2/3/4 and Skills inventory preparation remain active; Stage7 coherence/accessibility work is active across those increments. Whole journeys and final operational acceptance remain pending. No percentage is inferred from test counts.

## Work order

### 1. Baseline the whole remaining product, then close the current continuity/UI defects

Resume S2-02/03 with cross-cutting S7-01/03. Preserve and identify source/images/data/rollback before changes. Reconcile all118 requirements and32 tasks with actual native implementations, merged entry points, dependencies, authoritative stores, permissions and execution evidence. Inventory every route family and its controls, including advanced native routes and conditional states; record measured coverage rather than counting a route label as a tested feature.

First reproduce the supplied Chat defects on the actual production build in an isolated browser. Correct drawer/sheet containment, wide-screen chat resizing, narrow-screen behavior, close/Escape/focus/resize, selection-toolbar text/actions and redundant skill-control placement. Keep activity, files, tasks, previews, notes and native side chats fully usable. Check navigation between Chat/Settings/other sections within the same engine as well as across engines. No user desktop control is authorized.

Apply Camus Station's name/logo and common interface copy throughout system-owned pages, dialogs, tooltips, errors, empty/loading states, titles/icons and locales. Preserve required license/attribution records, provider/model names, technical identifiers, native data and learner-authored/generated content. Avoid global replacements that rewrite user content or break native lookups.

**Exit:** the reproduced defects have failing-before/passing-after checks and reviewed production captures; the relevant controls work and remain discoverable, no header/dock overlap or duplicate competing navigation, no lost drafts/advanced features. Remaining route/state audit entries stay explicitly open.

### 2. Complete shared Settings, providers and the native execution paths

Validate the [learning prerequisites](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#work-2--establish-prerequisites) for actual native imports, service routing and profile controls.

Close S3-02 and S4-01/02/03 with the same UI gates. One purpose-led Settings/search hierarchy and coherent scope/save/validation/conflict/readback/retry behavior configure both engines. Map every native field/advanced option, preserve unknown values, locks, task overrides, inheritance and original service choices. Avoid independent settings the user must reconcile.

Finish actual routing for all8 Tutor service categories and21 Classroom role slots: text/research/planning, per-task models, embeddings/retrieval, search, speech, images/video and other native roles. Retain the official ChatGPT connection alongside local/API/OpenRouter and existing native providers. Validate capability support before starting work; preserve tool/history/stream behavior. Test refresh/expiry/revoke/cancel/consent/limit/offline/fallback/switch paths. Diagnose the selected provider correctly; a gateway/account failure must not instruct the user to start Ollama. Historical failed turns remain historical; never rewrite transcripts to imply success.

Execute the native capability matrix, beyond package imports: parsing/OCR/indexing/retrieval, Book compilation, learning tools, voice/media/video/animation, agents, channels, exports and original CLI/SDK/desktop/deployment modes. Reuse working engine behavior and contained execution. A capability needs at least one real supported configured execution path and native option/contract coverage. Missing external credentials/services/license decisions get a precise prerequisite and setup/recovery path; the corresponding acceptance remains open rather than becoming a mock-success claim. Do not request already approved dependencies again.

**Exit:** every mapped capability has direct evidence, correct routing/readback and useful recovery; no lost advanced option or leaked credential. A menu, model list, configuration badge or synthetic response alone cannot close a capability.

### 3. Complete composed study context and shared materials/state

Required learning acceptance covers L1–L4 and L6–L8 in the [Library and learner design](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#implementation-sequence). Include the chapter-level and conversation-level restrictions, corrections and opt-out in both runtime adapters.

Close S3-01/03 and the S6 foundations. Finish both-engine workspace/project/course/conversation/goal/preferences/material context, actual actor/resource grants and per-tab/running-job captured state. Extend the installed ordered intent into explicit verified native input delivery: choose/import/upload once, retain source identity/version/provenance/citations, create traceable required native derivatives and return outputs to one discoverable index. Resolve source changes, deletion, permission loss, duplicate identity and concurrent edits explicitly. Never silently broaden to General/all resources or make a second writable source authority.

Connect original Memory/Mastery, task board, plan, calendar/review and meaningful progress/history through verified idempotent events. Keep educational progress distinct from transient agent working memory and plan checkboxes. Complete the reviewed Home-plan field mapping/journal/backup/rehearsal and obtain its existing migration decision before any conversion; preserve unsupported title/timestamp data and refuse destructive rollback over later edits. No silent native/browser format migration.

**Exit:** authorized context/materials survive all relevant entry points and recovery states, are actually consumed by the selected native workflow and lead back to saved outputs/progress. Discovery/read-only metadata alone is insufficient.

### 4. Finish one centralized Skills system

Apply [the teaching layers](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#how-a-learning-turn-works) in both runtimes. L9 requires ordered method composition, learner overrides and recovery.

Complete all S5 tasks. One installation/identity/version/permission/enablement authority covers built-in, native and imported skills in Hub, Chat, Classroom, agents and channels. Resolve collisions and reconcile native writes/pickers; users must not manage separate inventories or duplicate installation. Preserve every native skill mode.

Finish discovery and all specified import paths; launchers/forms/composer/typed commands; install/update summaries/rollback/removal; builder/export/save-chat; native CLI/API/other-agent sync/scheduling; progressive loading, questions, tools/subagents/MCP/plugins/hooks/path/config/rule compatibility. Run scripts in the contained non-root runner, with original network/permission policy, no secrets and opaque sandboxed HTML/Reply/Copy behavior. Keep up to3 ordered active/paused conversation skills, visible state and continuity through restart/compaction/model changes.

Finish the complete Socratic diagnostics/practice/skill-map/review/assessment, Book study ingest/compile/query/quiz/review/compare/questions/status, and HTML/page/Reply/Copy/Pages/always-on workflows. Execute documented usages, not just install manifests. Maintain the50+ skill corpus: >=90% Full/Adapted, >=90% documented usages overall,100% for all3 starters. Native advanced skill behavior is retained rather than relabeled as bloat.

**Exit:** one installed skill works in every applicable surface without another library, all thresholds/permissions/continuity pass and original modes remain accessible.

### 5. Finish and verify all three connected learning journeys equally

Require L5, L10 and L11 in the [learning ledger](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#acceptance-ledger), including actual course input, source-linked outputs and opt-out. All three journeys have equal priority.

Complete S6-01/02/03 and all of S6-04/05/06:

1. Book/PDF → study chat → generated lesson → quiz → saved/reopened learning progress.
2. Question → research → classroom → practice → saved/reopened outputs and progress.
3. Subject/course workspace → materials → ongoing tutor → study plan → saved/reopened state.

Include Teach as classroom and return links, original classroom agents/discussions, slide/canvas/outline edits, quizzes/PBL, relevant advanced tutoring/reading/notes/retrieval features, citations and native exports. Respect every A1–A37/B1–B27 requirement beyond these representative journeys. Each journey includes direct entry, ordinary navigation, Back/Forward, source scope, edits, slow/error/disconnected conditions, cancellation/retry, reload/restart and applicable model switches. None is a preferred demo or substitute for the others.

**Exit:** all3 run end to end on actual configured engines with saved outputs/state, useful recovery and the same Camus presentation; remaining parity rows still need their own evidence.

### 6. Complete shared discovery and the final interaction/visual sweep

Include the Library, learner controls, citations and linked review actions in L12 discovery and visual checks.

Close S7-01/02/03/04 across **every** feature and dynamic state, including tools, reading/annotation, editors, diagrams, tables, code, terminals, output viewers, agents, classroom and all menus/dialogs. Complete real context-aware global search/commands/history/outputs and configurable shortcuts/conflicts. Use consistent vocabulary, breadcrumbs, scopes and language; consolidate truly equivalent entry points while preserving distinct native functions and advanced access.

Verify live appearance/custom-theme/background/editor controls across both engines, dark/light/forced-dark and no-background cases, reduced transparency/motion and contrast preferences. Use restrained purposeful transitions for navigation/panels/loading/scroll; avoid animation bloat or animating blur radius. Check keyboard/focus/Escape, zoom, touch, wide/narrow/short windows, resizing/orientation and performance with the real shared material system.

**Exit:** production1440×900 evidence and rubric >=17/20 with no zeros, AA contrast/keyboard/accessible fallbacks, appropriate additional sizes/state captures and applicable owner visual acceptance. These same checks apply during earlier increments; this sweep catches cross-feature inconsistencies.

### 7. Complete operational/security/upgrade acceptance

Include L12 restoration of materials, permissions, profile corrections, opt-out and review state.

Close S8-01/02. Verify one-action startup and service readiness; durable jobs, cancellation, safe retries/unknown outcomes, idempotency, interruption and recovery. Rehearse current full-profile backups/restores and original upstream upgrades, including browser/native state preservation. Keep current source and deployed-image evidence distinct. Verify original standalone modes and Windows/Compose behavior.

Run current upstream baselines and security/advisory/license checks; retain auth/owner/CSRF/revocation/SSRF/CSP/sandbox/hostile-skill boundaries, secure file delivery and no credential/learner-data leakage. Existing approvals persist; new uncovered concrete gates are handled at the affected boundary. Telemetry/automatic updates and public distribution remain gated.

**Exit:** recoverable operations are demonstrated on the complete current build, with no critical data/security/regression defect and a tested rollback; blocked prerequisites are identified truthfully.

### 8. Close all118 requirements and the final review

Require recorded L1–L12 evidence in addition to the 118 original parity checks. Keep ordinary-chat personalization outside automatic rollout pending the owner's decision.

Close S8-03/04 only after each requirement's native preservation, merged entry point, configured operation, UI/interaction states, recovery and evidence are recorded. Repeat all3 journeys on the final installed candidate. Finish operator/Windows/Compose/upgrade/backup documentation and applicable visual/G2/release reviews. Source pushes remain authorized to the project repository; do not merge or publish binaries automatically.

**Exit:** every requirement and task has acceptance evidence and applicable owner approval; no open critical defect, omitted native feature or unverifiable success claim. Otherwise report the precise remaining items and continue the plan.

## Task register

Completed means the task's recorded bounded acceptance passed, not all features in its stage. Active/pending tasks retain every original obligation. [Requirement-to-task index](execution/requirements.json) remains unchanged.

| Task | Stage | Required outcome | State |
|---|---|---|---|
| S1-01 | 1 | Source/configuration/server-data baseline and verified recoverable backups | complete |
| S1-02 | 1 | Repair broken deployed entry points and runtime configuration divergence | complete |
| S1-03 | 1 | Complete native feature/route/runtime inventory and118-requirement trace | complete |
| S1-04 | 1 | Rehearse isolated original-data restore and image rollback | complete |
| S2-01 | 2 | Reuse valid sessions with host/CSRF/revocation/replay boundaries preserved | complete |
| S2-02 | 2 | One persistent application frame; correctly contained native screens, drawers, dialogs and menus | active |
| S2-03 | 2 | Retain drafts, scope, selection, scroll and running work through navigation/expiry/reload/restart | active |
| S3-01 | 3 | Complete both-engine composed context, source grants, captured material versions and runtime projection | active |
| S3-02 | 3 | One lossless Settings/configuration system with scopes, search, validation, drafts, conflicts and readback | active |
| S3-03 | 3 | Native data authorities, explicit reversible Home-plan mapping and connected learning state | active |
| S4-01 | 4 | All native modules, services and original standalone/deployment modes executable | active |
| S4-02 | 4 | Complete provider/capability/task routing, connection lifecycle and real configured acceptance | active |
| S4-03 | 4 | Every original tool/parser/index/retrieval/media/agent/channel capability retains a tested merged path | active |
| S5-01 | 5 | One Skills installation/version/permission authority and reconciled native inventories/pickers | active |
| S5-02 | 5 | Complete Hub discovery/install/update/rollback/remove/launch/build/export/save-chat and outputs | pending |
| S5-03 | 5 | Contained runner, compatibility, tools/commands/plugins/hooks and sandboxed HTML/Reply bridge | pending |
| S5-04 | 5 | Full Socratic/Book/HTML workflows; up to3 ordered skills; restart/compaction/model-switch continuity | pending |
| S5-05 | 5 | 50+ skill corpus and every documented usage; >=90% corpus/usages and100% starters | pending |
| S6-01 | 6 | One source-qualified materials/output index; upload-once reuse, derivatives, provenance and citations | pending |
| S6-02 | 6 | Teach as classroom and return links preserve actual materials/conversation/study context | pending |
| S6-03 | 6 | Verified idempotent learning events connect classroom/practice to Memory/Mastery/plan/calendar/Home | pending |
| S6-04 | 6 | Book/PDF → study chat → lesson → quiz → saved/reopened progress | pending |
| S6-05 | 6 | Question → research → classroom → practice → saved/reopened outputs | pending |
| S6-06 | 6 | Subject/course → materials → ongoing tutor → study plan → saved/reopened state | pending |
| S7-01 | 7 | Camus branding/materials/typography/controls and every loading/empty/error/overlay state | active |
| S7-02 | 7 | Real shared search/history/outputs/commands; shortcut editing/conflicts; coherent vocabulary/language | pending |
| S7-03 | 7 | All-state responsive/zoom/keyboard/contrast/theme/performance and restrained motion acceptance | active |
| S7-04 | 7 | Production visual evidence/rubric and applicable owner review, preserving advanced access | active |
| S8-01 | 8 | One-action startup, readiness, durable jobs, cancellation/retry/idempotency and recovery | pending |
| S8-02 | 8 | Full restore/upgrade rehearsal plus advisory/license/auth/SSRF/CSP/hostile-skill/secrets checks | pending |
| S8-03 | 8 | Current native baselines and all118 merged-build requirements plus all3 real journeys pass | pending |
| S8-04 | 8 | Windows/Compose/operator documentation and applicable visual/G2/release review | pending |

## Mandatory acceptance for every increment

1. Name the user problem, affected native capabilities/entry points, authoritative state/grants, dependencies and exact acceptance scenario before editing. Include the relevant [owner critiques and quality gates](execution/quality-gates.json).
2. Reproduce the actual failure or missing path; use isolated real production components/APIs and synthetic data for repeatable tests. Inspect screenshots and layout/contrast/focus measurements. Identify what is untested; do not infer whole-screen correctness from a few samples.
3. Fix the root integration/presentation problem in the smallest first-party adapter/shared component. Preserve native state/advanced functionality; record unavoidable native patches and existing budget/gates. No hiding a capability to make a test pass.
4. Exercise each relevant control to its real effect, including open/close/selection/validation/save/readback/cancel/retry and conditional empty/loading/error states. A click handler, HTTP200, imported module or visually present button is insufficient.
5. Check [how this feature affects Home](#how-home-evolves-with-each-feature). Verify Camus materials/branding/vocabulary, no duplicate competing controls, responsive geometry, keyboard/focus and readable light/dark/inverse/portal states. Exclude learner content, teaching canvases and required attribution from branding replacement. All modified controls remain discoverable and operable.
6. Run appropriate focused/contract/production/native regression checks; record synthetic versus real provider evidence honestly. Test source/version/grant loss, stale conflicts, navigation/reload/restart/cancel where relevant. Recheck after changes; do not repeatedly run unrelated suites without reason.
7. Complete applicable visual review and off-owner upgrade/restart/rollback before installing exact tested images. Preflight running work, preserve account/model/settings/conversation IDs/volumes/browser data, retain new private snapshots and rollback. No direct desktop control; use isolated headless tests/read-only diagnostics.
8. Record measured coverage, source/image/results/limitations, update task/requirement status only to proven scope, commit/push a green source checkpoint, verify CI and offline source recovery. Keep private captures/logs/data local under current publication restrictions.

### How Home evolves with each feature

Home should answer three questions. What can I continue? Which materials am I using? What needs my attention next? The current layout can change as those answers change. For each feature, record the useful action it adds or improves on Home, or why the existing surface already covers it. Prefer updating an existing entry over adding a permanent panel.

| Work order | Home behavior to verify as capabilities become available |
| --- | --- |
| 2 · Execution and providers | Surface an actionable state on the affected material or session when processing blocks study. Open the real job or recovery control. Verify that success clears the state and a failed job never appears ready. |
| 3 · Library and learner profile | Resume the authorized book, passage or collection at its saved position. Restore the selected sources for that session. Keep profile details private and respect corrections and opt-out. |
| 4 · Skills | Reopen the original conversation or classroom with its saved teaching choices. Each session appears once even when several skills apply. |
| 5 · Learning journeys | Connect a saved result to the next useful action, such as revisiting a passage or resuming an exercise. Explain a suggested review and let the learner accept or dismiss it. Reuse an existing task or calendar entry when one is already linked. |
| 6–8 · Discovery and acceptance | Recheck the whole composition as features accumulate. Consolidate duplicate routes, keep specialist controls reachable in their tools and verify that the displayed work survives reload and recovery. |

Use the authorized native record for every entry. Verify the destination, return path and refresh after progress, deletion, permission loss and workspace switches. Keep unavailable or empty sections compact. Opening Home must not start paid work or send learner material to a provider.

For visible changes, exercise a fresh workspace, an empty Library with many sessions and one task, and a populated Library with long titles and active work. Check wide and narrow layouts, keyboard access, bright backgrounds and both theme modes. Record what changed, what was tested and what remains open under UX14 and UX15. These are acceptance criteria for future work.

## Current next ticket: S3-01 — bounded native ingestion

Continue [Interrupted lessons and independent workers](execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#interrupted-lessons-and-independent-workers--19-december-2026) in Work 3A. Rehearse losing a service mid-job and a learner explicitly reopening a paused draft with renewed access. Extend source policy and prior-answer provenance to conversation-specific material sets, long works, registered Knowledge and claim-level citations. Continue difficult captions and reading order. Keep L1–L4 open until both engines and the negative cases pass.

### Separate Work 2 acceptance

The owner directed local development to proceed while [external checks](execution/SETTINGS-ROUTING-02.md#remaining-configured-checks) are tracked independently. Retain the [field map](execution/SETTINGS-FIELD-MAP.md), four-job browser, embedding, relay, storage and restart regressions. Keep the Chat telemetry gap explicit. Both short ChatGPT allowances are spent. Scope B is a separately capped synthetic saved learning workflow. See [live test approvals](execution/SETTINGS-ROUTING-02.md#live-test-approvals) before any new external use. Actual host setup with missing images, a distinct release pair and conditional terminal coverage remain open.

## UI-COH-01 — review existing-screen UI and branding

The existing-screen engineering pass is complete for the reproduced defects. UI-COH-01 awaits visual review of the private comparisons in `docs/qa/2026-12-12-conditional-ui/REVIEW.md` and `docs/qa/2026-12-12-learning-ui/REVIEW.md`. Retain the current layout and preserve native behavior unless review identifies a specific correction. Reopen this pass for a reproduced visual or control regression. Keep the visual gate before any new screen. The remaining service and interaction variants stay in the 21-family ledger and follow their owning work orders. The next functional order covers shared Settings, providers and native execution. The Library and personal teacher remain required in orders 2–8.

Historical checkpoint of 2026-12-02 · the Shell9d0252d5 Chat refinements are retained in the current Shell8d12f00d; the original bounded drawer/selection/General-branding defects plus native header Skills, phone menus/errors, notes/resize/side-chat/files and three-palette contrast pass in production b63ab9e11a with preservation/rollback. See [coverage and remaining states](execution/UI-COH-01.md#production-refinement-verified--2026-12-02). This earlier run covered only Chat. See the December 12 evidence for the later cross-product pass.

Tasks S2-02/S2-03/S7-01/S7-03. Owner critiques UX01–UX07/UX10–UX13/UX15. Reproduce the reported drawer/toolbar/redundancy/branding defects; inventory every related native control and state; correct header/pane containment and inverse foreground semantics; consolidate skill controls through the native header/skill entry points without feature loss; replace system-owned upstream branding. Test drawer resize/close/Escape, previews/files/notes/side chats, selection actions, same-engine and cross-engine navigation, theme/viewport changes and accessibility. Present actual production review evidence; continue unaffected functional work if visual review is pending.

Owner correction2026-12-03: return to step1. The Settings increment is installed but does not close the unfinished UI/branding audit. Complete the source-wide system-copy/assets inventory and production route/state/control audit across both engines, fix observed defects and retain an explicit acceptance ledger. No claim that all UI defects are fixed from sampled states; no move to new functional work or a new screen while this audit is unfinished. Existing native functions/technical IDs/required attribution/learner content remain protected. Settings/provider lifecycle and steps2–8 remain in scope after this prerequisite. Do not reconnect or change the owner's saved account/model.

## Resume and source-of-truth rules

Read AGENTS, this plan, current STATUS, parity/quality ledgers and the next task's source/ADR. Verify installed state against evidence and preserve unrelated work. STATUS is the chronological checkpoint log, not a second work-order document. Each update keeps this plan current instead of prepending conflicting historical “latest” plans. Run `python deploy/check_execution_plan.py` before handoff; it must retain118 requirements,32 tasks, all3 journeys and all recorded critique gates. Existing source/data/license/visual/G2/release decisions remain in force; only request a concrete new decision when actually needed, after completing the reviewable result.
