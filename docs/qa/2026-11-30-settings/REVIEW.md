# One Settings experience: production review

Implemented, tested and installed on the existing local 8081 deployment. Both engines now use the same category/search/navigation frame while retaining their original settings panels, permissions, validation, drafts and apply/save behavior. This is a Phase 1 integration checkpoint; full upstream/runtime/AI parity and visual/G2/release approval remain open.

![Tutor General](settings-general-1440x900.png)

![Classroom model roles](settings-light-cream-classroom-1440x900.png)

![Mobile Settings](settings-classroom-320x640.png)

## Verified behavior

The canonical registry has 52 fixed destinations / 51 sidebar entries: 37 Tutor page keys, 14 Classroom destinations including one hidden alias, and Connections. Native account/deployment permissions still decide availability. The synthetic administrator exposes 35 Tutor + 11 Classroom sections; all 46 rendered through the shared sidebar. Role-only learner/guardian and unavailable Classroom skills/sandbox gates were not bypassed. Search covers pinned English/Chinese native terms as well as current native translations. No native option was deleted; standalone builds retain their own navigation and behavior.

The main Settings entry opens native General. Appearance has one full native page containing the canonical material/theme controls and all native learning typography/code options; its shell address redirects there. Existing provider profiles, task models, 11 agent configurations, Classroom service tabs, provider setup and model-role diagram remain accessible in the same hierarchy. Cross-engine destinations use an explicit SSO allowlist.

The production fixture **merge-kit-combined-c73cfbab91 exits 0**:

- Native Tutor draft survives section changes and cross-host save-draft/return; cancel retains current values; apply/reload and restoration persist. Progress crosses a native layout boundary and uses the same leave guard.
- Actual Memory, Video Learning transcript preference and Document Parsing engine selection were edited in the native UI, applied, read back, reloaded and restored. No parser installation, model download, parsing or content generation was executed.
- Classroom preference changes survive reload and restoration. Closing its full-page Settings restores the native launcher and removes background inertness. Nested native dialogs retain their original focus rules.
- A real appearance POST was deliberately held while clicking another engine. Navigation waited, the actual server write completed, the new palette reached the other engine, and the original was restored. This verifies persistence rather than substituting a successful reply.
- Fifteen layout cases: Connections, Tutor General and Classroom model roles at 1440, 1024, 768, 390 and 320 pixels. One sidebar, no document-width overflow, mobile browse/search/clear/hide controls. Four additional Daylight/Cream desktop cases across both native engines. Existing shared desktop keyboard/motion behavior remains; this is not a complete accessibility audit.
- Eight sampled contrast reports / **467 visible text runs / zero failures**. Minimum sampled ratios: dark Classroom 4.61, General 6.97, Connections 5.54; light cases 5.29-5.90. Full rectangles/backgrounds/reports are archived. Sampling is not a full WCAG certification.
- No settings API error and zero browser exceptions through the tested flow. The separate optional Progress resource indexes still return 404; native sandbox discovery returns its deployment-gated 403. These are recorded in settings-coverage.json, not hidden or marked as successful engines.
- Actual production SSO into both native apps, replay/forgery/private-route checks, direct workspace reload, real native model-default apply/readback/restore through a synthetic local transport and safe cleanup. No live ChatGPT inference is claimed by this fixture.

## Native runtime repair and preservation

The Progress route was outside native Settings and the limited runtime lacked its records handler. The original page now receives the existing Settings layout/providers in integrated mode. A first-party adapter adds only the missing records GET, preserving original native auth/learning access and request-scoped paths. It reads existing V1/V2 SQLite in read-only/query-only mode, validates native response models, refuses ambiguous legacy/in-progress/corrupt stores, and never initializes/migrates/deletes data. The real native LearningStore contract proves nonempty records match and database bytes remain unchanged. Full native routes take precedence, including lazy routers.

The wrapper also mounts only missing **original** Memory and Video/Parsing configuration/readiness/job-control handlers under their original learning/admin policies. Stores, validation, redaction, SSRF controls and native offline-install guidance remain. Optional packages/modules are not activated. The backend overlay adds only hash-pinned PSF defusedxml 0.7.1; its full license is preserved. The 148-package full Mastery dry-run remains an uninstalled dependency/license review, not a working-runtime claim.

## Checks

