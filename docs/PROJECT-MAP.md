# One project: ownership and development map

Camus Station: one learning workspace, one desktop, two native capability engines. [Brand definition and assets](BRAND.md), [ADR 0011](adr/0011-camus-and-functional-integration-order.md).

## Ownership

| Concern | Canonical owner | Current integration and remaining work |
|---|---|---|
| Desktop, navigation, palette, glass material | apps/shell | Same React component and stylesheet built for three origins; native sidebars remain contextual tools. |
| Appearance | gateway /desktop + shell appearance.schema.json | Revisioned owner record, full semantic palettes and light/dark/system mode; the same panel in shell/dialog/native Appearance. Custom theme/background/editor controls are implemented under ADR 0009; production acceptance is recorded in STATUS. |
| Identity | gateway | Host-bound sessions, native Tutor token and classroom verifier; general multi-user parity remains open. |
| Models/providers | gateway Connections + native lossless adapters | Encrypted connections and reviewed two-engine chat-default apply/readback/restore work. Native catalogues/task roles/service options stay intact. Full capability/service/role mapping remains; see ADRs 0004/0013. |
| Tutoring, knowledge, memory | DeepTutor v1.7.4 | Native APIs and lifecycle, all-tools navigation. Optional modules remain explicit. |
| Lessons, slides, classrooms | OpenMAIC v1.5.0 | Native authoring/import/export/playback and sandboxing. Workbench flags remain opt-in. |
| Skills | gateway + contracts + shell | Registry/bindings/native tutoring adapter exist; contained script runner, compatibility and complete usage acceptance remain open. |
| Deployment | deploy | One owner stack and edge; preserve the existing 8080 preview, native state and persistent volumes. |
| Requirements/evidence | MERGE-PROGRAM + PARITY-MATRIX | All 118 rows mandatory. Component checks cannot complete whole rows. |

## Work order

1. Shared glass desktop across Home, Tutor and classroom, low default blur, real controls, responsive captures and owner visual review (ADR 0008).
2. Consolidate native settings/provider access into central categories, including official ChatGPT login; then live tutoring/Ollama acceptance with owner-selected configuration.
3. Hub, contained runner, compatibility and native usage; every remaining parity row, centralized settings categories, editable shortcuts and localization; retain appearance coverage as new surfaces are integrated. Phases schedule work and never remove scope.

G2, merge and release remain gated. New screens receive production captures and owner review. Native settings remain reachable while category-by-category consolidation proceeds; a common header does not prove complete settings parity.

## Repository review

The structural audit includes every tracked path. Semantic review covers the program, ADRs, status/parity records, desktop specification, first-party shell/gateway/deployment entry points, native root layouts, themes, navigation/layout seams and settings ownership. This is not a claimed line-by-line review of every vendored engine, font or generated asset.

Tracked path counts before this change: {"DeepTutor": 4673, "Integration": 153, "OpenMAIC": 4502}. Use git ls-files for the exact inventory. Each upstream AGENTS and patch record remains its source-specific runbook.

## Maintenance

Keep vendored trees pinned rather than reorganizing them. Record minimal opt-in patches independently; use MERGE-PROGRAM section 7 for upstream releases/security fixes; rebase hooks, rebuild the shared desktop and run native baselines plus browser/SSO checks. Skin and behavior budgets stay separate. Keep failures and optional capability gaps visible in STATUS and the parity matrix.

## Shared connections slice

Settings > Connections & models owns encrypted account/API-key connections. The gateway's internal adapter projects reviewed model defaults through both native settings APIs; the engines keep their native provider catalogues, task roles, slots, locks, extensions and exports. Native model controls remain accessible from the same screen. No upstream dispatcher or provider implementation is replaced.

Official ChatGPT registration/refresh/revocation and Responses translation live in services/gateway. Actual credentials remain in the local encrypted vault; native runtimes receive owner/engine-bound opaque handles. The current deployment still has one explicitly provisioned local owner. Live model/tool/classroom acceptance, the first-run capability wizard, all remaining service mappings and general multi-user onboarding remain required.


Settings now has one 52-destination / 51-entry registry across both native engines, refined into eight expandable purpose-led groups following owner feedback. Native permissions, controls, validation and save/draft guards remain. Installed real ChatGPT basic reply and transcript reopening/reload pass; tools, restart, skills, classroom generation and optional-runtime acceptance remain. See docs/qa/2026-11-30-settings-refined/REVIEW.md. Owner visual review is still open.


## One native chat (owner-approved direction)

ADR0014 consolidates ordinary and skill conversations around DeepTutor's full native chat. Home/dock/ordinary entry points use it; explicit Socratic launch and old /skill-chat?id bookmarks hand off into the same native transcript. The gateway keeps reviewed binding pins and active/paused state; native extensible preferences carry the protected runtime projection. Native tools, uploads, modes, interactive replies, branches, export and transcript ownership remain. The contained runner and complete Book/HTML adapters are separate required work. See docs/qa/2026-11-30-native-chat/REVIEW.md for bounded acceptance and open gates.

## Centralized skills clarification (2026-12-01)

Owner requires one Skills library and one installation/version/permission authority, projected into both native runtimes. Native libraries are integration inputs, not three separate user-facing collections; preserve all upstream functions and workspace/account grants while consolidating identity, availability and invocation. All three proposed end-to-end learning journeys are equally required. The current two-card Skills page, separate native catalog/picker availability and missing runner/compatibility remain incomplete integration; see the latest STATUS audit.
