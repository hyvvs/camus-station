# UI-COH-01 — coherent native Chat and shared controls

State: active, with the bounded existing Chat refinements below installed and verified. Full related-state/product-wide audit and owner visual review remain. Follow the consolidated [execution plan](../EXECUTION-PLAN.md) and [quality ledger](quality-gates.json). Tasks S2-02/03 and S7-01/03; all118 requirements remain.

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