| Check | Result |
|---|---|
| Windows gateway/adapters | 164 run; 163 pass, 1 Windows symlink skip |
| Linux gateway: offline, non-root, read-only | 164 run; 162 pass, 2 Node-only skips covered on Windows |
| Linux contracts | 29 pass |
| Real native offline contract | V1/V2 records, actual Memory YAML persistence, 18 Video/Parsing routes protected; pass |
| Shell | 21 pass; final Windows and Docker production builds pass |
| Tutor | 1,407 Node tests and focused 75 unit tests / 6 files pass; production frontend build passes |
| Classroom | Focused 274 tests / 23 files pass; final production frontend build passes |
| Installed 8081 smoke | Direct Connections, both native SSO destinations, one sidebar, model-role view, close/launcher restoration; pass |

The previous full Classroom 16,346 pass / 40 fail / 922 skip and subsequent full-run crash remain unresolved. Optional/full backend baseline is incomplete. These focused checks do not establish full upstream-suite success. Conservative skin totals are Tutor **127** and Classroom **96** lines against their pins; separate unchanged Classroom auth behavior is **49**.

Reproduce from PowerShell: set DIRECT_WORKSPACE_UI_CHECKS=1, CONNECTIONS_UI_CHECKS=1, SETTINGS_UI_CHECKS=1; ensure SETTINGS_THEME_ONLY is absent; run python -B deploy/tests/check_combined_native_sso.py. The harness uses fixed tested image aliases and only its synthetic fixture on 18105, retaining existing container IDs/volumes and closing the port afterward. SETTINGS_THEME_ONLY=1 is an explicitly partial diagnostic, never the complete acceptance command. Run disposable Docker jobs sequentially. Other commands are in archived logs and the repository test scripts.

Earlier attempts found real missing Progress/Memory/video/parsing endpoints and a translucent diagram hint contrast failure; all were repaired. Initial selector/lazy-render/translation and asynchronous browser-predicate timing problems were corrected and rerun. An independent diagnostic showed this installed browser helper could resolve an async false wait; theme persistence now uses explicitly awaited API polling. Failed/partial attempts are not accepted evidence. Docker briefly stopped when the system drive filled; restarting it and pruning three preverified task-owned unshared cache records restored builds. All pre-existing images/containers/volumes were retained; no broad prune/reset or user-data deletion.

## Installed result and limits

Five exact tested images were installed: shell, gateway, Tutor web, Classroom and the minimal Tutor API overlay. The installer checked unchanged native owner ID/role fingerprint, preserved every existing volume and unrelated container, and retained the separate 8080 preview. No owner initialization, credential import, account deletion, migration, merge or public publication. The first-party wrappers are mounted read-only. Exact immutable image/source/evidence hashes are in manifest.json and local-update.json.

The interactive browser tool failed to initialize; a fresh local Chrome installed-build test verified real navigation without screenshots or preference/data changes. Only safe counts were recorded: **one existing ChatGPT connection, connected with plan access; no learning model defaults applied**. Existing connection data is retained. Real model selection/inference/tool/classroom acceptance follows this checkpoint; it has not been claimed from login or a synthetic transport.

All 118 parity rows remain mandatory with no whole row promoted. Remaining work includes full optional runtime, native resource indexes, complete canonical provider/service/role ownership, shared i18n/data bridges, skills/runner/native usage, real inference/tools/restart/classroom generation and full security/accessibility/performance/backup/license verification.

## Visual self-review

UI-STANDARD order: backdrop depth, glass fill, panels, pill navigation, dock, real data density, focal accent, typography/contrast, copy/cleanliness, motion. General and Classroom score **2,2,1,2,2,1,2,2,2,1 = 17**; Appearance/Connections score **2,2,2,2,2,1,2,2,2,1 = 18**. No zeros. These are production-capture self-scores, not owner approval.

Five integration differences were addressed: duplicate native sidebars replaced by one hierarchy; launcher text behind the full-page portal hidden/inert; translucent hint/warning colors normalized to readable semantic tokens; mobile section navigation collapses into functional browse/search; native draft and canonical appearance saves survive movement between engines. The reference remains the supplied Clack material language and owner-authorized painting, adapted to real native forms/diagram rather than fake dashboard content. Broader contextual Motion/elevation and remaining native screens follow functional acceptance. Owner visual review is still required before the next new screen under docs/UI-STANDARD.md.
