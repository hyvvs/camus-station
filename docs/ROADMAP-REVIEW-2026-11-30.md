# Original merge roadmap review - 2026-11-30

We are partway through Phase 1. The integration foundation and shared appearance are substantially ahead of functional engine acceptance. This is not a completed merge: no whole feature row has yet met the project's full merged-build acceptance rule.

## What you originally asked for

One learning product containing every capability of pinned DeepTutor v1.7.4 and OpenMAIC v1.5.0, with one coherent desktop, shared settings and data, official ChatGPT access, and a complete cross-agent Skills system. No functionality silently removed and no feature accepted from source presence alone.

I reread the supplied original briefing and glass-desktop addendum, MERGE-PROGRAM, PARITY-MATRIX and SKILLS-HUB, and checked their claims against first-party source and committed production/test evidence. The matrix contains 118 requirements: 37 DeepTutor, 27 OpenMAIC and 54 integration requirements. All still require full acceptance; 0 currently carry the whole-row verified status. That does not mean zero development: the matrix deliberately does not promote partially tested features.

Your latest changes are recorded in ADR 0012: Camus Station with a fully abstract mark; direct personal workspace access, with no local username/password step; AI providers connect in Settings. The native owner ID/data remain stable. Those explicit changes supersede the earlier local sign-in UX. They do not remove unrelated upstream capabilities or authorize shared/public hosting.

## Where the original phases stand

| Original phase | Current state | What remains |
|---|---|---|
| 0: inventory, pins, licenses, spikes, baselines | Research/inventory and many spikes exist; G1 was approved | Complete full-runtime/optional dependency baselines, reconcile existing failures and finish resource/upgrade evidence |
| 1: one shell, one deployment, identity, settings, first real skill chat, Hub/runner | In progress; one native chat and a bounded real skill/tool turn now pass | Full starter/tools/restart/classroom acceptance; full native runtime; complete settings/skills/native dispatch |
| 2: materials, classroom capability and learning-event bridges | Not implemented as cross-product workflows | Shared materials in both directions; Teach as a classroom; quiz/PBL events into Memory/Mastery |
| 3: consolidate duplicate settings, identity, materials, memory, i18n | Appearance and some connection ownership established | Complete overlap decisions, reversible migrations where needed, all settings/providers and common language source |
| 4: hardening/release | Not reached | Security/advisories, backup/restore, observability/load, full accessibility/performance and release license review |
| 5: every parity requirement verified | Not reached | Actual merged-build acceptance evidence for all 118 rows |

## Concrete working foundation

- Both pinned engines are in the same repository and persistent local Compose deployment. Caddy routes native HTTP, WebSocket and SSE. Host-specific cookies and one-use SSO have actual production-browser evidence.
- Shared Camus chrome, dock, navigation, command entry and appearance controller mount in the shell and both native roots. Production responsive screens and sampled text/background contrast checks exist.
- Built-in/custom palettes, background management, separate blur/opacity controls and editor theme mapping have actual browser tests. Complete all-screen accessibility and performance still need verification.
- Connections stores encrypted provider records, implements the official OAuth protocol and internal Responses bridge, and applies/restores chat defaults through both actual native settings APIs. Unknown native fields, explicit task roles and locks are preserved.
- Generic and skill conversations now use full native DeepTutor chat with Camus styling (ADR 0014). Legacy mappings/transcripts remain. The reviewed Socratic binding has actual native kept-active/pause/resume/end and draft/answer/binding reload evidence. One installed ChatGPT turn successfully used read_skill and completed with a tutoring question; complete starter journeys are still unverified.

These statements have bounded evidence. A configured model name, a model-catalogue response or a synthetic provider reply is not evidence of a completed learning session.

## Main functional gaps

| Area | Actual limit today | Requirement references |
|---|---|---|
| Real model workflows | Installed real basic reply and one native read_skill Socratic question completed without server errors. Exact final-answer data/prose and binding survived reopen/reload. Full Socratic journey, other tools/stop/retry, server restart, generated classroom and local Ollama 7-8B acceptance remain; earlier failed attempts are retained as historical failures | A1-A4, B1-B7, C12, C22, C43-C48 |
| Native runtime completeness | Current owner deployment uses the limited core/server profile. Optional wheels/services are not all installed. The observed defusedxml import was repaired with hash-pinned PSF 0.7.1; protected native configuration routes and a non-migrating Progress read projection were restored. Three optional resource indexes still return 404. Workbench/render/media/local-model services are conditional | A4-A17, A21-A37, B8-B12, B17-B27 |
| Provider/settings coherence | One shared Settings registry/frame now preserves all native sections and native save/draft controls, refined into eight purpose-led groups. Shared Connections maps chat defaults; vendor-specific roles, capabilities, non-chat services, tier defaults, first-run wizard and full usage UI still need canonical mapping | A18-A19, B13, C3, C46-C47, C54 |
| Skills Hub | Current Skills page is two navigation cards. It is not the requested browse/install/marketplace/launcher/builder/outputs Hub | C9-C10, C16, C19-C21 |
| Skill execution and compatibility | Separate first-party skill-runner service and its complete hostile-skill acceptance are absent. Native sandbox/spike code is not the required integrated runner. Plugin/tool/path/hook translation and all native surfaces remain | C11, C13-C18, C27-C38 |
| Starter/corpus proof | Three complete starter experiences and every documented usage are not demonstrated. The pinned 50-skill inventory/first-pass 119 usage groups are an inventory, not executed compatibility evidence | C12-C14, C18, C38 |
| Unified data | No working materials/KB bridge, classroom-from-tutor action, or classroom results to Memory/Mastery workflow | C4-C6 |
| Desktop completeness | Keybinding editor/conflict resolution, global content search/terminal mapping, complete command coverage, i18n and all canonical Settings categories remain | C7, C41-C42, C52-C54 |
| Final quality | Whole upstream baselines are not green; full WCAG/performance/security/license/backup acceptance and owner visual/G2 approval remain | A24, B14, C8, C42, release gates |

