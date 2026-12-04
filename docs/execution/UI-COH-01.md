# UI-COH-01 — product-wide UI, controls and branding audit

State: active, with the bounded Chat/default-UI/saved-Classroom/Reading/stock-identity/export refinements below installed and verified. Current: Shelld16a2abd, Classroom2f6a2a4c, APIe73624c4, Gatewayfd075e2b; older image-specific sections are historical checkpoint evidence. Full related-state/product-wide audit and owner visual review remain. Follow the consolidated [execution plan](../EXECUTION-PLAN.md) and [quality ledger](quality-gates.json). Tasks S2-02/03 and S7-01/03; all118 requirements remain.

## Observed owner defects

1. Activity/viewer panel crosses Camus header and first-party Skills controls. Native chat must reserve usable space on wide windows and provide a coherent contained sheet on narrower windows.
2. Selecting assistant text exposes a blank white action surface. Text/icons/actions must remain visible and functional in all supported palettes.
3. A separate generic Skills strip/legacy history competes with the native chat controls. Present one understandable skill-control location while retaining keep-active/pause/resume/end, history and original native skill/tool behavior.
4. System-owned upstream branding remains visible in native sections; replace it with Camus Station while retaining technical IDs, learner content, actual provider names and required attribution.

## Source findings to verify in the production browser

- Native SessionViewerPanel uses a viewport-fixed dialog; the shared frame places native content below its own chrome. FilePreviewDrawer and all other fixed/portaled surfaces need the same boundary audit.
- Native SelectionActions and other inverse controls use foreground fill/background text; the shared skin sets background transparent. Check computed foreground/alpha, actual text/icons, contrast and each action, including body portals.
- The current Skills mount is a separate fixed root with an extra native-top reservation. Evaluate the original PageChrome action-slot extension for a single native header location, preserving all state/providers and mobile behavior.
- ContinuousRoot updates its chat-bar attribute on engine changes; verify same-engine Chat/Settings transitions and any stale spacing.

These are source hypotheses plus owner screenshots, not proof of a working fix. Native source and model/provider configuration remain untouched.

## Baseline and acceptance procedure

Use exact installed production images and an isolated authenticated fixture/browser. No owner desktop mouse/keyboard/navigation and no new real model turn. Record failing-before geometry/style/control observations, then require zero defects in acceptance mode after the fix.

Check1440×900,2560×1440,1024×768,768×1024,390×844 and1440×640; ordinary resizing/zoom/orientation; dark/light/forced-dark and no-background cases; keyboard/Escape/focus/reduced motion/transparency. Measure drawer/header/dock/native-pane bounds and wide-chat reservation. Exercise Activity open/close/resize, files/previews, notes, original side chats and selection actions; cover each original capability without hiding it. Preserve native state and frame/history through Settings and cross-engine round trips.

Branding checks cover system text/labels/tooltips/titles/icons/errors/locales and preserve original learner/code/generated-content/attribution boundaries. Audit equivalents versus distinct native functions before consolidating controls. Every untested control/state stays open.

## Product-wide follow-through

Apply the same state/control inventory to Settings and Appearance; Skills/agents; Reading/Books/Knowledge/materials; Classroom creation/playback/editing/agents/PBL; tools/terminals/files/exports; plan/calendar/memory/mastery; search/history/commands and recovery. Each of the118 feature rows keeps its own native/merged acceptance. This ticket closes only its directly exercised states, never the whole UI from a sample.

Production captures/rubric and applicable visual review are required before advancing new screens. Private captures/logs remain local. Record exact source/image, observed failures, passing tests, preserved capabilities, remaining cases and tested rollback before installing a change.

## Executed baseline — 2026-12-02

Production fixture **1bcb70050d**, exact installed Shellb3e1e528/Gateway74b5f9f3 and full APIb17fc685/25 modules, reproduces25 failing observations in8 categories across6 sizes:

| Observation | Count |
|---|---:|
| Viewer crosses shared header | 6 |
| Viewer exceeds native workspace bounds | 6 |
| Viewer crosses first-party skill controls | 5 |
| Wide composer extends under viewer | 1 |
| Back-to-conversation control obstructed | 1 |
| Selection actions have fully transparent foreground | 4 |
| Visible upstream product branding in General settings | 1 |
| Chat spacing state remains on same-engine Settings | 1 |

Read aloud, Add to chat, Ask Dito and Ask someone else each compute rgba(0,0,0,0); the actual captured selection toolbar is blank. The drawer screenshot reproduces the owner's overlap. Back-to-conversation is obstructed; keyboard Escape is the baseline escape path, not proof that the obstructed button works. General still contains “configure DeepTutor.” These are observed defects, not completed fixes. Initial core-runtime probe abcf585f1a stopped at the obstructed close interaction; the full25 repeat records the obstruction and continues via the original Escape behavior.

Original native stream/reopen/drafts/Settings/readiness/history/context/CAS and material/file/Reading/Book/Knowledge regressions pass alongside this **failing UI baseline**. Zero cross-engine document requests/SSO/page errors; fixture resources removed and every pre-existing container/volume retained. No real model turn or owner UI/data/configuration change. Captures/JSON/logs remain local. The baseline mode deliberately records failures; acceptance mode asserts zero findings and cannot accept this build.

The baseline above is historical. The bounded refinement below supersedes its installed-state statement; untested controls/states remain open.


## Production refinement verified — 2026-12-02

Installed **Shell9d0252d551c9b6d256f6fe7bde9b73670f41fa6615ce00e9c3d987dea4acce8a**, retaining Gateway74b5f9f3/full native APIb17fc685 and every other runtime container. No native source patch, dependency change, model/default/account/credential change or data-format conversion. All118 requirements and all32 tasks/three equal journeys remain.

First-party PageChrome extension reuses the original provider/portal identity and original header children; persistent skill controls now share that header instead of a separate fixed strip. Actual native binding attach/pause/resume/end and list/draft return remain. Header-aware contained sheets retain native resize/tabs/close/Escape, reserve the wide conversation column and overlay coherently on narrow windows. File/activity surfaces and tooltips share Camus materials; inverse labels and selection use explicit semantic ink. Closed sheets leave the keyboard focus order. Phone headers wrap rather than clip; menus and retry errors fit the workspace. Skill metadata has an in-place retry rather than reload instructions. Locale-owned display values rebrand before interpolation, preserving lookup keys, code/URLs/native IDs and learner data; full hardcoded/error/logo/locale branding audit remains open.

**Actual production b63ab9e11a:** zero findings in the original drawer/selection/General-branding checks across six window sizes; active Skills/header/menu/sheet at320/390px; native menu Escape/focus and retained underlying viewer; injected direct-entry metadata503→real successful readback/retry with no reload and unchanged main draft; reviewed starter attach/pause/resume/end; original note create/save/native readback/reopen; pointer resize; selected passage add/remove and side-chat open; pre-send attachment peek/two sizes/exact-byte download/Escape/remove. Every original header action remains. Selection actions use a Camus label; internal responder identity is retained.

Graphite/Daylight/Paper were selected through canonical Appearance controls and restored. Drawer text minima5.97/7.44/6.46 and toolbar-state minima5.14/5.37/5.16:234 sampled text runs, zero failures. This is focused screenshot-sampled text contrast, not complete WCAG acceptance. The meter now distinguishes selected ink and masks selected glyphs; standalone real-Chromium regression q0H6s9 has2 runs/minimum6.28. Earlier apparent Paper failure used normal paragraph ink against the selection background and left selected glyphs unmasked; it is retained as a failed measurement attempt, not hidden or claimed as a product fix. Early selectors also needed rendered translation labels and exclusion of retained side-chat inputs; no dead native-note claim is inferred from those test failures.

Alongside these cases, original actual native transport/reopen/drafts/Back/Forward/Settings/readiness(8 Tutor services/21 Classroom roles)/context/CAS/material/file/Reading/Book/Knowledge regressions pass. Zero cross-engine document requests, SSO handoffs or page exceptions. All disposable containers/networks/volumes are removed and pre-existing resources retained. UI actions make no real model call; native transport acceptance uses the explicitly synthetic provider. Previous real ChatGPT/read_skill acceptance is historical and was not rerun or relabeled.

**Checks:** Shell75 pass; three branding regressions are included; execution checker retains118/32/3 journeys/15 critiques/8 gates. Exact no-network production build uses the established frozen native assets/action manifest. Existing upstream source/suites and Gateway image remain unchanged; no full upstream-suite rerun is claimed for this first-party UI increment.

**Preservation:** eight-volume original-data clone, exact Shell9d0252d5/Gateway74b5f9f3/full25 upgrade, restart and older-image rollback all pass without egress. Separate clone receipt preserves earlier backup evidence. Shell-only live preflight/install retains saved connections/learning default, original native settings/all-workspace conversation IDs,25 ready module packages, volumes and the other9 runtime container IDs. New private encrypted-vault/current-metadata snapshot and exact image-only rollback remain. No direct owner desktop/browser control or QA-artifact publication.

Private captures/review: docs/qa/2026-12-02-ui-coherence/REVIEW.md, agent rubric17/20/no zeros. Owner visual review is pending; no new screen was started. No whole task/stage/parity row is closed from these samples. Remaining file/audio/other-responder/quiz/GeoGebra/subagent/live-job/forced-dark/zoom/full keyboard/performance states and product-wide branding/coherence remain, alongside canonical Settings/providers/material input delivery/central Skills/all three journeys/operations in EXECUTION-PLAN.

### Reproduce this bounded profile

Use the existing pinned continuous/native-personal build assets and exact matching native action manifest; build the joined frontend using deploy/prepare_continuous_context.py and its generated Dockerfile with the recorded local base images. Cache the already-approved immutable starter using `.venv-deeptutor/Scripts/python.exe -B deploy/tests/cache_reviewed_ui_skill.py`; its source/notice Git blobs are verified, and the fixture runtime has no egress. Set DIRECT_WORKSPACE_UI_CHECKS, CONTINUOUS_NATIVE_CHECKS, CONTINUOUS_OWNER_ADMIN_CHECKS, CONTINUOUS_FRONTEND_CHECKS, CHATGPT_RECOVERY_UI_CHECKS, CAPABILITY_READINESS_CHECKS, MATERIAL_RESOLUTION_CHECKS, MATERIAL_CATALOG_CHECKS, MATERIAL_SELECTION_CHECKS, CONTEXT_RESOLUTION_CHECKS and SELECTED_CONTEXT_CHECKS to1; UI_COHERENCE_CHECKS=acceptance, UI_COHERENCE_RETRY_CHECKS=1 and UI_COHERENCE_MOBILE_CHECKS=1. Run deploy/tests/check_combined_native_sso.py. Modes/optional expansions are recorded in the acceptance receipt; a baseline run cannot pass acceptance. Run `node apps/shell/scripts/check-contrast-selection.cjs` for the independent meter regression and `node --test apps/shell/tests/*.test.mjs` for first-party units. Private captures/logs are not source publication artifacts.

## Expanded default UI and system branding audit — 2026-12-03

**Work-order step1 remains active.** The previous scoped Settings increment did not complete the product-wide UI audit. This checkpoint expands coverage; it does not close every state, task, journey or parity requirement.

### Implemented and preserved

