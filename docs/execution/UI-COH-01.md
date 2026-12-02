# UI-COH-01 — coherent native Chat and shared controls

State: active baseline audit; no fix or acceptance claimed. Follow the consolidated [execution plan](../EXECUTION-PLAN.md) and [quality ledger](quality-gates.json). Tasks S2-02/03 and S7-01/03; all118 requirements remain.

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

Pending: implement shared containment/header controls/inverse semantics/branding, expand remaining interaction/theme/focus/zoom/state coverage, then exact-image production acceptance/captures/rubric, preservation rehearsal and applicable owner review. No UI fix is installed by this baseline checkpoint.
