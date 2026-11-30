# Refined Settings: production review

Implemented, tested and installed on the existing 8081 deployment. This revision addresses the owner's spacing/density request and, especially, navigation/grouping. Implementation **3c79416**, isolated native behavior patch **b32bc4e**. The rejected first layout remains archived separately. Owner visual approval is still pending.

![General, production 1440x900](settings-general-1440x900.png)

![Classroom roles in the same hierarchy](settings-classroom-1440x900.png)

![Small-screen Settings](settings-general-320x640.png)

## What changed

Eight expandable groups organize settings by purpose: General; AI connections; Learning; Knowledge & files; Media & web; Agents & tools; Agent connections; System. Both native engines' options appear within that same hierarchy. All **52 fixed destinations / 51 sidebar entries** remain, subject to native account/deployment permissions. The 11 agent connections have their own group. Only the current group opens initially; global search reveals every matching option and active-page navigation reveals the right category. Search uses both canonical labels and native translated terms. Controls retain their sizes while native section/row whitespace is reduced.

Five concrete refinements: replace the long list with eight category buttons; gather the 11 agent configurations; move icons to category headers to reduce repetition; tighten native form spacing; retain a compact working Browse/search interface on small screens. Native panels, service tabs, permissions, validation, locks, drafts, save/apply behavior, standalone mode and model-role diagram remain. No feature is removed.

## Verified Settings and transport

Final disposable production fixture **merge-kit-combined-a64f687c5a exits 0**. It uses actual local production services with a synthetic owner/model transport; external browser traffic is blocked.

- All **46 administrator-accessible native sections** render through the same navigation. Other native account/deployment gates remain enforced. Enter/Space operates category buttons; search/clear and active-page reveal work.
- Native Tutor draft continuity, cross-host and Progress-boundary cancel/save/apply/reload; actual Memory, Video Learning and Parsing edits/readback/reload/restore; Classroom preference save/reload/restore and launcher restoration pass.
- A deliberately delayed actual appearance write holds cross-engine navigation, then the persisted palette appears in the other engine; original preferences are restored.
- Fifteen layout cases cover Connections, Tutor General and Classroom roles at 1440/1024/768/390/320 pixels, plus four Daylight/Cream native cases. No document-width overflow, settings API errors or browser exceptions in the tested flow.
- Eight sampled contrast reports: **422 text runs, zero threshold failures**. Minimum sampled dark ratios: Classroom 4.61, General 8.06, Connections 5.54. Light cases 5.74–7.44. This is bounded sampling, not a full WCAG audit.
- Unauthenticated native WebSocket upgrade is denied. An authenticated actual native turn streams the synthetic answer, reaches terminal completed with no server error, then reopens and reloads its acknowledged parent transcript. Authentication remains intact: only Connection/Upgrade on Caddy's HTTP authentication clones are stripped.
- Installed-build smoke verifies eight categories, 11 agent entries, search/clear, native Appearance navigation and active category after reload without changing preferences.

See settings-coverage.json, native-chat-admission.json, contrast/, logs/ and manifest.json. Three optional learning-resource indexes still return 404; sandbox discovery retains the native deployment-gated 403. They are recorded, not accepted as working optional engines.

## Separate real ChatGPT basic-chat check

The existing connected account and reviewed gpt-6.2-sol defaults were retained. A fresh browser opened a new empty native conversation and sent only the public arithmetic prompt recorded in real-chatgpt-basic.json. The actual provider emitted the expected two-character answer, **42**, terminal completed and zero server errors. The answer persisted after opening the server-acknowledged parent conversation and reloading it. No credentials, account/session IDs, private transcript or owner screenshot is archived. This is separate from the disposable synthetic fixture.

An earlier tool-bearing real attempt emitted an error; it does not pass. Later basic arithmetic acceptance does not certify tools, read_skill, stop/retry, server restart, Socratic skill execution or classroom generation. Those remain explicit next checks. Earlier real-check selector timing/serialization failures were corrected; only the completed/reopened/reloaded result is accepted.

## Checks and preservation

| Check | Result |
|---|---|
| Shell | 22 tests; Windows/Docker production builds pass |
| Windows gateway | 164 run, 163 pass, 1 symlink skip |
| Tutor native | 1,468 unit tests / 262 files; 1,407 Node tests; typecheck and production build pass |
| Combined production | Complete current fixture exit 0; temporary services/volume/network removed; all existing containers/volumes retained |
| Installed build | Refined navigation smoke and separate real basic-chat/reopen/reload pass |

The previous unchanged Settings checkpoint also records Linux gateway 164 run / 162 pass / two Node-only skips, contracts 29 pass, real native offline store/configuration contracts, and focused Classroom 274 / 23 files. Those were not rerun as a new full Classroom baseline. Earlier full Classroom 40 failures and later crash remain unresolved; the full optional backend baseline is incomplete. Skin budgets remain Tutor 127 / Classroom 96; the separate new native behavior delta is 32 code/test lines, and the independent unchanged Classroom auth patch is 49.

The exact tested shell/gateway/Tutor web images are installed; Classroom/API images are retained. Caddy was recreated to load the authentication-clone fix. Native owner fingerprint, all volumes, unrelated containers and 8080 preview were preserved. No owner initialization, credential import, account deletion, data-format migration, merge or public push. See local-update.json and immutable source/image hashes in manifest.json. No new dependency was added in this refinement.

Reproduce the synthetic production check in PowerShell with the existing gateway dependencies: set DIRECT_WORKSPACE_UI_CHECKS, CONNECTIONS_UI_CHECKS, SETTINGS_UI_CHECKS and NATIVE_CHAT_UI_CHECKS to 1; remove SETTINGS_THEME_ONLY; run `.\.venv-deeptutor\Scripts\python.exe -B deploy/tests/check_combined_native_sso.py`. Use one disposable fixture at a time. The real check requires the existing selected account and deliberately sends one public arithmetic prompt; synthetic acceptance cannot substitute for it.

## Visual self-review and next gate

UI-STANDARD rubric order: backdrop depth; glass fill; panels; pill navigation; dock; real data density; focal accent; typography/contrast; copy/cleanliness; motion. General/Classroom **2,2,1,2,2,1,2,2,2,1 = 17**; Appearance/Connections **2,2,2,2,2,1,2,2,2,1 = 18**; no zeros. These are production-capture self-scores. Forms and the native editable diagram retain their functional composition rather than imitating dashboard cards. Broader contextual Motion/elevation remains after functional acceptance.

Full upstream integration is incomplete. All 118 requirements remain mandatory: optional runtimes/license review, canonical service/role/i18n/data ownership, skills/runner/native usage, real tools/restart/classroom workflows and full security/accessibility/performance/backup acceptance remain. No whole parity row is promoted.

The repository UI-STANDARD says: “After posting screenshots for a screen, wait for owner approval before moving on.” Review this installed navigation/density revision before another new screen. Default without a reply: keep the installed revision and open visual/G2/release gates; continue independent functional work only.