- A reviewed build-time inventory covers 92 native frontend files: 49 direct presentation literals, 79 translation templates, 23 preserved technical references and one built-in starter module. Lookup keys, URLs, native IDs, learner names/files/content and legal attribution stay intact. English fallback templates are supplied before interpolation; localized spaced names are handled too. The original source trees remain unchanged.
- Known built-in skill prose and six exact native metadata templates are adapted only for display. User/admin/imported skill content, tool schemas/options/parameters/IDs and native model instructions are preserved. Sixteen legacy stock logo paths serve canonical Camus assets at the root and both native asset prefixes.
- Native controls receive names from their existing localized labels, including icon-only tooltips, search, phone modality tabs and dialog controls. Labels are linked before a hidden/fading form opens; existing names and values and learner-authored content are not rewritten.
- Original custom modal focus/Escape behavior is completed. Visible native modal layers cover the shared chrome; an invisible retained native portal cannot globally hide the header. Same-engine and cross-engine Settings intents preserve the requested section, close retained Settings on a plain Classroom return and explain unavailable original runtime sections.
- The native folder dialog retains its name, validation and pending creation in its stable Home parent while the original responsive library container remounts. The original validation/create/dismiss callbacks and fallback behavior for other callers remain. A held real POST verifies both resize directions and Enter cannot duplicate the submission; native create/readback/delete completes.
- Native pages share the controllable glass and stronger semantic ink. Calendar outside dates, progress/count text, administrative surfaces, capability tabs, focus borders and small advanced-settings text are readable. The capability bar wraps at available widths. The original fixed teaching canvas keeps its dimensions inside a local scroller. No package, native source, persisted format, provider default or account connection is changed.

### Actual acceptance

Production **53aec94639**, Shell **ea81ecbf117420af05b439f19090aecdaf695b863c148c46172eec6dec48a7fe**, unchanged Gateway **fd075e2b** and full native API **b17fc685**:

- **95 unique default static/Settings destinations; 220 captured states; zero recorded findings.** Entry/narrow views use 1440×900 and390×844; original dialogs, built-in skill details and the mode menu are exercised. Daylight/Paper also cover Reading, Tools, token-plan Settings and administration at both widths. Every visible control is inventoried; this is not a claim that every possible action was clicked.
- Original native streamed synthetic transport/reopen/drafts, Back/Forward, unsaved Settings, capability readback, scoped native uploads/files/Reading/Book/Knowledge, context/revision/material intent and permission regressions pass. The original Chat drawer, notes, resizing, side chat, selected-text actions, file peek/download, Skills and320/390px menu/error states pass across their six recorded windows and three palettes. Zero cross-engine document requests, SSO handoffs or page exceptions.
- Shell **84 tests pass**; source audit and LF/CRLF adaptation guards pass. Isolated Linux84-test execution and the original baselines are retained; final source CI is recorded after publishing the checkpoint. Real Chromium regressions verify selected ink, currentColor, clipped/closed/covered text, native modal sampling and labels before fade/hidden forms open. No new dependency: CI reuses the native lockfile's exact Apache-2.0 TypeScript5.9.3 compiler/integrity.
- The default route/state audit samples **4,010 text runs across111 captures, zero contrast failures**. Additional Chat palette captures are measured separately in the same production receipt. This is focused screenshot-sampled text contrast, not complete WCAG certification.
- Screenshot review caught the contaminated earlier light-theme captures, an invisible open retained portal, the responsive folder state loss and an animation-dependent label association. Those failed attempts stay private; only the corrected final run is acceptance. Private review rubric18/20, no zeros; no new owner visual approval is implied.

### Installation, recovery and remaining coverage

Eight original-data volumes pass the no-egress baseline, exact new-image/full25 upgrade, restart and older-image rollback, with native identity/settings/account/model/conversation identifiers and durable material metadata preserved; all clone resources are removed. A fresh private encrypted-vault/native-metadata/session-ID snapshot precedes the **Shell-only installation**. The account, gpt-6.2-sol selection, all workspace conversation IDs, native settings, volumes,25 ready module packages and other9 runtime container IDs remain unchanged. No real model turn or owner desktop/browser control.

The exact rollback and private receipts are retained separately from public source. Source push, CI and an independently restored/fsck-verified source backup are checked after creating this checkpoint. Screenshots, raw JSON/logs and the private review remain unstaged.

Still open: activated Workbench/editor/agent-runtime and PBL states; generated courses/quiz/interactive/HTML/report/export viewers; complete upload/audio/voice/video/diagram/tool/subagent/long-running/error/recovery paths; remaining provider-specific and maintenance/version states; native forced-dark/zoom/full keyboard/performance coverage and all languages. Dynamic resource routes and excluded handoff/new-runtime routes are not silently counted as default-route acceptance. Preserve the existing visual gate before another new screen. Central configuration, material input delivery, centralized Skills, all three full journeys and operations remain in EXECUTION-PLAN; no whole task or parity row is promoted here.

### Reproduce this expansion

