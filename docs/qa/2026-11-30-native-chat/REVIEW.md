# One native chat: production review

Implemented, tested, committed and installed on the existing 8081 deployment. Source **1e8919b**; separate three-line native extension **c3b484e**. [ADR 0014](../../adr/0014-native-chat-and-conversation-skills.md) records the owner's explicit approval of full native DeepTutor chat with Camus styling and conversation skills. This replaces the reduced chat presentation. It does not complete the merge or all skill requirements.

![Native chat with a conversation skill, production 1440x900](unified-chat-active-1440x900.png)

![The same native chat in a light palette](unified-chat-light-1440x900.png)

![Native composer and skill controls at 320x640](unified-chat-active-320x640.png)

## One conversation interface

Home's generic Start a chat, Ask in chat and dock Chat use native ordinary chat. Explicit Socratic launch opens the same native interface with a reviewed skill attached. Existing /skill-chat?id= bookmarks reuse their canonical mapping and native transcript. The compatibility route without an ID opens ordinary native chat. Opening a skill chat submits neither a user message nor a tutoring turn; original native background behavior remains.

The original native composer, resources, uploads, capabilities, tools, interactive questions, history, branches, stop/retry controls and model settings remain in their native implementation. Camus adds a conversation-skill bar with Pause, Resume, End and saved skill conversations. Native selection for other installed skills remains available. A friendly Socratic chip retains its original remove control. On narrow screens its label has a separate row above typing. Drafts survive skill changes and reload.

The gateway owns reviewed binding pins/status. A private authenticated adapter projects these into existing native extensible preferences, using original account-scoped session storage. The three-line optional executor hook loads pinned guidance on each active turn after native resource scoping. Pause/end is explicit; neither permissions nor global skill defaults are broadened. No transcript copy or schema migration is performed. Typed SSO destinations and the private route retain authentication, CSRF, ownership, signature/replay checks and fail-closed errors. Both the native frontend source and its production image are unchanged in this slice.

## Production verification

Two scopes of evidence are deliberately distinguished:

- **Full functional baseline merge-kit-combined-7aba27385d: exit 0.** Native chat entry/lifecycle and all 46 accessible native Settings sections passed, including actual save/readback/reload/restore, native drafts/leave guards, cross-engine appearance persistence, 15 Settings layouts and four native light cases. See baseline-settings-coverage.json and logs/production-full-functional-baseline.log. This predates the final chat CSS and stronger draft/mobile/contrast assertions; it is not presented as a full final-image rerun.
- **Final installed-image fixture merge-kit-combined-cdba213f68: exit 0.** Complete chat lifecycle, four actual native turns through synthetic model transport, active/pause/resume/end, legacy mapping/transcript preservation, binding reload, clean user messages, no auto-send, draft retention across skill changes and reload, five sizes (1440/1024/768/390/320), mobile label/textarea separation, private route and unauthenticated WebSocket denial. Actual appearance save/navigation/restore, Connections and four light native Settings cases also pass. Settings was explicitly theme-only in this focused run, not the full 46-section walk.

The synthetic model chooses its response from the actual native request's kept-active skill context. This verifies the engine path rather than merely drawing a skill label; it does not establish real learning quality. All temporary containers, network and volume were removed, pre-existing containers/volumes retained and test port 18105 closed. No unexpected browser exception or Settings configuration API error occurred in the accepted flows. The full baseline records 12 expected unavailable/gated discovery responses: five 404s across three optional learning-resource indexes and seven 403s from native sandbox settings. They are retained in baseline-settings-coverage.json, not counted as working optional features.

Final screenshot sampling: **7 reports, 330 text runs, zero contrast threshold failures**. Native chat dark minimum **5.14:1**, light **7.44:1**; Connections 6.01; four native light Settings cases 5.74-7.44. This is bounded pixel sampling, not a full WCAG audit. The earlier full final-refinement fixture passed functionality but failed four secondary chat labels; subsequent first-party CSS refinements fixed them. Its failed log is retained rather than relabeled green.

## Separate real ChatGPT skill check

On the installed owner stack, the existing selected ChatGPT connection and reviewed defaults were retained. One public fractions prompt in full native chat called the real native **read_skill** tool, received a successful nonempty tool result and completed with a tutoring question and zero server errors. The exact saved final-answer data, its rendered prose and kept-active binding survived a separate SSO reopen/reload check, without another tutoring turn. See real-chatgpt-skill.json and the two sanitized real-skill logs. No account/session IDs, credentials, transcript or owner screenshots are archived.

