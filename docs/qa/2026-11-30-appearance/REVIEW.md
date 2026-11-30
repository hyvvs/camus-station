# Appearance production review — 2026-11-30

Status: implemented, verified and installed on the existing local 8081 owner stack. Owner visual acceptance pending. This is an Appearance checkpoint, not completion of the whole product or a parity row.

## Result

The owner reported that theme selections did not change the application. Native selections saved a separate preference while the shared layer forced its own palette. One canonical controller now owns full palettes and mode across Home, native Chat, classroom and Settings. The quick dialog, full Settings page and native Tutor Appearance page mount the same control panel. Native settings Apply cannot restore an old independent app theme; native learning fonts, line numbers and wrapping remain.

Seven built-in palettes plus System; custom create, duplicate, rename, edit eight colours, JSON import/export and delete; 46 native syntax styles plus Auto. Backgrounds support local PNG/JPEG/WebP preview/cancel/apply, saved copies, replace/remove, visibility, position, fit, scale and deletion. Server validation is owner-scoped, bounded and CSRF protected. Conflicting saves fail with 409; old records and old clients preserve new optional fields. Native settings/data formats are unchanged. The prepaint cache holds public appearance values only.

Defaults remain panel/navigation blur **3 px**, dialog blur **8 px**, opacity **58%**. Thirteen sliders cover material and background framing, plus colour/toggle controls. A tint-linked dark wash maintains readability over bright parts of the scene; light palettes use darker secondary/status text. Lower tint removes that wash too. Reduced transparency and explicit reset remain available.

## Production captures

- [Appearance, 1440×900](appearance-settings-1440x900.png)
- [Appearance, 390×844](appearance-settings-390x844.png), [320×640](appearance-settings-320x640.png)
- [Quick Appearance dialog](home-appearance-1440x900.png)
- [Home with settled saved counts](home-1440x900.png)
- [Native Chat](review-tutor-1440x900.png), [classroom](review-classroom-1440x900.png), [native Settings](review-settings-1440x900.png)
- [Light Chat](appearance-light-tutor-1440x900.png), [light classroom](appearance-light-classroom-1440x900.png)
- [Native code preferences after actual Apply](appearance-native-1440x900.png)

These are actual production browser captures with a disposable synthetic owner, real gateway/native services and saved actions. No model reply or response mock. The earlier review-home frame is retained separately: it captures the initial loading/count-up state; the linked Home image waits for saved counts to settle. The painting is the unchanged owner-authorized wallpaper; attribution is in apps/shell/public/backgrounds/NOTICE.md.

## Verification

Implementation `edf2184`; opt-in native skin follow-ups `de4d15e` and `879f728`. Full diff against release trees: Tutor skin **64** changed lines; classroom skin **32**, separate unchanged behavior patch **49**. All below the recorded budgets; stock native builds keep their original behavior.

- Windows shell **16 pass** and production build exit 0. Gateway **97 run, 96 pass / 1 Windows symlink skip**.
- Linux contracts **29 pass**; gateway **97 run, 95 pass / 2 Node-only skips**, covered on Windows.
- Tutor frontend **1,407 Node + 1,464 unit pass** (262 unit files), including a final full run after the native Apply guard. Focused theme/draft/apply **41 pass**.
- Classroom identity **278 pass / 14 files**; the initial concurrent run timed out once and the isolated rerun passed. Its earlier whole-suite baseline remains **16,346 pass / 40 fail / 922 skip**; the earlier post-patch full attempt crashed. No new whole-suite green claim.
- Both integrated native images, shell and gateway build. Combined real Chromium acceptance exit **0**, fixture merge-kit-combined-add7d277b8. Home interactions/links and saved chat reopening; host-only SSO, replay rejection, forged-header stripping and logout; actual panel/chrome blur; palettes and System mode; cross-origin/reload persistence; native Apply and actual code colour; custom CRUD/import/export; private background preview/cancel/apply/framing/delete; **25 viewport checks**, zero browser exceptions.
- **406 sampled visible text runs** across 11 dark/light/default/adjusted captures, zero failures against normal 4.5:1 / large 3:1 thresholds. This is sampled evidence, not a full WCAG audit. Reports and exact image/file hashes are in [manifest.json](manifest.json). Default review minima: Home 4.81, Chat 5.13, classroom 4.02 (large text), native Settings 7.23, new Appearance 6.00. Light Chat/classroom minima 4.54 / 4.58.