Build using the existing immutable continuous assets/action manifest and deploy/prepare_continuous_context.py. Use the established no-network Docker build and existing pinned local bases. Run the prior full UI-COH profile with UI_BRANDING_AUDIT=acceptance and UI_AUDIT_CONTRAST=1. The driver freezes exact image/route/asset inputs; probe mode is explicitly labelled and cannot stand in for the95-route run. Run node apps/shell/scripts/check-native-field-labels.cjs, node apps/shell/scripts/check-contrast-selection.cjs, node --test apps/shell/tests/*.test.mjs and python deploy/check_execution_plan.py. Keep all raw evidence local.

## Dynamic state coverage ledger · 2026-12-03

The generated production route ownership contains21 parameterized route families. The95 default destinations do not replace these checks. A row is complete only for its named saved-data, interaction, error and recovery states; route entry, package import or source branding coverage does not close it.

| Route family | Current UI acceptance scope | Still required |
|---|---|---|
| /chat/[sessionId] | Recorded transport/reopen/drafts, viewer/notes/files/side-chat/selection/binding plus native Stop/continue and cold session Cancel/Retry states | Remaining audio/video/diagram/tool/subagent/long-running/provider-specific variants |
| /settings/[section] | Known mapped sections in the95-route inventory and recorded native writes/readback/conflicts | Every advanced field/service-dependent lifecycle and configuration target |
| /classroom/[id] | Installed33 native states plus4 offline HTML states; seven further actual export variants/Office rendering below; original slide/choice/interactive/report | Editor, AI grading, generated/PBL/other export/runtime variants and cold-browser recovery |
| /project-workspace/[workspaceId] | Open; source/asset branding audited | Configured native project/PBL state and every interaction/recovery |
| /learning/reading/[workspaceId] | Bounded saved PDF/collection entry and responsive UI below | Source selection, annotation creation, references, errors and recovery |
| /learning/reading/[workspaceId]/sessions | Original ReadingWorkspace entry below (this route is not a distinct list screen) | Complete native session operations, scoped navigation and recovery |
| /learning/reading/[workspaceId]/sessions/[sessionId] | Bounded saved PDF/Companion states and native local-video transcript/notes below | Native tool execution, progress and complete recovery |
| /learning/reading/folders/[folderId] | Saved collection-folder entry at desktop/phone below | Folder operations and complete navigation/state preservation |
| /learning/books/[bookId] | Bounded saved native text-book/sidebar/export states below | Saved compilation/source/page/search/quiz/review/export states |
| /learning/books/[bookId]/pages/[pageId] | Bounded saved text chapters, bookmark/visit progress, keyboard navigation/outline/native Chat pane below | Saved page viewer, references, actions and recovery |
| /learning/watching/[sessionId] | Native compatibility route to Reading; current local-video UI below | Original explicit legacy migration, missing media, retry and provenance preservation |
| /learning/mastery/[pathId] | Open | Saved path, nodes/assessment/progress, actions and recovery |
| /learning/mastery/[pathId]/sessions | Open | Saved session list and scoped operations |
| /learning/mastery/[pathId]/sessions/[sessionId] | Open | Saved practice/assessment, outcomes and recovery |
| /knowledge-bases/[kbName] | Bounded original empty Knowledge, organizational folder, seven section/pane/keyboard/reopen states below | Saved index/documents/retrieval/rich previews/jobs/errors/grants and native advanced controls |
| /notebooks/[notebookId] | Open | Saved notes/citations, editing/export/reopen and recovery |
| /co-writer/[docId] | Open; initial starter branding reviewed separately | Saved document editing/collaboration/artifacts/export and recovery |
| /partners/[partnerId] | Open; default directory/configuration entry audited | Saved partner, conversation/tool handoff and recovery |
| /partners/groups/[groupId] | Open | Saved group, member/scope controls, invocation and recovery |
| /memory/l2/[surface] | Open; default Memory entry audited | Each native surface, editing/scope/conflict/reopen |
| /memory/l3/[slot] | Open; default Memory entry audited | Each native slot, editing/scope/conflict/reopen |

Additional conditional states remain across static routes: imports/uploads/previews, resource permissions, generated artifacts, pending/cancelled/failed jobs, first-run/offline/expired authorization, disabled prerequisites, maintenance/admin operations and all native dialogs/popovers. Check palettes, bounds, keyboard/focus, reduction preferences, draft/history/Back/Forward/restart and semantic labels while exercising each state. Keep learner-authored/generated content and legal/technical identifiers intact. This is coverage detail under work-order1, not a new plan or a claim that the rest of the execution plan is complete.

### Next saved-data fixture prerequisites

Reading's four parameterized route families can be exercised without a model turn: the original materials POST already parses the tiny owned PDF in the catalog test; create the native Reading collection with title/material_ids, then its native conversation with title/active_material_id. Use the returned collection/session identifiers, explicit content-workspace scope and original DELETE operations for fixture cleanup. Exercise the original ReadingWorkspace/ReadingFolder components and document/notes/companion controls; this does not verify AI study or generation.

Book/Knowledge saved-state UI must likewise use original native storage/API formats. The catalog fixture currently saves only an original empty draft Book and creates an empty original Knowledge base; it does not supply compiled pages, indexing or retrieval. Add representative saved block/page formats and genuine supported source/job/error states before claiming their UI coverage. Do not equate any seeded saved document with model generation, compilation, retrieval or a complete learning journey.

These are preparation notes for the open rows above. No new runtime feature or migration is enabled, and all three learning journeys retain equal acceptance scope.

### Initial backend stock-identity finding

The named stock-identity finding below is now addressed by the verified58-file build adapter in the stock backend identity section; remaining backend labels/emitted variants stay open. Frontend literal/locale/asset acceptance does not verify every backend-owned identity template. Source review additionally finds the original sidebar system prompt identifying the assistant as Dito in deeptutor/services/session/_turn_runtime_shared.py, alongside the general/partner identity-template machinery. Review original configuration/extension points and adapted prompt assembly before closing system-branding acceptance. Preserve partner/custom personas, technical IDs, user instructions, transcripts and generated learner content; do not rewrite responses globally to disguise an upstream identity. Source inspection is a finding to verify, not proof that a live turn has been exercised.

## Saved Classroom UI refinement verified · 2026-12-03

**Installed:** Shell358fcb01 / unchanged Gatewayfd075e2b, original full25 APIb17fc685, native Classroom97809766. Work-order1/UI-COH-01 stays active. The21-family ledger above and system-identity finding remain open; this is not all UI/branding or whole feature parity.

### Changes and preservation

- Original mobile lessons now fit inside the shared workspace. The host supplies actual visible workspace height; the native canvas/toolbar/dock/scene state and original explicit fullscreen/rotation/keyboard mechanisms are retained. The nine tested windows include640×360 landscape and390×400 short viewport; this does not imply real OS-keyboard or full rotation acceptance.
- Original opaque interactive HTML stays in its measured canvas. The host does not create a filtered containing block around the native fixed iframe. No allow-same-origin, CSP or sandbox weakening.
- Native voice/text controls receive existing localized accessible names/pressed state; scene selection and the existing clickable learner avatar gain keyboard-equivalent original handlers. The original APIs, grading, quiz runtime persistence, options, personas and scene renderers remain.
- Native surroundings, mobile controls and quiz system/status UI use Camus appearance tokens. Primary/report/secondary text now measures correctly; semantic grading states remain, inactive answers are readable, and the light-theme progress ring is visible. The idle microphone follows the composer accent; active recording keeps native warning semantics. No slide/HTML/user content is recolored.
- Stock wordmarks use deterministic glyph outlines from the already-present pinned Noto Sans/fontkit assets instead of absent build-host fonts. Canonical branding, copyright/OFL and original dependency notices remain; no additional package or font binary is introduced.

### Executed acceptance

| Evidence | Scope and result |
|---|---|
| Production23d0871dc7, Shella682d27b |95 unique default destinations/220 states; source/system branding/assets and original Chat/Skills/Settings/readiness/context/material/CAS regressions pass; zero cross-engine document requests/SSO/page exceptions.142 contrast captures/4,684 text runs/zero failures; ordinary minimum4.51, large4.02. Includes25 saved-course states.|
| Final production6681727148, Shell358fcb01 |26 saved-course states/nine windows. Original slide/choice-quiz/interactive selection, choice submission/report, report SPA reopen, draft resizing, keyboard scene/avatar controls, presentation/return, Daylight/Paper and matching phone composer accents pass.26 captures/515 text runs/minimum5.16/zero failures.|
| Build-input comparison |Between those images, production-source change is only two scoped mobile CSS rules (idle voice color and selected landscape navigation color). Other changed inputs are test drivers. Production JS, native/API source, dependencies/settings/data formats are unchanged; affected states are directly retested on358fcb01.|
| First-party/independent checks |85 Shell tests pass. Real Chromium native field-label and contrast-meter regressions pass. Independent sandbox-worker test reproduces1 Playwright injection exception before,0 after, while registration remains blocked and opaque-frame access still throws SecurityError.|
| Recovery/live maintenance |Exact358fcb01 full-profile eight-volume upgrade/restart/old-image rollback passes without egress. Fresh private vault/metadata/session-ID snapshot and exact image-only rollback precede Shell-only installation; saved account/gpt-6.2-sol/default/native settings/conversation IDs/volumes/other9 owner container IDs and25 package readiness are preserved.|

The service-worker failure was Playwright's own init script dereferencing navigator.serviceWorker in an opaque sandbox. The guarded test-only equivalent catches forbidden access while still refusing registration; the app's sandbox stays intact. The original fullscreen request also required activating the isolated test tab; no owner window is controlled.

Private review/captures: docs/qa/2026-12-03-classroom-ui/REVIEW.md; agent rubric18/20/no zeros, owner visual approval not implied. No screenshot/raw JSON/log is published. No new screen, real provider turn, engine feature removal or migration is introduced.

**Not verified here:** generated lesson/AI grading/editor/agent-runtime/PBL/export execution; cold-browser quiz recovery; all dynamic resource routes, provider-specific/live-job/error/maintenance/language/forced-dark/zoom/full keyboard/recording/rotation/performance variants. Backend-owned identity templates remain a source finding. Do not mark whole requirements/stages done from this increment.

### Reproduce

Use the existing pinned no-network continuous build and immutable native assets/action manifest. The combined profile sets UI_BRANDING_AUDIT=acceptance, UI_AUDIT_CONTRAST=1, UI_CLASSROOM_CHECKS=1 and the established DIRECT_WORKSPACE/CONTINUOUS/READINESS/MATERIAL/CONTEXT/UI_COHERENCE flags. Run deploy/tests/check_combined_native_sso.py. Standalone saved-course mode is UI_BRANDING_AUDIT=classroom with both MATERIAL_RESOLUTION_CHECKS and MATERIAL_CATALOG_CHECKS plus the four continuous/direct flags; this cannot replace the95-route profile. Run node deploy/tests/check_sandbox_service_workers.cjs and the original first-party/Chromium checks. Keep raw artifacts and backup receipts local.


## Saved Reading UI refinement verified · 2026-12-03

**Installed:** Shellaad3191c / unchanged Gatewayfd075e2b and native APIb17fc685. Work-order1/UI-COH-01 stays active. This extends the explicit dynamic ledger; no whole requirement, engine, UI or branding acceptance is implied.

### Observed defects and correction

The original saved PDF/collection/session baseline a3d15fc252 renders the real native PDF.js canvas and passes13 entry/resize geometry states, but floating Companion text fails contrast in six states (12 text observations). The shared transparent native page background leaked through both floating Reading panels. The first corrected run then exposed selected Contents text failing in both light palettes (minimum3.71). These failed baselines remain local.

- Floating native Companion/Contents now use the existing Camus raised material and rim only below their original dock thresholds. Docked layout, native handlers, PDF/learner content, local scrolling and sandbox behavior remain. No backdrop-filter containing block is introduced.
- Selected index ink retains the Camus accent hue with stronger semantic ink over the native selected-row tint. The PDF itself is not recolored. Existing localized strings provide complementary-panel names through exact source-hash-guarded build expressions; no upstream file is edited.
- The original composer already persists drafts. A premature test read misreported loss before its asynchronous restore completed. Value-based waiting proves close/reopen and menu/resize continuity, with no draft rewrite, extra storage, refilling or keepalive implementation.

### Actual acceptance and limits

Production **fe25b1b1d9**, exact Shellaad3191c4ce8f02b2c183c0c96b565f8e13cc134ebc92bc152b50ec8a8c729ba:

- **27 saved-data UI states, seven sizes**, four parameterized route families. Actual original PDF upload/parse, collection creation/active material, conversation creation/readback and cleanup use native APIs. Original PDF canvas, Companion draft close/keyboard reopen/resize, document-only phone, Contents/empty annotations, workspace menu/Escape, Companion focus and Daylight/Paper pass. The sessions index uses the native ReadingWorkspace component; a separate list interface is not claimed.
- **27 contrast captures/265 measured text runs/minimum4.73/zero failures**; zero recorded frame/overflow/accessible-button/system-brand findings or page exceptions. Private agent review18/20, no zeros. This is sampled screenshot contrast, not WCAG certification or owner visual acceptance.
- **85 Shell tests and2 real-filesystem build-headroom tests pass**; the118-requirement/32-task/3-journey/15-critique/8-gate checker passes. The prior95-route/220-state and saved-Classroom regressions remain separately recorded; they were not rerun or relabeled as this27-state increment. Production changes from installed358fcb01 are scoped Reading CSS and the two panel-label expressions; API, dependencies, native source, settings and data formats remain unchanged.
- Exact candidate passes the eight-volume no-egress upgrade/restart/older-image rollback; clone resources are removed. A fresh private encrypted-vault/native-metadata/conversation-ID backup and image-only rollback precede Shell-only installation. Saved account/gpt-6.2-sol selection/native settings/all-workspace conversation IDs/volumes/25 ready packages/other9 owner runtime container IDs remain unchanged. No real provider turn or owner desktop operation.

Private review: docs/qa/2026-12-03-reading-ui/REVIEW.md. Raw screenshots, logs and JSON remain local. Source push, CI and independently restored source backup are verified after creating the source checkpoint and recorded in private receipts; the PR stays draft/unmerged.

Still open: annotation creation/edit/delete, source swaps/search/bookmarks, AI study/quiz/speech/tools, rich documents and error states, full keyboard/zoom/forced-dark/performance, cold-browser recovery and the other dynamic families. Backend-owned default identity remains open; export titles and system metadata also require final emitted-artifact verification. Never globally replace user text, partner names, generated learner content, technical IDs or legal attribution.

### Local build storage recovery

The first candidate build exhausted the local Docker host drive and the engine failed with an I/O error. After restarting Docker, exact owned uninstalled UI images and24 individually selected unused/unshared Camus build-cache records were removed; all24 pre-existing container IDs and volumes were preserved. Measured drive headroom recovered to about12.3GiB. The installed app/account/default/native settings/conversation identifiers and25-package readiness were rechecked without a provider turn.

Context preparation now refuses local Windows Docker Desktop's known default WSL-disk drive below10GiB free, before writing the context. Remote/non-Windows contexts are unaffected; custom disk locations and storage consumed after preflight are not covered. This is a minimum-headroom check, not a reservation or guarantee that any build fits. Positive/negative checks use the real temporary filesystem and run in CI. No disk relocation, VHD surgery, factory reset, global prune, volume deletion or personal-file cleanup was performed.

### Reproduce

Build the existing immutable continuous assets/action manifest with deploy/prepare_continuous_context.py and the pinned no-network bases. Set UI_BRANDING_AUDIT=reading, both MATERIAL_RESOLUTION_CHECKS and MATERIAL_CATALOG_CHECKS, and the four established DIRECT_WORKSPACE/CONTINUOUS flags; run deploy/tests/check_combined_native_sso.py. The driver freezes exact image/route/asset inputs. Run the Shell tests, deploy/tests/test_continuous_build_space.py and deploy/check_execution_plan.py. Reading mode is explicitly bounded and cannot replace the default-route or full-learning-journey profile.


## Stock backend identity refinement verified · 2026-12-03

**Installed:** native APIfe2b2e2f over the unchanged approved full25 baseb17fc685; unchanged Shellaad3191c/Gatewayfd075e2b/Classroom/worker. Work-order1/UI-COH-01 remains active. This closes the named stock prompt finding, not every backend label, emitted export, dynamic state or full integration requirement.

### Adapter boundary

The first-party build adapter reviews **58 stock files/79 exact expressions**:50 YAML prompt packs and8 Python files for default Chat/sidebar, Book, Notebook, Memory, Mastery, visualization, video, consultation/handoff and two native system-label fallbacks. Each original LF-normalized whole-file hash and exact expression count must match before any fresh overlay is written. The canonical name comes from apps/shell/lib/brand.json. No original repository file, runtime prompt loader, model response, saved configuration, custom persona, transcript, skill content, technical ID, tool protocol or legal notice is rewritten. The legacy assistant-origin sentence distinguishes Camus identity from the retained HKU engine attribution.

The image is a no-network/no-install layer over the exact approved base. Original image configuration and **all original runtime/package layers are identical/preserved**; only the declared stock file overlay and its hash receipt are added. No package, permission, sandbox, prompt algorithm, model choice, optional capability, startup hook or data format changes. The test-only source-suite layer likewise reuses the already-approved exact original test image and its existing dependencies.

### Executed evidence

- **5 first-party tests pass**, including real pinned-source overlay generation, refusal before output on drift, source/ancestor write refusal, exact sidebar execution preserving learner transcripts/source IDs/selected-text behavior, partner sections/placeholders and attribution. They run in CI without native dependencies.
- The isolated **actual candidate image** loads all58 exact file hashes and all50 original YAML key/type structures. Original English/Chinese PromptManager and LoopPromptAssembler assemble Camus defaults; actual custom partner names/descriptions, Skills/source blocks and sidebar learner text/native IDs remain. The original consultation config uses Camus only for an empty default; an explicit custom system prompt returns unchanged, with model/permission fields retained. Network disabled/read-only root/only62 allowlisted stock check inputs; no owner files or credentials mounted and no model request.
- **35 original prompt/language/subagent tests pass** in the exact existing approved source-test profile plus the identity overlay. **3 rollout safety tests pass** with the installed image pin. These are bounded regressions; the original full-engine baselines remain recorded, and no new whole-suite/full-service claim is made.
- Production **c2a779d897**, exact APIfe2b2e2ff34115cb97115f1bb14c8d525b89134cbf8988978fa1960a08006e08, passes the original synthetic streamed native transport/reopen, retained frame/drafts/history, unsaved Settings/save/discard/return, both-engine native preference restoration, scoped context/cold-scope/independent-tab/CAS/material-intent/catalog/readiness checks and the27 saved Reading states. Zero cross-engine document requests/SSO handoffs/page exceptions;27 measured captures/265 runs/minimum4.73/zero failures. No real provider turn.
- Exact candidate passes original-data eight-volume no-egress upgrade/restart/older-image rollback; clone resources removed. A fresh private encrypted-vault/native-metadata/session-ID snapshot and API-image rollback precede API-only installation. Saved account/gpt-6.2-sol selection/native settings/all-workspace conversations/volumes/25 ready packages/other9 owner runtime container IDs remain unchanged. The source rollout pin and installed local profile now retain this exact identity image.

Source publication, CI and an independently restored source backup are checked after creating this checkpoint and retained in private receipts. No raw QA, data or optional image is published; PR remains draft/unmerged. The existing screen review gate is unchanged; this introduces no new screen.

**Remaining branding/UI coverage:** original emitted HTML/video/report/export system titles and metadata; human-facing backend error/update/partner/parser/maintenance labels; custom/conditional tool/job/provider/error states; the remaining saved-resource ledger, complete keyboard/forced-dark/zoom/performance/language variants. Existing technical headers/CLI commands/font identities/license notices and learner content stay original. Inspect and exercise the real emitters before changing their presentation; no global string replacement in responses or saved outputs.

### Reproduce

Run deploy/prepare_native_identity_context.py, tag the exact base with the documented local alias and build deploy/Dockerfile.native-identity with no network. Run deploy/tests/test_native_identity.py; use the allowlisted stock-only input mount with deploy/tests/check_native_identity_runtime.py in the candidate image. Build the test-only Dockerfile.native-identity-tests with the pinned existing test base and run the three original test files named above. Add NATIVE_IDENTITY_CHECKS=1 to the full25 Reading acceptance profile (both MATERIAL flags are required); the driver freezes the candidate image before starting the isolated stack. All provider transport remains synthetic. Keep receipts and captures local.


## Native course export refinement verified · 2026-12-03

**Installed:** Shell789072c9 over unchanged native APIfe2b2e2f/Gatewayfd075e2b/Classroom97809766. Work-order1/UI-COH-01 remains active. This adds actual standalone HTML export/playback to the named saved-course coverage; it does not accept all export formats, generated lessons, editors, narration or full feature parity.

### Defects and bounded correction

- The original general download trigger was named Export PPTX despite offering five native formats. It now uses the existing localized Download label. Available native PPTX/resource-pack/course-ZIP/HTML/script menu options are asserted present; original callbacks, disabled states and conditional feature flags are untouched.
- Actual downloaded HTML carried an OpenMAIC generator label. The reviewed stock generator now uses Camus Station. Native root/config/manifest IDs, schema/version, course title, all authored content and CSP remain. A video README heading template is also adapted, preserving the Hyperframes attribution link and technical font identities; an actual video export is still pending.
- Native menu descriptions failed sampled contrast (minimum3.66). They now share Camus secondary ink in dark/Daylight/Paper. The offline quiz verdict initially failed3.65, and checking a wrong answer exposed a separate4.34 option marker. A small stylesheet scopes stronger verdict/secondary ink to original system quiz elements only; caller-supplied extraStyles retain precedence. No personal wallpaper/settings/credentials are embedded, and teaching canvases/interactive HTML are not recolored.
- Actual export success notifications appeared behind the shared header blur. A narrowly guarded wrapper contains the original Toaster inside the Camus work area; native position/offset props, actions, close controls and timed removal remain. Final production captures measure the success toast below the header. An independent real-component Chromium check passes desktop/phone bounds, original action callbacks, close and automatic removal.
- A failing-before browser probe found that the first ink rule overrode caller-supplied styles despite their later order. Zero-specificity scoping now preserves native caller customization; the real exported player verifies custom verdict/secondary colors before removing the probe styles.
- The stylesheet has one first-party source and is registered as a compiler dependency. The final CSS-only change is observed in the real newly downloaded artifact; stale compiler output is not counted as acceptance. Native source and packages remain unchanged.

### Actual acceptance

Production **13302e87e9**, exact Shell789072c9cb97382d789fc20f89cd5b0d46a6e3a1de455b5df0a634fac555486e:

- **33 saved-Classroom/menu states** across the original nine windows, with original quiz submission/report/reopen, responsive drafts, keyboard controls, presentation/return and light themes retained. Dark/Daylight/Paper download/submenu controls are exercised and measured inside the viewport after finite native opening animations settle. The original phone surface has no desktop export trigger; phone export-menu access is not claimed or silently added.
- Original native course APIs create/read/PUT/readback/delete an owned slide/choice-quiz/interactive course. The real original HTML control downloads the complete approximately1.18MB file. Actual generator/title/CSP/root/config/manifest and literal learner notes containing DeepTutor/OpenMAIC/Dito are verified. No response substitution or globally rewritten learner text.
- The actual file opens in a fresh isolated context with network denied. **4 offline states** pass: slide; incorrect grading; retry/correct grading; original opaque interactive scene at390px. Zero page exceptions/network requests and no allow-same-origin. The original native player bytes and sandbox remain. This checks local choice grading, not AI grading or cold progress persistence.
- **37 contrast captures/874 text runs/minimum4.76/zero failures**, and zero recorded native frame/overflow/control-name findings. **87 Shell tests and the independent original-Toaster Chromium check pass**, including direct execution of the original standalone assembler: removing only the declared stylesheet/generator change yields identical bytes, including CSP/IDs/learner payload. The118/32/3/15/8 scope checker passes. Prior95-route/220-state and Reading regressions remain separately recorded; they are not relabeled as this37-capture profile.
- Exact candidate passes the eight-volume no-egress upgrade/restart/older-image rollback; clone resources removed. A fresh private encrypted-vault/native-metadata/session-ID snapshot and image-only rollback precede Shell-only installation. Saved account/gpt-6.2-sol selection/native settings/all-workspace conversations/volumes/25 ready packages/other9 owner runtime container IDs remain unchanged. No owner desktop use, real model turn, dependency or data-format change.

A premature late API fixture edit while the page retained its loaded course was not native export data loss; learner text now originates in the initial saved fixture. The original test also assumed a radio's accessible name omitted its option marker. A separate about:blank preview produced Chrome's has_site_ assertion when opening an opaque iframe; opening the actual saved file works, with original CSP/sandbox intact. Failed attempts stay private; only the final complete profile is acceptance.

Private review: docs/qa/2026-12-03-export-ui/REVIEW.md; agent rubric18/20/no zeros, not owner visual approval or WCAG certification. Source push/CI/independent restore follow commit and remain recorded privately. No raw HTML/JSON/captures/logs, optional image or packaged release is published; PR remains draft/unmerged.

**Still open at this HTML checkpoint (later document variants are verified below):** video export/render and README verification, narration/large-ZIP/PBL/cold recovery variants, remaining backend human-facing labels and the rest of the21-family state ledger, configured operations, centralized Settings/Skills/material delivery, all three journeys and final operations. Do not advance to step2 or label all UI fixed.

### Reproduce

Build the existing immutable continuous frontend with the pinned no-network bases. Set UI_BRANDING_AUDIT=classroom and CLASSROOM_EXPORT_CHECKS=1, both MATERIAL flags and the four continuous/direct flags; run deploy/tests/check_combined_native_sso.py. For the actual saved artifact only, node apps/shell/scripts/check-offline-classroom.cjs accepts the owned native-course-export.private.html under .phase0-artifacts, uses a fresh headless context and denies network. Run the Shell tests, node apps/shell/scripts/check-native-toasts.cjs and deploy/check_execution_plan.py; retain all raw artifacts locally.

## Additional native export variants and Office rendering verified · 2026-12-03

**Installed:** Shell0c5bbd57 over unchanged APIfe2b2e2f/Gatewayfd075e2b/Classroom97809766. Work-order1/UI-COH-01 remains active. This extends the earlier standalone-HTML checkpoint; no whole export/parity/UI task is closed.

Production **fdd148b322** exercises seven actual original downloads from a fresh saved slide/choice/interactive/narration fixture: PPTX with placeholders and slides only; resource packs with both choices; native classroom ZIP; Markdown script; genuine OOXML DOCX script. The real files preserve three-versus-one slide counts, interactive HTML, narration notes/scripts, course title and original portable version1 scene order/content. The portable schema intentionally omits internal scene IDs; no format or ID migration was introduced. Literal learner text containing upstream names stays intact.

The seven native menu states pass keyboard selection, complete export/menu teardown and visible-submenu assertions;7 measured captures/154 text runs/minimum8.71/zero failures. The original synthetic transport, persistent frame/drafts/history, Settings, context/material/CAS/readiness regressions also pass, with zero cross-engine document requests/SSO handoffs/page exceptions. The driver labels this explicit format-only expansion; it does not relabel the earlier33 native/four offline states as rerun.

**Actual rendering found a defect:** LibreOffice26.8.3.1 dropped the last words of semi-transparent stock quiz/interactive descriptions. The original downloaded deck fails the strengthened full-sentence render check. Separate diagnostic fixture copies isolated text alpha; autofit/geometry changes did not resolve it, while opaque text did. The final adapter changes only that stock description opacity, guarded by its whole-source hash and exact expression. No teaching content, font/layout dimensions, QR/link target, narration algorithm, export choice or native repository source changes. The newly downloaded native deck passes both full-sentence checks. The already-approved exact isolated Office/PyMuPDF profile renders two PPTX files plus DOCX:3 documents/5 pages, reviewed PNGs and narration text. Root is read-only, input is limited to three hash-verified owned fixtures, no network/owner data/credentials, all test resources removed. Microsoft Office, rich slides/media, PBL and other languages are not inferred from this Linux rendering.

**87 Shell tests** and118/32/3/15/8 scope checks pass. This uses existing dependencies only. A late out-of-band fixture edit originally exercised a retained editor cache; the final fixture is saved before its first native load. Earlier ZIP expectations incorrectly assumed scene IDs, and sequential menu automation selected stale/unscoped menu state; those attempts are not acceptance. Final checks wait for the real busy/menu lifecycle and exercise the native keyboard path. Complete sequential pointer coverage remains open.

The exact candidate passes the eight-volume no-egress upgrade/restart/older-image rollback; clone removed. A fresh private encrypted-vault/native-metadata/session-ID snapshot and image-only rollback precede Shell-only installation. Saved account/gpt-6.2-sol selection/native settings/all-workspace conversations/volumes/25 ready packages/other9 owner runtime container IDs remain unchanged. No real model turn, owner desktop control, dependency or data-format change. Prior HTML checkpoint/rollback receipts are retained separately; source push/CI/independent recovery are recorded after commit, PR stays draft/unmerged and raw QA stays local.

**Still open:** narrated HTML/media/video export/render/README, portable import, rich content/large ZIP/PBL/cold recovery, full pointer/keyboard/language/forced-dark/zoom/performance variants, remaining backend human-facing labels and the rest of the21-family state ledger. Shared configuration/material delivery/central Skills/all three full journeys/operations remain in EXECUTION-PLAN. Stay in step1.

### Reproduce this expansion

Use the existing saved-Classroom profile with CLASSROOM_EXPORT_CHECKS=1 and CLASSROOM_EXPORT_FORMATS=1. Add CLASSROOM_EXPORT_FORMATS_ONLY=1 for the explicitly bounded seven-format/menu profile; omit ONLY to retain the earlier playback/HTML checks. Both MATERIAL flags, NATIVE_IDENTITY_CHECKS and the four continuous/direct flags retain the full25 isolated native fixture. Run deploy/tests/check_combined_native_sso.py, then deploy/tests/check_classroom_export_office.py --artifacts <that-owned-private-run>. The latter accepts only hash-verified owned exports beneath .phase0-artifacts and the pinned approved native image. Run the Shell tests and deploy/check_execution_plan.py; preserve exact images and private receipts.

## Native backend system copy verified · 2026-12-03

**Installed:** APIb7b187f7 over the identical approved full25 baseb17fc685; unchanged Shell0c5bbd57/Gatewayfd075e2b/Classroom/worker. Work-order1 remains active. This extends the58-file stock-identity checkpoint to **62 files/91 exact expressions/93 literal occurrences**, including four API modules. It does not complete all backend or conditional UI branding.

API titles/welcome, native connection-result/private-origin copy, parser guidance, restart notices and update errors use Camus or purpose-specific service wording. Original native API version1.0.0, engine release semantics, deeptutor CLI commands/DEEPTUTOR_HOME, provider names, URLs/IDs, required attribution, custom personas and learner content remain. An engine update is not represented as a Camus release. No global response filter, runtime hook, provider/model/access change or migration was added.

- **7 first-party checks pass.** Reviewed source hashes/counts, fresh overlay/source preservation and boundary refusal remain; every adapted Python AST is identical after erasing string-literal values. Native instructions, callback/state/routing/permission logic and other operations are unchanged. The callback-test helper is restricted by the original whole-file hash and changes one hardcoded product-copy expectation in a separate test-image copy; host upstream source is unchanged.
- **178 original callback/scope/Settings/system/prompt/language/subagent cases pass** using the existing approved isolated test profile. The single old-brand assertion now expects Camus in that test copy; no native security/state/redaction cases are removed. Tests use synthetic services/no egress, not actual provider credentials or a completed login. A first read-only-root attempt needed a disposable tmpfs for original default-settings creation; no host or owner data was used.
- The actual candidate verifies all62 file hashes and original50 YAML shapes, original en/zh prompt/partner/sidebar/Skills/source assembly, custom persona/model/permission fields. Image configuration and **all original runtime/package layers remain identical/preserved**. No new dependency or changed original package.
- Production **1b06f30706** serves the actual Camus API title/welcome with native version1.0.0 and rejects a no-active-login callback with409/no-store/no code or state echo. No real login/model request. Original synthetic streaming/reopen/drafts/history, Settings, context/material/CAS/readiness and seven actual export variants pass. Seven menu captures/154 sampled text runs/minimum8.71/zero failures; zero cross-engine document requests/SSO handoffs/page exceptions. The prior Office-rendered actual export evidence remains separate, not relabeled as rerun.
- Three rollout guards and118/32/3/15/8 scope checks pass. Exact original-data eight-volume no-egress upgrade/restart/older-image rollback passes; clone removed. A new encrypted-vault/native-metadata/session-ID snapshot and API-image rollback precede API-only install. Existing account/gpt-6.2-sol selection/native settings/all-workspace conversations/volumes/25 ready packages/other9 owner runtime container IDs remain. No owner desktop control.

Source push/CI/independent recovery are verified after commit; PR stays draft/unmerged, no raw QA/data/optional image is published. This verifies system copy and original behavior; it does not claim complete callback-page visual/theme acceptance. Remaining backend plugin/workspace/parser/permission/runtime labels, media/video/export variants, the dynamic UI/state ledger, canonical configuration/material delivery/central Skills/all three journeys/operations remain open. No step2 promotion.

### Reproduce this expansion

Prepare/build the native identity context and its existing test-only image without network; use the66 allowlisted stock check inputs with check_native_identity_runtime.py. Run the seven original test files named in the test profile: tests/api/test_codex_oauth_callback.py, test_codex_oauth_scope.py, test_settings_router.py, test_system_router.py, tests/services/test_prompt_manager.py, tests/services/prompt/test_language_directive.py and tests/capabilities/test_subagent_capability.py. The source-test root stays read-only with only disposable /tmp and /native-tests/data tmpfs. For actual production use NATIVE_SYSTEM_COPY_CHECKS=1 plus NATIVE_IDENTITY_CHECKS=1 and the full25 saved-Classroom format profile. Run deploy/tests/test_native_identity.py, deploy/tests/test_native_rollout.py and deploy/check_execution_plan.py; preserve exact images and private receipts.

## Native workspace approval and tool copy verified — 2026-12-03

Step1/UI-COH-01 remains active. This bounded increment is installed as Shell6b1e7e4b816f02b914e72cfb7f63d6be2809e34a697a139bb327e18faf66dadf and native API2997bf364a4cf0a503f31822b051f478b3878119b817ca84dad84c2aaf797fad; Gatewayfd075e2b/Classroom/worker remain unchanged. It does not close all tools, branding, dynamic states or the work order.

### Observed defects and changes

- New stock workspace-write requests and internal-file errors use Camus. Setup descriptions identify the tutoring configuration accurately; plugin compatibility/restart notices identify the tutoring engine/service. The build-only identity overlay now covers68 files/100 exact expressions/106 occurrences. Native paths/IDs, compatibility versions, secret-entry policy, personal instructions, grants, protocol fields and legal attribution retain their bytes. Existing stored messages are preserved; historical system-message presentation still needs its own review.
- The original pending-question selector now drives a still, readable Waiting phase instead of animated Tool Calling or Done while the turn is paused. Native trace disclosure, answerer identity, final duration and active orb behavior remain. Phase words use opaque ink rather than an unreadable breathing/faded label; English singular tool count is correct.
- A background session snapshot contains no persisted assistant message while its turn is paused. It previously erased the live card, and the once-per-turn replay guard then left it missing. The guarded adapter preserves the existing card only for the same still-paused server turn; actual terminal/different-turn snapshots and foreground hydration retain native behavior. Both the async callback and reducer race guard are exercised.
- A scroll-edge mask hid Submit in short windows. It is disabled only while this Chat surface needs an answer. Normal conversation treatment, scrolling and all controls remain.
- The native lazy inline renderer briefly showed a blank question next to enabled options. Its original text now remains visible until its client-only rich renderer loads. Native math/markup, Unicode decoding, lazy loading, final formatting and DOM/class contract remain; the text fallback is escaped by React, with no HTML injection or global response rewriting.

### Actual verification

Production **97c87dc9dd**, exact images above, passes22 approval states/four viewport sizes plus both light palettes: pending request/top/actions, keyboard selection, Classroom/Settings return, paused-session fresh entry and reload, competing tabs, stored completed trace/reload, Allow, Deny, Skip and explicit Overwrite. Holding the actual native formatting chunk proves the full request remains readable before formatting arrives. The first reply closes the conflicting controls in the other tab; a rejected-late-answer branch was not needed in this observed run. Actual General-workspace files prove Deny/Skip never write, Allow copies once and Overwrite replaces only its requested destination. **22 contrast captures/566 text runs/minimum5.16/zero failures**; private existing-screen review18/20/no zeros. Original persistent-frame/drafts/history/Settings/readiness8+21/material catalogs/ordered selection/CAS/deletion/scope checks pass, with zero main-frame cross-engine document requests/SSO handoffs/page exceptions. Synthetic local model transport only.

Nine first-party identity/preservation tests,91 Shell tests, three rollout guards and scope118/32/3/15/8 pass. **324 original backend cases** pass across callback/scope/Settings/system/prompt/subagent/ask_user/workspace/setup/plugin suites. Two exact product-copy assertions are adapted only in the source-hash-guarded test-image copies; all original branches, compatibility fixtures and host upstream sources remain. The actual candidate verifies all68 stock hashes/50 YAML shapes, native en/zh prompt assembly and custom fields. Original runtime configuration and all approved package layers remain identical/preserved.

Exact eight-volume no-egress upgrade/restart/older-image rollback passes; the clone is removed. A new encrypted-vault/native-metadata/conversation-ID snapshot and two-image rollback precede installation. Saved account/gpt-6.2-sol, native settings/all-workspace conversations/volumes/25 ready packages and the other8 owner service container IDs are preserved. No owner desktop control, real login/model turn, new dependency or migration. Raw captures/logs remain local and unstaged. Source push/CI/independent restore are verified after commit; PR stays draft/unmerged.

Failed attempts are retained privately: fixture setup/selector/hydration mistakes; the initial native copy/phase contrast baseline; the reproduced card-loss/Done state; short-window mask; and cold formatting gap. An intermediate build caught a duplicate import before installation; source tests now compare adapted import bindings too. No failed intermediate image was installed.

### Reproduce and remaining scope

Prepare/build the immutable continuous context and native identity/test-only contexts without network using the existing approved local bases. Run the combined production driver with DIRECT_WORKSPACE_UI_CHECKS, CONTINUOUS_NATIVE_CHECKS, CONTINUOUS_OWNER_ADMIN_CHECKS, CONTINUOUS_FRONTEND_CHECKS, CAPABILITY_READINESS_CHECKS, MATERIAL_RESOLUTION_CHECKS, MATERIAL_SELECTION_CHECKS, MATERIAL_CATALOG_CHECKS, NATIVE_IDENTITY_CHECKS and NATIVE_SYSTEM_COPY_CHECKS set to1, plus UI_TOOL_PERMISSION_CHECKS=acceptance. The driver freezes exact images/actions and discovers the actual rich-renderer chunk; its fixture scripts never use owner credentials or a real provider. UI_TOOL_PERMISSION_ONLY=1 is a bounded diagnostic profile, not full continuity evidence. Run Shell tests from apps/shell on Windows, native identity/rollout checks, the13 original backend test files and deploy/check_execution_plan.py. Preserve private image/recovery/install/source/CI receipts.

Next remains work-order1: remaining parser/runtime/connection/agent/media labels and emitted variants, historical system-copy presentation, and the open dynamic UI/state ledger. All-tool permission models, running-job cancellation, failure/retry/recovery, callback visuals, advanced media/providers and all languages are not accepted by this one workspace-export flow. Central configuration, material input delivery, centralized Skills, all three journeys and operations remain in EXECUTION-PLAN. No step2 promotion; the existing visual gate before a new screen remains.

### Owner-requested Docker space recovery

The Windows disk-space guard paused a rebuild below10 GiB. Owner authorized Docker cleanup. Exact-ID unused build-cache cleanup retained every image/container/volume; Docker-data-disk-only trim and offline Windows compact vdisk recovered **12.45 GiB**, leaving22.3 GiB immediately afterward. All13 previously running containers were restored and Camus native/Classroom health returned; all image IDs, volume names and mounted identities were checked. No image/volume prune, reset, app-data deletion or unrelated WSL shutdown. Later builds consume some free space again. Raw metadata/compaction receipts remain private. This maintenance is separate from application acceptance.


## Native runtime, parser and connection copy verified — 2026-12-04

Installed native API **e73624c4cd3b796d04954b0d5d2100ca08477899d14f040febfd32ab5ef1f4b4**, over the same approved full25 baseb17fc685. Shell6b1e7e4b, Gatewayfd075e2b, Classroom and the private worker remain unchanged. This is a bounded work-order1/UI-COH-01 increment, not acceptance of all branding/UI or native capabilities.

### Reviewed presentation boundary

The exact-source build overlay now covers **118 stock files,224 expressions and234 occurrences** (50 YAML/68 Python). It adds native launcher/runtime/module/update messages, all seven terminal languages and the canonical abstract mark, engine-qualified version labels, local callback/catalog/parser/worker notices, configuration probes, partner workspace guidance, MCP consent defaults, OpenRouter app attribution, public operation descriptions and calendar display/download names. Native provider choices, commands, technical namespaces, original engine release endpoints, calendar PRODID/UID host, Anki deck namespace, schemas, keys, interpolation fields, custom personas and learner-authored/generated content remain. No host upstream source, response stream, stored transcript or user configuration is rewritten.

Canonical name/homepage/terminal mark come from brand.json, with bounded safe metadata validation. The adapter rejects changed fingerprints, counts or unsafe destinations before writing a fresh build tree. Python AST structure after erasing literal copy, YAML shapes and native dictionary keys remain equal. The original CLI command/version and required attribution are retained; native engine updates are described as engine updates. The reviewed remaining24 exact non-doc brand scalars are technical/protocol/provenance values, not blanket replacement targets. This inventory does not imply every runtime state has been exercised.

### Actual verification

- **15 identity/source-preservation tests**,91 Shell tests on the unchanged UI source/canonical metadata, three rollout guards and scope118/32/3/15/8 pass. **2,694 original native tests pass;79 skip with two warnings.** Coverage includes runtime/i18n, parsing, CLI apps, auth, MCP, native clients, calendar, provider/config probes, all RAG suites, settings/system, prompt/subagent/workspace/setup/plugin behavior. Nine exact product-copy expectations in seven original test files are adapted only in fresh isolated test-image copies. Original fixtures, branches and host sources remain; no skips/xfails are added. Skipped cases remain unverified, not capability successes. The native test initializer creates the real default configuration. Its MinerU fixture needs an executable temporary directory; the noexec failure also reproduces on the prior image, so no parser behavior change was made.
- Actual candidate checks all118 source/overlay hashes, native en/zh prompt assembly, custom fields, all seven Rich terminal renders, consent/attribution defaults and original calendar provenance. Original runtime configuration and package layers remain identical/preserved. No dependency or package install is added.
- Production **5df5b649b3** serves732 original operation descriptions with Camus system copy and native version/status behavior. A rejected inactive callback retains409/no-store/no code/state echo. The real calendar endpoint downloads camus-station.ics with text/calendar, Camus friendly name and original PRODID. These probes make no real login/model request.
- The complete existing continuity/material/readiness/approval profile passes: native synthetic streamed/reopened chat, drafts/history, retained Settings/save/discard, native preference restoration, context/cold scope/independent tabs/CAS/ordered materials/catalog/readiness8+21 and deletion/scope handling. Actual permission Allow/Deny/Skip/Overwrite, keyboard/navigation/paused reload/two-tab winner/completed replay and delayed-formatting checks remain. **22 captures/566 text runs/minimum5.16/zero contrast failures**, with no main-frame cross-engine documents/SSO handoffs/page exceptions. Desktop light and phone production captures are visually rechecked. This uses synthetic local transport, not a configured external capability acceptance.

Exact eight-volume no-egress upgrade/restart/older-image rollback passes and the clone is removed. A new encrypted vault/native metadata/all-workspace conversation-ID snapshot and API-image rollback precede API-only installation. Saved ChatGPT account/gpt-6.2-sol, native settings/conversations/volumes/25 ready packages and the other9 owner service container IDs are preserved. No owner desktop control, real provider/login request, migration or new dependency. Raw captures/logs remain local and unstaged; source-only recovery/publication receipts are finalized after the source checkpoint, and PR1 stays draft/unmerged.

### Reproduce and remaining scope

Prepare a fresh deploy/prepare_native_identity_context.py context, build the native identity and test-only Dockerfiles with no network from their exact approved local bases, run deploy.tests.test_native_identity and deploy.tests.test_native_rollout. Run the original test paths listed above with real init_user_directories(), no network/read-only containment and executable tmpfs only for the native executable fixture. Run the prior full production flags plus NATIVE_RUNTIME_COPY_CHECKS=1 and UI_TOOL_PERMISSION_CHECKS=acceptance; UI_TOOL_PERMISSION_ONLY is diagnostic, not full continuity evidence. Preserve exact-image eight-volume recovery/install/source/CI receipts privately.

Next remains work-order1: remaining Classroom/server-owned stock identities and emitted media/video variants, historical system-copy presentation, and the open dynamic UI/state ledger. All-tool approvals, running-job cancellation/failure/retry/recovery, callback visuals, advanced media/providers, complete language/keyboard/forced-dark/zoom/performance and all native modes are not accepted by this increment. Central configuration, material input delivery, centralized Skills, all three journeys and operations remain in EXECUTION-PLAN. No step2 promotion; the existing owner gate before a new screen remains.

### Subsequent owner-requested Docker cleanup

Repeated builds filled C: again. After checking current containers, source references, backup/input/base/rollback tags and recorded image dependencies,27 obsolete project build/test images were removed without force; all containers/volumes stayed. Exact-ID unused/unshared cache cleanup freed21.3GB internally. The first Windows administrator launch was canceled; the owner explicitly requested retry. Docker-data-disk-only trim and detached offline compaction then returned about33.8GB to C:, leaving about43.6GB free immediately afterward. All24 containers,118 volumes,73 retained image IDs and the13 previously running services were verified, with native/Classroom health restored. No volume prune/reset, app-data deletion or unrelated WSL shutdown. Disk maintenance is separate from application acceptance; later builds consume some free space.


## Classroom server presentation and source consistency verified — 2026-12-04

Installed **Shell0594f1cda52b160e8f028db3bb4ed68e1002f0051c531d46c01df6d7bf95dd80 / Classroom2f6a2a4ca9592512ffe5b5bdcf7d9accbbb71f603d23098cc52b0bae51f79543**. Native APIe73624c4, Gatewayfd075e2b and the private worker remain unchanged. Work-order1/UI-COH-01 remains active; no whole UI/branding/capability or step2 acceptance is claimed.

### Changed and preserved

The shared source inventory now supplies a guarded12-module Classroom build overlay. Existing reviewed generator, export, metadata, repository and workbench presentation reaches the actual engine runtime as well as the joined UI. Native database diagnostics, project-context guidance and connector metadata use Camus. TokenDance app attribution derives its homepage from canonical brand.json; the original host policy, header name, caller Authorization and non-target requests remain. Sixteen original asset paths serve canonical marks. Both source trees, locks, technical IDs, native fonts, JSON/schema/format keys, imports, original grant/role logic, custom options and learner content stay original.

Fresh context preparation validates all native source hashes, literal matches, output boundaries and assets before writing. Canonical assets regenerate from source rather than relying on an old public cache; the fresh context reproduces all30 original context files byte for byte. Test contexts may use only a specifically named direct child of the system temporary directory; CI keeps the checkout and compiler read-only. Native package/build/runtime digests are pinned; the original pnpm build pipeline and its preparation scripts run without network or dependency installation. Runtime configuration and native Server Action40bf100f2e3e30202ac431e82379f6b1ca7371717c remain identical. The UI Dockerfile now copies locked dependency trees before mutable application source, retaining runtime paths and reducing unnecessary repeated dependency snapshots. Actual old/new tree hashes verify identical file bytes, modes and symlink targets for both copied node_modules trees and native workspace packages. No dependency or native behavior patch is introduced.

### Executed evidence

- Full **94 Shell tests** pass, including a final isolated run from a read-only source copy with no node_modules or generated assets, only the existing exact TypeScript compiler and a bounded non-executable temporary filesystem. The18 branding cases are also rerun after final context-boundary hardening. New checks cover native AST operations/imports/mapping keys, actual attribution behavior and all-input-before-output/source-preservation rules. Existing native branding audit still covers92 files, now54 direct replacements/79 translation templates/18 preserved references/one starter module. The additional non-brand-text homepage expression is whole-source guarded.
- Original native baselines and adapted copies both pass **307 tests,3 skipped across14 files**, covering attribution/native client transport, database requirement, product context/project packages, compaction, canonical metadata, HTML/PPTX and Hyperframes emitters. Four exact expected-copy expressions in three test/snapshot files change only in isolated read-only copies: two app-name assertions, one parameterized guide regex and one HTML title. All other bytes/branches/fixtures/skip conditions and host sources remain. The emitted video title/README are exercised by the native emitter suite, not a video UI/render acceptance.
- Production **07ddc56787** verifies actual compiled Classroom system messages and its12-file receipt alongside the complete prior native synthetic-stream/frame/draft/history/Settings/material/context/CAS/readiness and22-state approval profile:566 measured text runs/minimum5.16/zero failures, actual file effects and no cross-engine main-frame documents/SSO/page errors.
- Production **fac213603c** passes the saved Classroom/export profile:40 native states plus4 offline-player states,44 contrast captures/1,077 runs/minimum4.76/zero failures. Original slide/choice-quiz/report/reopen, responsive drafts, presentation/return, both light palettes, actual offline HTML/opaque interactive content and all seven further document/resource download variants remain. Native structures, narration, learner strings containing engine names and sandbox/CSP remain. Desktop menu and phone offline-player captures are visually rechecked. This does not imply actual generation, AI grading, MP4 render, narrated HTML or configured provider execution.

Exact eight-volume no-egress upgrade/restart/older-image rollback now includes the new Classroom and Shell together, alongside the full25 native API; the clone is removed. A new encrypted vault/native metadata/session-ID snapshot and two-image rollback precede installation. Saved ChatGPT account/gpt-6.2-sol, native settings/all-workspace conversations/volumes/25 ready packages and the other8 owner service IDs remain. No owner desktop control, real provider/login request, migration or new dependency. Source-only recovery/publication/CI receipts follow the source checkpoint; PR1 stays draft/unmerged, and raw QA stays local.

Failed attempts remain private: using the joined UI's Webpack invocation for the native Classroom build exposed native binary/browser-import errors. Restoring the engine's original pnpm build pipeline succeeds; no native parser/media function was removed or stubbed. Expected branding assertions/snapshot differences were reviewed individually rather than updating unrelated snapshots.

### Reproduce and remaining scope

Run deploy/prepare_classroom_identity_context.py and build the generated Dockerfile's builder/runtime targets from the pinned local inputs, plus the immutable continuous context. Run Shell tests from apps/shell and the14 native test files named above; preserve the exact four test-copy expectations only. Run the prior full production flags with CLASSROOM_IDENTITY_CHECKS=1 and UI_TOOL_PERMISSION_CHECKS=acceptance. Separately run UI_BRANDING_AUDIT=classroom, CLASSROOM_EXPORT_CHECKS=1 and CLASSROOM_EXPORT_FORMATS=1 with the same candidate flag and full material/readiness/native fixture. Exact action manifests are checked before startup. Rehearse eight-volume recovery and image-only maintenance before install; preserve private receipts.

Next remains work-order1: remaining pane-level redundancy/navigation and native system/skill/media/historical-message presentation, emitted video/narrated/import variants and the open dynamic UI/error/cancel/retry ledger. Original video UI feature flags are preserved; an absent native menu is not accepted as a video workflow. Full keyboard/forced-dark/zoom/performance/language states, canonical Settings/provider execution/material delivery/central Skills/all three journeys/operations remain. All118 requirements/32 tasks remain, with the existing owner gate before a new screen.


## Classroom pane and shared tooltip coherence verified — 2026-12-04

Installed **Shell14a97c697d079ad400b82d57d03192ad31fd7d7f22de2dbeb7bdc354edf90547**; Classroom2f6a2a4c, APIe73624c4, Gatewayfd075e2b and the private worker stay unchanged. Work-order1/UI-COH-01 remains active. This closes the directly tested pane/tooltip defects; it does not accept the whole product UI, capabilities or step2.

### Observed problem and change

Production04b955c54f reproduces a duplicate native Home/brand inside the shared Camus frame. The guarded joined-UI PageRail adapter now keeps one shared Home destination and a compact native rail header, preserving the original collapse/resize/thumbnails/selection and shortcut hooks. The native resize grip gains a localized keyboard separator and visible focus: Left/Right adjust10px, Home/End reach the original170/400px limits through the same native width setter. Resize keys do not change the selected scene. These changes apply to the joined build; the host upstream tree and original standalone frontend remain unchanged.

Productionc6368ba5ff passed native interactions but exposed a shared Home tooltip obscuring the first scene ordinal after Back. Shared dock tooltips now use opaque canonical palette colors and dismiss on Escape without moving focus or swallowing native Escape handling; a fresh focus or pointer entry can reopen them. No native capability, setting, grant, format, package or learner content is removed or rewritten.

### Actual verification and recovery

- **94 Shell tests**, immutable no-network frontend build, source checks and118/32/3/15/8 scope checks pass. No dependency or upstream source change. Existing native307/3-skip and2,694/79-skip engine baselines from the preceding checkpoints remain recorded; they are not rerun or newly accepted for this first-party UI increment.
- Production **63da591cd2** passes46 native Classroom states plus4 actual offline-player states: **50 contrast captures/1,215 text runs/minimum4.76/zero failures**. Existing choice submission/report/reopen, responsive drafts, presentation/return, both light palettes, actual offline HTML/opaque interaction and seven additional original export variants remain. The added pane checks exercise real keyboard traversal/focus, width bounds, unchanged selection, pointer drag, collapse/expand, native S shortcut, shared Home and browser Back with retained width/scenes.
- Dedicated actual tooltip crops and computed opaque-color checks pass in Graphite, Daylight and Paper, with respective ratios16.04/14.00/12.05. Escape dismissal, retained focus and keyboard reopening pass in all three. Pointer reopening is implemented but not separately accepted by this run. Desktop pane and light tooltip captures are visually rechecked; no owner desktop input is used.
- Production **e23e898e59** passes the complete existing native synthetic-stream/draft/history/Settings/material/context/CAS/readiness and22-state approval profile: **566 text runs/minimum5.16/zero failures**, actual permission file effects, served native copy/calendar download and no cross-engine main-frame documents, SSO handoffs or page exceptions. This does not constitute a real configured provider execution.
- Exact eight-volume no-egress upgrade/restart/older-image rollback passes; the clone is removed. A new encrypted vault/native metadata/all-workspace conversation-ID snapshot and image rollback precede Shell-only installation. Saved ChatGPT/gpt-6.2-sol, settings/conversations/volumes/25 ready packages and all other9 owner service container IDs are preserved. No real login/model request, migration or owner desktop control. Source-only backup/publication/CI receipts follow the commit; PR1 stays draft/unmerged and raw QA stays local.

Failed attempts are retained privately. The first candidate test assumed an expanded rail; the next used programmatic focus without keyboard focus visibility. Both harness assumptions were corrected without changing native behavior. The subsequent tooltip occlusion is a real observed defect and is corrected in the installed build above. Build-only cache cleanup reclaimed4.201GB internally with every retained image/container/volume reference unchanged; free space was17.4GB after the completed recovery rehearsal. Disk maintenance is separate acceptance.

### Reproduce and remaining scope

Build a fresh continuous context from the pinned local inputs. Run deploy/tests/check_combined_native_sso.py with the existing complete continuity/context/material/readiness flags plus CLASSROOM_IDENTITY_CHECKS=1, CLASSROOM_PANE_COHERENCE_CHECKS=1, UI_BRANDING_AUDIT=classroom, CLASSROOM_EXPORT_CHECKS=1 and CLASSROOM_EXPORT_FORMATS=1. Separately run the complete approval profile with UI_TOOL_PERMISSION_CHECKS=acceptance and NATIVE_RUNTIME_COPY_CHECKS=1. Keep exact-image clone/install/source/CI receipts private.

Continue pane/control redundancy and navigation, remaining system/skill/media/historical variants and the dynamic UI/error/cancel/retry ledger. Native video UI/render, configured advanced providers, all-tool/job recovery, complete languages/forced-dark/zoom/performance and the complete three journeys remain open. No whole parity row is promoted, no step2 promotion, and the existing owner gate before a new screen remains.


## Native Chat interruption, loading recovery and truthful status verified — 2026-12-04

Installed **Shellbf2a7c9470bbac5aa44854bcede5100ad7d65de92da113ac66fc1211dc3d6927**. Classroom2f6a2a4c/APIe73624c4/Gatewayfd075e2b/private worker remain unchanged. This is bounded work-order1/UI-COH-01 evidence, not all jobs/providers, all UI or step2 acceptance.

### Observed defect and preservation boundary

Actual native cancellation released the turn and displayed the original Stopped marker, but its activity summary still said Done. A first-party predicate now reads only the native done/error event's cancelled status when no longer streaming; the guarded joined-UI adapter uses the existing localized Stopped label in both ordinary and named-answerer summaries. No transcript/event/status is rewritten. Native cancellation, timing, trace disclosure, answerer identity, content and controls remain. Success, ordinary failure, active streams and learner content keep their existing presentation. Four predicate cases plus the original source checks pass; no host upstream source or dependency changes.

### Executed evidence

- **98 Shell tests**, no-network immutable frontend build and scope118/32/3/15/8 pass. The original engine baselines from preceding checkpoints remain recorded; they are not rerun or newly accepted for this narrow first-party increment.
- Production **5322b270a3**, with exact current engine/gateway images, passes actual native pointer Stop at1440x900 and keyboard Stop at390x844, released native ownership, persisted partial replies, correct Stopped summaries, a successful subsequent turn and Classroom/Chat reopening. Cancellation never reaches the fixture's not-stopped completion marker; each submitted user turn is present once.
- Fresh isolated browser contexts copy only the disposable fixture's cookies, excluding browser caches. A held real session GET shows the native loading state; Cancel returns to Chat and a released late response cannot restore the cancelled route. A503 session GET on phone keeps the original session URL, shows the original failure/Retry controls, and keyboard Retry restores the real saved transcript in the same frame. No real provider/OAuth request or owner desktop operation is used.
- **10 production recovery captures/203 measured text runs/minimum6.79/zero failures** pass, alongside the complete original synthetic-stream/draft/history/Settings/material/context/CAS/readiness profile. Phone Stopped and failed-load controls are visually rechecked. This does not accept all palettes/languages/socket failures or other jobs.
- Production **666ae42be2** confirms unchanged actual Allow/Deny/Skip/Overwrite effects, paused/reloaded/two-tab/completed/delayed-formatting approval states, native copy/calendar download and complete existing continuity/material/readiness checks: **22 captures/566 runs/minimum5.16/zero failures**. No cross-engine main-frame documents, SSO handoffs or page exceptions occur.

The exact eight-volume no-egress upgrade/restart/older-image rollback passes and the clone is removed. A new encrypted vault/native metadata/session-ID snapshot and image rollback precede Shell-only installation. Saved ChatGPT/gpt-6.2-sol, native settings/all-workspace conversations/volumes/25 ready packages and all other9 owner service container IDs stay unchanged. No migration or dependency. Source-only independent recovery/publication/CI receipts follow the commit; PR1 stays draft/unmerged and raw QA stays local.

Failed diagnostic runs remain private. e230e69c8d used an older Gateway and is not exact installed-build acceptance. It and7edd9a9ca0 exposed a harness lookup of the untranslated loading key rather than the native English value with an ellipsis. That lookup now uses the original locale. ba40a7ede1 passes the new recovery states but the old final assertion assumes only one synthetic reply; legitimate subsequent replies made its locator ambiguous. The final assertion now chooses the last matching saved reply, and5322b270a3 passes the complete run. The Done/Stopped conflict is an actual presentation defect, distinct from those harness issues.

### Reproduce and remaining scope

Run deploy/tests/check_combined_native_sso.py with the complete native/direct-workspace/frontend/context/material/readiness flags, NATIVE_IDENTITY_CHECKS=1, NATIVE_SYSTEM_COPY_CHECKS=1, CLASSROOM_IDENTITY_CHECKS=1 and CHAT_RECOVERY_CHECKS=1. The driver requires the full isolated fixture, freezes image IDs and uses the reviewed current Gateway. Separately run UI_TOOL_PERMISSION_CHECKS=acceptance with NATIVE_RUNTIME_COPY_CHECKS=1. Preserve exact-image recovery/install/source/CI receipts privately.

Remaining: socket/provider failures and uncertain submissions, other tool/subagent/engine jobs, historical system-copy presentation, saved Books/Knowledge/Watching/Mastery/editor/partner/memory families, full media/export/import and all configured journeys. All118 requirements/32 tasks remain. Continue work-order1; no whole parity row or phase is promoted, and the existing owner gate before a new screen remains.


## Saved Book reader and native panel coherence verified — 2026-12-04

Installed **Shellcaf25ad7b4675cb8be4475d30fc8603c10ce3f9a314e46c39a349db53f4caa47**; Classroom2f6a2a4c/APIe73624c4/Gatewayfd075e2b/private worker stay unchanged. Work-order1/UI-COH-01 stays active. This accepts the named saved-text Book states, not generation, all Book functionality, all UI or step2.

### Observed defects and correction

Exact installed-Bf baseline54a24ef8f3 reproduces the floating Book Chat button covering native chapter navigation. Earlier saved-data captures01cb78a2ca additionally show narrow title/control overlap, clipped controls and crowded footer/progress. Intermediate8643ae4bc9 exposes Book Chat keyboard resizing also navigating from chapter2 to chapter1. These are actual control/layout conflicts, separate from harness issues below.

Four exact-source build adapters and scoped Camus CSS keep the original native components. Reader headers/footers adapt to the available reader column, including beside native Chat; short-window styling keeps the reading area usable. The collapsed outline has its own text gutter; the expanded outline uses opaque shared palette material. Original footer controls, progress and keyboard chapter reading remain. PageReader now respects already-handled keys before its native navigation, so Book Chat's existing resize keys keep their own meaning.

The original Chat launcher and structure action use the native PageBarSlot extension and shared header. Handler, visibility/grant conditions and original BookChatPanel stay native; the launcher no longer floats over page controls. On narrow windows native Chat is a contained raised pane. Close/Send get native localized accessible names, Escape closes and focus returns through the originating component's button ref. Native stored width, resizing, input, context, conversation/attachment/tool machinery, advanced editor/regeneration options, data/exports and actual source trees stay intact. There is no generic replacement chat, new dependency or native data conversion.

### Executed evidence

- **101 Shell tests** and the immutable no-network frontend build pass. New tests execute the actual adapted native keyboard callback: a handled resize key cannot also navigate; ordinary chapter arrows and original editable/modifier exclusions remain. All reviewed source hashes/imports/expressions parse and both native trees remain unchanged. Earlier complete native engine baselines remain recorded; they are not rerun or newly accepted for this narrow first-party increment.
- Production **8e352beb89** passes **23 captures/497 measured text runs/minimum4.51/zero failures**. A disposable native Book/Proposal/Spine/Page/Block fixture uses the original storage and ready text chapters, without compilation or model generation. Actual chapter/paragraph keyboard navigation, bookmarked/visited native readback, shared Home/Back/reopening, seven viewport sizes including320x640 and640x360, both light palettes at desktop/phone, native Markdown download and cleanup pass. All captured header/footer/Chat/outline geometry findings are zero.
- Original native Book Chat opens from its one header control, including keyboard activation on phone. Desktop native keyboard resizing keeps chapter2 selected; input works, Close/Escape and focus return pass, and the pane remains inside the workspace at1440x900,390x844 and640x360. Native outline open/block jump/close and expanded phone header are exercised. Book Chat AI turns, unsent-draft persistence and complete attachment/tool behavior are not inferred from these UI checks.
- The full existing native synthetic-stream/draft/history/Settings/material/context/CAS/readiness profile passes with no main-frame cross-engine documents, SSO handoffs or page exceptions. All Book UI actions use disposable stored content; common transport checks use a local synthetic provider. No real provider/OAuth request or owner desktop operation occurs.

Exact eight-volume no-egress upgrade/restart/older-image rollback passes and the clone is removed. A new encrypted vault/native metadata/session-ID snapshot and image rollback precede Shell-only installation. Saved ChatGPT/gpt-6.2-sol, native settings/all-workspace conversations/volumes/25 ready packages and all other9 owner service container IDs stay unchanged. Source-only independent recovery/publication/CI receipts follow the commit; PR1 remains draft/unmerged and raw QA stays local. This refines original native screens; it creates no new screen or capability.

Failed attempts remain private.377e001600 initially selected a hidden duplicate title;01cb78a2ca assumed Appearance's engine marker, so the harness now waits for the actual shared Appearance panel. The seed now includes a native proposal/spine consistent with its ready status; no product behavior was changed to compensate for an incomplete fixture.8643ae4bc9 is the real resize/navigation conflict.805afecc67 inspected focus before the next frame; the final ref-based focus target and actual focus wait pass. c140da0c58/c4e1f7c7be/9a6311bec7 sampled outline geometry while its native close transition was still in progress; the final check waits for the actual collapsed width. Diagnostic9a6311bec7 collected all23 palette/export states and passed separate contrast analysis but failed geometry, so it is not acceptance. 8e352beb89 supersedes those attempts.

### Reproduce and remaining scope

Build a fresh continuous context from the existing pinned local bases. Run deploy/tests/check_combined_native_sso.py with the complete direct-workspace/native/frontend/context/material/readiness flags, NATIVE_IDENTITY_CHECKS=1, NATIVE_SYSTEM_COPY_CHECKS=1, CLASSROOM_IDENTITY_CHECKS=1 and SAVED_BOOK_UI_CHECKS=1. SAVED_BOOK_UI_ONLY=1 is a bounded diagnostic and cannot substitute for the complete profile above. Preserve exact-image recovery/install/source/CI receipts privately.

Remaining Book compilation/source anchors/chat turns/drafts/quizzes/review/other block types, rich editing and full error/recovery remain open, alongside Knowledge/Watching/Mastery/editor/partner/memory families, media/import, provider/tool jobs, full keyboard/language/forced-dark/zoom/performance and all configured journeys. All118 requirements/32 tasks remain. No whole parity row or phase is promoted; continue work-order1 and retain the existing owner gate before a new screen.

## Native Knowledge organization and responsive panes verified — 2026-12-04

Installed **Shellbadc5ac62b19378f369b6dfcd1d658c3394fb8a63a20457db90925387bdc5cfa**; Classroom2f6a2a4c/APIe73624c4/Gatewayfd075e2b/private worker stay unchanged. Work-order1/UI-COH-01 remains active. This verifies the named native organization/setup UI, not complete Knowledge functionality or step2.

### Observed defects and correction

Production25a5b47b77 on the prior installed image reproduces a76px preview column at320px, folder rows without keyboard semantics and Paper Account-library badge contrast4.39/4.40. Four exact-source build adapters mark the native KnowledgeBaseDetail, KbFilesTab, KbDocumentList and no-source KbFilePreview; shared CSS uses those bounded roots. Narrow file/preview panes stack, native file-list collapse becomes a horizontal strip, short/narrow workspaces scroll and preview height remains usable. Native provenance text uses the shared palette foreground. Folder rows gain named button semantics, expanded state, focus indication and Enter/Space using their original toggle handler; native pointer/drag/drop behavior stays. The existing section buttons expose one current page; original Expand/Collapse controls use existing localized Show/Hide file-list labels.

All original sections, native file/preview renderers, upload/index/version/source/settings operations, grant conditions, RAG/provider identities, schemas and data formats remain. Original source trees stay unchanged. No new dependency, replacement Knowledge implementation, fabricated file/index or provider configuration is introduced.

### Executed evidence

- **104 Shell tests** pass, including execution of the actual adapted native folder keyboard callback for Enter/Space, unrelated keys and original modifier behavior. Reviewed source hashes/imports/expressions parse and both native trees remain unchanged. The final immutable no-network frontend context is bc6a4d693b. Earlier full native engine baselines remain recorded rather than newly claimed for this first-party presentation increment.
- Production **6ebe624fcc** passes **23 captures/633 sampled text runs/minimum4.51/zero failures**. It creates an actual disposable native LlamaIndex Knowledge resource, creates notes through the original folder UI, reads its native files API, toggles it by keyboard and verifies expanded state. All seven original sections (Files, Add documents, Linked folders, GitHub, Web, Index versions and Settings), file-list collapse/reopen, shared Home/Back/readback and seven sizes including320x640/640x360 pass. Snow/Paper and Cream desktop/phone palettes retain readable text; preview height/reachability, workspace bounds and document overflow checks pass.
- Full original synthetic-stream/draft/history/Settings/material/context/CAS/readiness regressions pass alongside these states, without main-frame cross-engine documents, SSO handoffs or page exceptions. All Knowledge actions use disposable native data, deleted through the original API; transport regression uses a local synthetic provider. No real model/OAuth request or owner desktop operation occurs.
- Private visual review of actual desktop/phone/light/short-window captures: backdrop2, glass2, separate panels2, pill/round controls2, dock2, dense native content1, one accent2, typography/contrast2, copy/cleanliness2, inherited motion1: **18/20, no zeros**. This is agent review, not owner approval. Differences from dashboard reference: native master-detail context, source tabs, honest empty state, native RAG identity and stacked narrow panes. No invented activity or new screen; motion/reduction/performance remain open. Raw captures stay in private test artifacts.

The first candidate8b06eeb471 passed22 automated states but visual review exposed a vertically squeezed preview at320px. That pass is not final acceptance. The final check adds actual preview-height and scroll-into-view assertions and a23rd capture; the narrow root scroll/minimum body correction keeps all content reachable.25a5b47b77 remains the failed baseline. Intermediate restored-data rehearsal evidence for8b06 is superseded by the exact final image rehearsal.

Exact eight-volume no-egress upgrade/restart/older-image rollback passes and the clone is removed. Fresh encrypted vault/native metadata/session-ID snapshot and image rollback precede Shell-only installation. Saved ChatGPT/gpt-6.2-sol/settings/all-workspace conversations/volumes/25 native ready packages and all other9 owner service container IDs stay unchanged. Source-only independent recovery/publication/CI receipts follow commit; PR1 stays draft/unmerged and raw QA stays local. Existing native screens are refined; no new screen or capability is created.

### Reproduce and remaining scope

Build a fresh continuous context from the pinned local bases/assets. Run deploy/tests/check_combined_native_sso.py with the complete direct-workspace/native/frontend/context/material/readiness flags plus NATIVE_IDENTITY_CHECKS=1, NATIVE_SYSTEM_COPY_CHECKS=1, CLASSROOM_IDENTITY_CHECKS=1 and KNOWLEDGE_UI_CHECKS=1. The driver requires the full materials/native Classroom fixture and current gateway; this is not a reduced standalone UI acceptance. Preserve exact-image recovery/install/source/CI receipts privately.

Actual upload requires a valid native embedding binding and the original prerequisite guard remains. This UI fixture does not bypass it. Document upload/parsing/indexing/retrieval, saved rich previews, jobs/failures/cancellation/retry, provider-specific sections and grants remain open. No native Ready label, menu or configuration badge closes those capabilities. Remaining Watching/Mastery/editor/partner/memory families, Book/Chat/tool/provider recovery, media/historical/other languages/forced-dark/zoom/performance and all configured journeys remain. All118 requirements/32 tasks/all three equal journeys stay in scope; no whole parity row, work-order1 exit or phase promotion.

## Native video study, transcript and notes verified — 2026-12-04

Installed **Shelld16a2abde38c08eb859f42edc40d2a0252d88857a5bcabf46c1c58014fbfb416**; Classroom2f6a2a4c/APIe73624c4/Gatewayfd075e2b/private worker stay unchanged. UI-COH-01/work-order1 remains active. This verifies the named stored-video UI, not ingestion/transcription, all Reading/video capabilities or step2.

### Observed defects and correction

The pinned native Watching documentation places current video study inside Reading. Old Watching links are original compatibility/migration routes; Camus does not create another video application or migrate owner data in this increment. The fixture uses ReadingStore.ingest_units and ReadingCatalogStore.upsert_material, preserving original schemas. An approved local ffmpeg generates a24-second WebM test pattern; three explicitly saved transcript units/timestamps are fixture content, not transcription output. No external video/model/account service is accessed.

Baseline22b2aa814f on the prior image reproduces an actual pointer failure: the fixed-height flex flow collapses its transcript card so Next transcript match cannot receive clicks. A guarded MediaReadingStage adapter marks its root/flow and names the existing New/Edit note textarea using original translations. Scoped CSS gives the flow natural height and prevents its panels from collapsing inside the original scroller. Native player, transcript search/follow/caption/locator handlers, fullscreen, notes/optimistic state/retry, position/context and companion remain original. No source tree, schema, provider, grant, dependency or data format changes.

Intermediate actual captures expose Follow playback3.32, note-save error3.81, active transcript4.03/4.14 and Cream Current passage4.41 contrast. Scoped palette foreground, retained accent edge/rim and tinted error ink fix these states. Original control state and native error/retry behavior remain. Video content/browser controls keep their native presentation.

### Executed evidence

- **104 Shell tests** and the immutable no-network frontend build pass; exact-source reviewed expressions parse with unchanged import bindings and LF/CRLF behavior. Final context5f8ce4ae1f. Both native trees stay unchanged. Earlier full native engine baselines remain recorded rather than newly accepted for this narrow first-party increment.
- Production **2ac0c28276** passes **23 captures/484 sampled text runs/minimum6.47/zero failures**, seven viewport sizes including320x640/640x360 and three palettes. The browser decodes and plays the generated WebM, pauses it and seeks through actual native transcript search/match controls. Notes capture locator2/#t=8 before playback moves to16; a controlled503 save response keeps the draft, retry saves through the real native API and readback preserves the anchor. Shared Home/Back/reopening, editing the same note ID, Escape discard and actual acknowledged deletion/readback pass. No AI or transcription is inferred from these operations.
- Native fullscreen entry/exit passes in the isolated active test tab. Phone captures exercise both companion sheet and unobscured player; a phone note editor/Escape is checked. All recorded horizontal workspace bounds, overflow and note-name findings are zero. Native inner scrolling remains available for content taller than a short viewport.
- Full original synthetic-stream/draft/history/Settings/material/context/CAS/readiness regressions pass without main-frame cross-engine documents, SSO handoffs or page exceptions. Disposable video/collection/conversation/note data use native cleanup; fixture resources are removed, all pre-existing IDs/volumes retained and the test port closes. No owner desktop operation or real provider/OAuth request occurs.
- Private visual review of actual desktop/phone/light/fullscreen captures: backdrop2, glass2, separate panels2, pill/round controls2, dock2, dense native content1, one accent2, typography/contrast2, copy/cleanliness2, inherited motion1: **18/20, no zeros**. Agent review only, no owner/new-screen approval claim. Differences from dashboard reference: content-led video stage, contextual transcript/notes, native companion, generated test-pattern content and natural inner scrolling. No decorative dashboard data; motion/reduction/performance remain open. Raw QA stays in existing private test artifacts.

Failed attempts remain recorded.ef305f0f2f used the wrong textbox role for the native search input; the harness now uses searchbox.22b2aa814f is the actual collapsed-control baseline.aa5baafe93 validates note operations/narrow states but fails fullscreen because its isolated tab was not active; the existing Classroom harness already requires bringToFront, now used here without changing application permissions. Its diagnostic contrast failures are not acceptance.076504f586 passes20 states but reads deletion before the native optimistic request finishes; final testing waits for the actual DELETE response/readback. It also exposes the final active-cue/passage contrast defects.2ac0c28276 supersedes these attempts and covers both light phone sheet and player.

Exact eight-volume no-egress upgrade/restart/older-image rollback passes; clone removed. Fresh encrypted vault/native metadata/session-ID snapshot and image rollback precede Shell-only installation. Saved ChatGPT/gpt-6.2-sol/settings/all-workspace conversations/volumes/25 native ready packages and all other9 owner service container IDs stay unchanged. Source-only independent recovery/publication/CI receipts follow commit; PR1 stays draft/unmerged, raw QA private and unrelated work preserved. No new screen, provider or capability is created.

### Reproduce and remaining scope

Build a fresh continuous context from the pinned local bases/assets. Run deploy/tests/check_combined_native_sso.py with the complete direct-workspace/native/frontend/context/material/readiness flags plus NATIVE_IDENTITY_CHECKS=1, NATIVE_SYSTEM_COPY_CHECKS=1, CLASSROOM_IDENTITY_CHECKS=1 and SAVED_VIDEO_UI_CHECKS=1. The driver requires the full native fixture; its seed executes only in the disposable service child process. Preserve exact-image recovery/install/source/CI receipts privately.

Native uploads/import/transcription, YouTube/Bilibili/Invidious, actual legacy compatibility migration, unsupported/missing captions and player failures, notes concurrency/recovery, actual AI study and remaining media/permission/language/forced-dark/zoom/performance states remain open. Mastery/editor/partner/memory, complete Knowledge/Book/provider/tool states and all three configured journeys remain. All118 requirements/32 tasks stay in scope; no whole parity row or phase is promoted.
