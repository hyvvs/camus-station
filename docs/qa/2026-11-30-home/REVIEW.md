# Home visual review — 2026-11-30

Owner approval pending. This is the first Home review checkpoint under UI-STANDARD.md and DESKTOP-EXPERIENCE.md. It does not establish the complete unified desktop, ChatGPT login or whole-row parity.

## Candidate

The actual Next.js production shell uses the owner-authorized moonlit-city painting, neutral glass, a pill breadcrumb, round controls and a narrow icon dock. Default surface opacity is 62%, blur 12px, background brightness 145%. Appearance controls apply immediately and persist on this device. Six groups use backdrop blur; opening an overlay suspends the six underlying groups. There is no nested panel blur.

Home reads actual authenticated skill-chat metadata and opens a real pinned Socratic binding. Its personal plan supports add, complete, reopen, filter and delete; the weekly chart and ring derive from these saved actions. Plan data is currently browser-local and keyed to the verified owner. It is not a canonical Task Board migration or cross-runtime task sync. Empty/new-user data stays empty.

The captured plan tasks were typed through the actual UI by an isolated synthetic acceptance user: Review integration rules, Read chapter 3, Practice the chain rule. One was completed. The saved chat was created through the real gateway/native skill API; no model message or answer was fabricated or requested. No owner account's data appears in the committed captures.

## Production evidence

Selected captures: [Home](home-1440x900.png), [new user](home-empty-1440x900.png), [Appearance](home-appearance-1440x900.png), [reduced effects](home-reduced-effects-1440x900.png), [mobile](home-mobile-390x844.png). Exact hashes and dimensions: [manifest](manifest.json). [Complete production acceptance log](acceptance.log): exit 0. [Pixel contrast report](home-contrast-report.json): 71 text runs, minimum ratio 5.02:1, no failures. Shell production image: sha256:fbc340dfc1985906354b9ec7c087749ed8c312fb8eb213df9c3832bda0355b18. Captures use dark theme at 1440x900, with a 390x844 mobile check. Only Home and its supporting Appearance overlay are presented for this review. Native tutoring/classroom skins are a later, explicitly gated step.

## Rubric — self-assessment, owner decides

| Criterion | Score / 2 | Evidence and limit |
| --- | --- | --- |
| Backdrop depth | 2 | Luminous river/moon and city silhouette remain visible between panels; owner wallpaper permission retained |
| Glass fill transparency | 2 | Working 62% fill and real computed 12px backdrop blur; rim/inner highlight; live depth controls |
| Separate panels | 2 | Three metric panels and four distinct content panels with clear gaps |
| Pill nav / round controls | 2 | Floating breadcrumb, search pill, round appearance control and account pill |
| Icon dock | 2 | One icon family, white active disc, tooltip and keyboard access |
| Dense real data | 1 | Real chat and plan counts; new-user state is intentionally sparse; no invented learner history |
| One focal accent | 2 | Blue primary action and one current-day chart bar; restrained category tints |
| Typography / contrast | 1 | Functional labels raised to 14px; focused default-state pixel contrast passes; some secondary metadata remains small |
| Copy / cleanliness | 2 | Plain labels, working controls, no scaffolding text or placeholder model output |
| Motion | 1 | Entrance/stagger/hover/count-up and reduced-motion path exercised; cross-route dock continuity and comprehensive motion-quality review remain open |
| **Total** | **17 / 20** | **No zeros. Review candidate; not owner acceptance or full WCAG certification.** |

## Five reference differences and corrections

1. **Material opacity:** initial panels obscured the painting more than Clack. Reduced the default from 72% to 62% and blur from 18px to 12px; kept live controls. This candidate remains darker than some Clack surfaces to maintain readable text.
2. **Actual blur:** production compilation retained only the Safari-prefixed declaration when both source declarations were supplied. Kept the standard declaration so the compiler emits supported forms; the real browser now asserts blur(12px). Parent motion no longer creates a persistent filter boundary.
3. **Composition:** the populated plan pushed the lower content and footnote outside 900px. Removed repeated task metadata and tightened desktop spacing. All plan controls, both lower panels and the complete footnote must fit the required capture.
4. **Type and numbers:** early labels were too small and the weekly value inherited a caption size. Raised important labels, corrected numeral inheritance and waited for count-up completion before capture. Quiet metadata remains the primary typography difference to review.
5. **Content and visual density:** the earlier olive/serif slogan layout was discarded. The new layout uses real metadata and user-entered plan actions. It deliberately avoids copying Clack's editor layout or inventing mastery/history merely to fill charts. Full native pages and their shared chrome remain required next work.

## Verification scope

First-party Windows baseline/final: gateway 88 run, 87 passed, one Windows symlink skip; contracts 29 passed; shell 13 passed. Linux contracts: 29 passed; gateway 88 run, 86 passed, two Node-only checks skipped and covered on Windows. DeepTutor's documented skill subset ran in Linux with read-only source and temporary pytest 8.4.2 / pytest-asyncio 1.5.0: 42 passed in 5.63s. Its initial attempt omitted the declared asyncio plugin and ran no tests; corrected before recording the pass.

Actual production browser checks cover native SSO/replay/logout, all Home controls and links, real starter install/binding resume, plan persistence, three presets/four sliders/reduced transparency/reset/focus return, command search/quick open/shortcut help/dock toggle, viewport overflow and reduced effects. No response mocks, real-owner credentials or provider requests are used.

Contrast measures computed foreground against 15 pixels sampled from the actual glass/background for each visible text rectangle, in the default captured state. The auxiliary text-hidden background image stays in ignored local artifacts; only the report is retained here. This is a focused text-contrast check, not a full all-state WCAG 2.2 AA audit.

## Remaining product work and gate

C39-C54 remain incomplete: native shared chrome and skins; remaining native pages; central settings; custom-theme CRUD/import/export; local-background selection/adjustment/removal; editor themes; shortcut recording/conflict editing; global content search/terminal; cross-module canonical preference propagation; official ChatGPT bridge and acceptance. C1/C7/C23 have partial Home evidence only. None of the 118 required rows is dropped or promoted to verified by this checkpoint.

No new upstream source patch. No public hosting, merge, release, owner re-provisioning or volume deletion. The original 8080 preview is preserved. Full upstream suites, optional-module parity and the inherited critical npm finding remain release/hardening work; do not interpret focused passes as those checks.

The user's briefing says: “Stop for owner approval after each new visual screen.” Approve this Home/material direction or request changes before the official ChatGPT work and native-screen integration. No response means wait at this visual gate. G2 is not reached.

## Local review installation

The verified production image is installed in the existing owner shell at http://shell.localhost:8081/. Home and its background return HTTP 200. The other eight owner services and the 8080 preview retain earlier start times; the idempotent full-container-ID and volume-name checks pass. See [local update record](local-update.json). No init, gateway/provider change, owner-data write, model call, merge or public release. Rollback is possible with the previous shell image recorded there and the same owner Compose recipe; only the shell service needs updating.