Initial browser admission/readiness attempts and later overly broad Markdown/tool-trace assertions timed out. They do not pass. The accepted evidence checks the final prose renderer separately from traces and compares canonical saved answer data. A single question does not establish the full Socratic diagnostic/practice/review cycle, skill map, stop/retry, server restart, model switch, other tools or classroom generation.

## Checks and installation

| Check | Result |
|---|---|
| Windows gateway | 166 run / 165 pass / 1 symlink skip |
| Linux offline, non-root, read-only | Gateway 166 run / 164 pass / 2 Node-only skips; contracts 29 pass |
| Shell | 22 pass; Windows and Docker production builds pass |
| Native integration contract | Actual native SQLite and SkillService: original manifest, pinned playbook, grant/pin denial, pause/end, unrelated preferences and empty transcript preserved; private route requires internal secret plus native auth; idempotent native creation submits no message |
| Production images | Shell, gateway and native API overlay build; native web and Classroom images retained |
| Installed real check | Native read_skill turn and final prose/data/binding reopen/reload pass |

Logs are normalized for line endings and trailing whitespace only. Exact source and image hashes are in manifest.json. local-update.json records only sanitized image/preservation facts: owner fingerprint, all volumes, unrelated services and 8080 retained. The connection/defaults were not reactivated. No dependency was added or optional module enabled. Native skin budgets remain Tutor 127 / Classroom 96; earlier independent Tutor plain-chat behavior patch 32 code/test lines and Classroom auth patch 49 are unchanged. This slice adds only the recorded three-line native executor extension.

Previously recorded Tutor frontend checks (1,468 unit / 262 files, 1,407 Node and typecheck) are previous-checkpoint evidence, not fresh full-suite runs here. Earlier full Classroom 40 failures/later crash and the incomplete full optional backend baseline remain unresolved.

## Reproduce the checks

From the repository root in PowerShell with the existing reviewed dependencies/images:

```powershell
$env:DIRECT_WORKSPACE_UI_CHECKS = '1'
$env:CONNECTIONS_UI_CHECKS = '1'
$env:SETTINGS_UI_CHECKS = '1'
$env:NATIVE_CHAT_UI_CHECKS = '1'
$env:UNIFIED_CHAT_UI_CHECKS = '1'
$env:SETTINGS_THEME_ONLY = '1'
.\.venv-deeptutor\Scripts\python.exe -B deploy/tests/check_combined_native_sso.py
docker compose -f deploy/compose.contract-tests.yaml run --rm contract-tests
```

Remove SETTINGS_THEME_ONLY for the complete Settings walk. Run one disposable browser fixture at a time; do not edit mounted adapters or lazily loaded browser helpers during it. The public real prompt is recorded separately and requires the existing selected connection. Running it sends a model request; synthetic fixtures cannot substitute for real provider acceptance.

## Visual review and remaining work

Five concrete differences addressed in this revision: two competing chat renderers become one; generic entry points agree; old conversation links retain their transcript/mapping; kept-active state and native draft continuity are visible and functional; narrow-screen chips and secondary labels have layout/contrast fixes.

UI-STANDARD rubric order: backdrop depth; glass fill; separate panels; pill navigation; dock; real data density; focal accent; typography/contrast; copy/cleanliness; motion. Production self-score **2,2,1,2,2,1,2,2,2,1 = 17/20**, no zeros. Native chat's reading/composer space remains intentionally different from a dashboard grid. The existing shared motion stays; a broader contextual Motion/elevation pass is still required. This score is self-review, not owner approval or full interaction/performance/accessibility acceptance.

The kept-active adapter is verified for the reviewed prompt-only Socratic starter in the general workspace. Cross-workspace kept-active handoffs need their own allowlist-preserving acceptance. Full Book study and HTML runner/state/viewer/commands, up to three ordered skills, Hub/marketplace/compatibility/native usage, all tools/providers and cross-engine data workflows remain mandatory. No whole parity row is promoted; all 118 remain in scope.

The repository [UI-STANDARD](../../UI-STANDARD.md) requires: “After posting screenshots for a screen, wait for owner approval before moving on.” Review this installed native chat before another new screen. Without a reply, retain this revision and continue independent functional work. Visual approval, G2, full baselines and release gates remain open.
