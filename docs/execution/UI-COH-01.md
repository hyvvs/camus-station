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