## Evidence limits that matter

The most recent completed upstream checks before this change were Tutor frontend 1,407 Node + 1,464 unit tests, and 1,094 focused classroom identity/settings/model/SSRF tests. They do not establish every backend feature. The prior full classroom run recorded 16,346 pass / 40 fail / 922 skip; a later full run crashed. Those are unresolved, not a passing baseline.

The original roadmap's three-click starter onboarding, 90% Full/Adapted corpus rate, 90% documented-usage pass rate and 100% for all three starters remain mandatory. None has been demonstrated.

## Next engineering order

1. Review the installed native-chat consolidation and refined Settings. Existing ChatGPT access is connected and selected in both native defaults; do not reconnect or repeat activation. Basic reply plus one native read_skill tutoring turn and exact answer/binding reopen/reload now pass. Complete the Socratic journey, other tools, stop/retry/server restart and generated classroom acceptance.
2. Complete the native runtime/dependency/service matrix and canonical provider/capability settings. Then build the full Skills Hub, contained runner, compatibility/native dispatch and three complete starters, with the documented usage suite.
3. Implement materials/classroom/memory bridges and remaining native pages. Finish keyboard/i18n/settings consolidation, full security/accessibility/performance/backup/license checks, then verify every parity row and present G2/release gates.

No remaining requirement is removed or reduced by this ordering. Broad visual elevation and contextual Motion refinement remain after the first real LLM path, as you requested.

The historical branding checkpoint was 6055fe4 with native title patches 82a3474 / 4299077. Production acceptance, exact image/source hashes and the sanitized preservation record are in [the Camus Station review](qa/2026-11-30-station/REVIEW.md).


Latest refinement evidence: [Settings refinement and native basic chat](qa/2026-11-30-settings-refined/REVIEW.md). This is partial progress within Phase 1, not full integration or whole-row verification. The historical checkpoint above remains preserved. Current Tutor frontend checks: 1,407 Node, 1,468 unit tests / 262 files and typecheck pass; earlier full Classroom baseline failures remain unresolved.

Latest native-chat checkpoint: **1e8919b**, isolated native extension **c3b484e**, [production review and sanitized real read_skill/reload evidence](qa/2026-11-30-native-chat/REVIEW.md). Full functional baseline covered all 46 Settings sections; final installed-image focused run adds complete chat/draft/five-size acceptance plus theme-only Settings, with 7 contrast reports/330 sampled runs/zero failures. It is not a final full 46-section rerun. General-workspace reviewed Socratic kept-active support does not establish Book/HTML/runner/Hub/three ordered skills/corpus/cross-workspace acceptance. Still Phase 1; all 118 requirements remain, with no whole-row promotion.

## 2026-12-01 app-wide seamlessness audit

The owner clarified that skills must have one centralized library, installation/version/permission authority and common availability, with native adapters behind it. All three complete learning journeys are equally required; no preferred journey or reduced scope was selected. Shared chrome and a combined sidebar do not complete functional integration.

Read-only installed-screen and source inspection confirmed: /skills contains four stale development-port links (static build versus runtime config); main native links always begin a new SSO exchange; Home plan/activity is browser-local and separate from native tasks/progress; Home history covers skill chats only; Library opens Learning rather than shared materials; Knowledge is unavailable in the limited core/server deployment. Native skill manager and chat picker expose different availability, with workspace/grant reconciliation still to establish. Some native pages show Chat as the wrong active label, and untested native chips/launcher fields have readability/containment issues. No application changes were made by the audit; these are findings, not repaired or accepted features.

Completion requires stable session-aware navigation and shared workspace context; canonical skills/settings/providers/capability readiness/materials/tasks/progress/history/search; both-direction classroom/material/learning-event bridges; complete required native modules and safe runner; one interaction/design/localization/accessibility system; reliable startup and long-running job recovery. All three journeys must be verified with actual configured engines, including drafts, Back/Forward, reload/restart, cancellation/retry, outputs and saved learning state. Existing upstream failures, optional dependency review and all 118 parity requirements remain open. See the 2026-12-01 STATUS handoff for inspected scope and evidence limits.