[Browser steps](browser-acceptance.log), [full acceptance](acceptance.log), [viewport metrics](desktop-layout-metrics.json), [local update/rollback record](local-update.json). Intermediate failures included a removed backdrop positioning/click-through rule, a changed Settings redirect expectation, asynchronous polling that did not await the saved value, and programmatic file selection racing a disabled form. They were corrected and rerun; they are not counted as passes. Pixel sampling caught the bright-backdrop text failures and the final tint/text changes passed. Docker Desktop stopped during an image export; a supported restart restored the existing services without initialization or volume deletion. Cause unconfirmed.

## Rubric and reference differences

Self-assessment, not owner approval. Order: backdrop depth; glass transparency; separate panels; pill navigation; icon dock; real content/controls; focal accent; typography/contrast; copy/cleanliness; motion.

| Screen | Scores | Total |
|---|---|---|
| Appearance | 2,2,1,2,2,2,2,2,2,1 | 18/20 |
| Home | 2,2,2,2,2,1,2,2,2,1 | 18/20 |
| Chat | 2,2,1,2,2,1,2,2,2,1 | 17/20 |
| Classroom | 2,2,1,2,2,1,2,2,2,1 | 17/20 |

Top five differences from the Clack references: (1) owner-authorized moonlit painting instead of Clack's city/racing background; (2) semantic full palettes, rather than changing only the accent; (3) full scrollable Settings plus a quick dialog instead of one compact floating settings window; (4) light mode retains a readable pale backdrop wash; (5) native learning/code and provider pages retain their functional layouts while shared categories/adapters replace them. Fixes in this iteration: complete palettes, canonical mode ownership, low independent blur, private local backgrounds, native Apply guard, rounded responsive Settings, and measured text contrast. No exact visual-match claim. Seven Home blur groups remain above the approximate six-group target; broad performance and all-surface accessibility remain open.

## Remaining work and review gate

The same desktop/material wraps native provider/tool pages, and real category links remain accessible. **Provider/model synchronization is not implemented or verified by this work.** One canonical encrypted provider record, lossless native projections/locks/drift handling, official ChatGPT access, real model calls and tool readiness remain mandatory next work. No Ollama service was found at the host loopback endpoint during this session. Do not infer the owner's configured cloud credentials from synthetic fixture logs; no real credentials were read or changed.

All 118 parity requirements, editable shortcuts, full localization, Skills Hub/contained runner/compatibility/native usage, optional backend coverage and live Socratic/classroom acceptance remain. The existing optional core profile's missing defusedxml and the inherited framework security finding remain open. G2, merge and public release have not been reached.

UI-STANDARD.md requires: **“After posting screenshots for a screen, wait for owner approval before moving on.”** Review the installed Appearance page and accept this screen or request adjustments. Recommendation: accept and continue provider/tool consolidation. No-response default: wait at this visual gate; do not mark the full project complete.

## Reproduce

From repository root, build the four fixed local aliases using the commands in the previous desktop review. Then:

```powershell
$env:DESKTOP_UI_CHECKS='1'
$env:APPEARANCE_UI_ONLY='0'
$env:HOME_UI_CHECKS='1'
.venv-deeptutor/Scripts/python.exe -B -u deploy/tests/check_combined_native_sso.py
```

APPEARANCE_UI_ONLY=1 runs only the focused new controls after native SSO; the reported final acceptance explicitly ran the full suite. Do not run another disposable Docker job concurrently: the harness preserves every pre-existing container ID and volume name and cleans only its random project/18105 test port. The private owner stack and 8080 preview must not be initialized or deleted.
