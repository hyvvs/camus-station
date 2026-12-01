# Foundation checkpoint

Source **3ee9247**, active execution plan **adea2eb**. Implemented, tested and installed on the existing 8081 owner deployment. This is the first execution checkpoint, not completion of the full integration plan.

## Result

Skills is rendered from runtime configuration, fixing four stale development-port links. Home, Skills and Connections production link origins now consistently use the deployed shell/tutor/classroom endpoints. The Skills page remains the previous two-card entry screen; the centralized catalog is still required by Stage 5.

The gateway reuses a valid host-bound destination session instead of authorizing/callback/consuming another SSO exchange. Tutor reuse additionally requires the matching native cookie and a current successful native auth/status proof for the configured owner/admin. It rechecks expiry/revocation after that probe. Missing, mismatched, expired, revoked, wrong-host, wrong-owner, disabled-auth, failed-native or invalid-destination cases retain original protections and fallback. No login, token minting, provider credential change, native source edit or dependency addition is introduced by this fast path.

Warm navigation is faster and avoids repeated sign-in interstitials. Cross-engine navigation still loads separate native documents; persistent-frame routing, complete expiry recovery and shared context remain S2-02/S2-03 work. The native cold SSO/callback/CSP/replay/forgery denial path remains tested.

## Evidence

Disposable production fixture **merge-kit-combined-ce71d4f914 exits 0**. It verifies deployed origins on Home/Skills/Connections and five warm Chat/Tutor Settings/Classroom Settings/home visits with **zero new authorize/callback/consume exchanges**, retaining host session cookies. All 46 accessible native Settings sections pass, including actual saves/readback/reload/restore, native drafts and cross-host/Progress guards, appearance persistence, 15 layouts and four light cases. Native chat active/pause/resume/end, real native synthetic transport, transcript/binding/draft reload and five sizes also pass.

Ten bounded screenshot contrast reports / 486 text runs / zero threshold failures. The full baseline retains expected unavailable discovery responses: optional learning-resource indexes 404 and native sandbox deployment gate 403. These do not count as working optional modules. All disposable containers/network/volume are removed; existing resources retained and 18105 closed.

| Check | Result |
|---|---|
| Windows gateway | 173 run / 172 pass /one symlink skip |
| Linux offline/non-root/read-only | Gateway 173 run / 171 pass /two Node-only skips; contracts 29 pass |
| Shell | 22 tests pass; production build passes |
| Security regression | Seven focused tests cover warm reuse, matching native credential/proof, revocation race, expiry, missing/forged/wrong-host sessions, owner/admin/disabled-auth/status/redirect/transport failures and fixed destinations |
| Installed update | Exact tested shell/gateway images installed; other seven owner containers, all volumes and unrelated services retained; live CUA read-only route/page check passes |

No new real model turn was sent by this acceptance check. The existing real ChatGPT/read_skill acceptance from the previous checkpoint remains bounded historical evidence. Fresh full native Classroom baseline passes 16,419 tests; 889 skipped / 1,265 passed files and 46 skipped files. The initial isolated run had 21 failures; Git Bash selection and lower worker concurrency resolve them without changing native code or original timeouts. All 28 tests in the three affected files also pass through the committed hermetic runner. No native local env/provider/database credentials were loaded. Database/external-service skips and the full optional DeepTutor backend remain open. The previous DeepTutor frontend results (1,468 unit / 1,407 Node plus typecheck) are historical, not rerun here. See native-baseline.json. All 118 full parity rows remain required; no whole row promoted.

## Backup and execution discipline

Before source changes, complete Git history and private configuration plus eight clean-shutdown server-data volume archives were backed up outside Git. Every archive was fully read/hashed; seven restored SQLite copies pass quick_check; original containers restarted. Browser-local plan/media/undo data remains untouched and is outside server backups. An isolated PostgreSQL schema restore and full current-profile nine-service restore passed, retaining the native owner and baseline HTTP readiness. Tested shell/gateway upgrade and rollback on that clone passed; temporary resources were removed. The helper was corrected to derive the image's PostgreSQL UID/GID and restore required PGDATA permissions. Full optional-feature/provider acceptance is separate. See the sanitized backup receipt; private backup contents and configuration are never published.

EXECUTION-PLAN.md is the active task/status/evidence register; AGENTS.md requires future sessions to resume it. The 118-row derived ownership index preserves the original requirements authority. Useful enhancements must solve an observed problem and preserve original capabilities; speculative additions and rewrites of working features are excluded. Native runtime discovery currently reports 25 modules, only 2 installed/ready; the full required runtime is explicitly unfinished.

Source and image hashes are in manifest.json; local-update.json contains sanitized image/preservation facts. Logs are normalized only for line endings/trailing whitespace. Existing visual/G2/license/release gates remain open. No new layout or visual screen is introduced in this functional checkpoint.

Source checkpoint and sanitized evidence are published in [draft PR #1](https://github.com/hyvvs/camus-station/pull/1). [Read-only CI](https://github.com/hyvvs/camus-station/actions/runs/46564755689) passes scope coverage and 29 shared contracts at a08b9a5. No merge or packaged/public release.
