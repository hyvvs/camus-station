# Shared desktop review — 2026-11-30

Status: production integration checkpoint, awaiting owner visual approval. This is one project with pinned native capability engines. No whole parity row is verified by these captures. See PROJECT-MAP and ADR 0008 for the current ownership/work order.

## What changed

Home and the native Tutor/classroom/Settings roots load the same desktop component, navigation registry, commands and material. The gateway owns one authenticated, revisioned appearance record; each origin projects that record. Native providers, data stores, models and generated-content sandboxes remain intact. Tutor history/workspace tools open in the native contextual drawer from the shared header, with Escape/scrim closing and mobile inert behavior retained.

Default panel/navigation blur is **3 px**, dialog blur **8 px**, surface opacity **58%**. Nine live controls include independent blur, background brightness/blur/tint, border and inner highlight, plus three built-in presets and reduced transparency. Done flushes saves. Existing explicit selections remain; Reset appearance selects the new defaults.

## Production views

- [Home](home-1440x900.png), [Appearance](appearance-1440x900.png), [Tutor](tutor-1440x900.png), [Classroom](classroom-1440x900.png), [Settings](settings-1440x900.png).
- [Tutor at 320 px](tutor-320x640.png), [Classroom at 390 px](classroom-390x844.png), [Settings at 390 px](settings-390x844.png), [Home at 390 px](home-390x844.png).
- Source folders, exact image identities and SHA-256 values are in manifest.json. Layout measurements cover 1440×900, 1024×768, 768×1024, 390×844 and 320×640 on each of the four routes. Mobile captures are Windows Chromium viewport tests, not physical iOS/macOS certification.

The exact browser suite verifies real sign-in/SSO, forged-header stripping, replay rejection, native API ownership, all Home links/actions, actual cross-origin saved appearance both directions, actual computed panel/header blur, commands, Tutor tools at desktop/mobile, positive mobile content width and classroom composer clearance above the dock, no document overflow and no browser exceptions. It invokes no model. All state is a disposable synthetic owner, not learner data or mocked responses.

## Rubric (0–2)

| Criterion | Home | Tutor | Classroom | Settings |
|---|---:|---:|---:|---:|
| Backdrop depth | 2 | 2 | 2 | 2 |
| Glass fill/transparency | 2 | 2 | 2 | 2 |
| Separate panels | 2 | 2 | 2 | 2 |
| Pill navigation / round controls | 2 | 2 | 2 | 2 |
| Icon dock | 2 | 2 | 2 | 2 |
| Dense real data | 1 | 1 | 1 | 2 |
| Focal accent / color discipline | 2 | 2 | 2 | 2 |
| Typography / contrast | 1 | 2 | 2 | 2 |
| Copy / cleanliness | 2 | 1 | 1 | 1 |
| Motion | 1 | 1 | 1 | 1 |
| Total | **17** | **17** | **17** | **18** |

Self-assessment only; no zero, owner acceptance pending. Empty tutoring/classroom states remain honest rather than showing invented learning progress. Small Home metadata and native copy still need refinement. Motion exists within pages/dialogs; seamless shared-element motion across full cross-origin navigation is not established.

Five differences addressed/remaining versus the Clack reference:

1. Excessive default blur: lowered from 12 to 3 px and separated navigation/dialog controls.
2. Conflicting native light/warm palette and serif welcome: projected shared semantic tokens, neutral type, and removed the decorative upstream welcome mark in integrated chrome.
3. Competing permanent tutor rail: replaced with its functional contextual tools drawer; preserved native actions.
4. Narrow viewport clipping: stacked Home stats, fixed native viewport offsets/100vw assumptions, kept the classroom composer above the dock, omitted the clipped decorative greeting at short mobile heights.
5. Native settings, model/provider controls, theme/background selectors, editor preferences and vocabulary still require lossless central-category integration. Full custom theme/background management and shortcut editing remain mandatory. This checkpoint does not claim them complete.

## Verification and limits

Windows: gateway 91 tests run, 90 passed / 1 symlink skip; shell 13 passed; production shell build passed. Linux: contracts 29 passed; gateway 91 run, 89 passed / 2 Node-only skips covered on Windows. DeepTutor frontend before patch: 1407 Node and 1464 unit tests passed; after patch the same counts passed. One initial Node failure identified CSS asset links being treated as page links; the asset contract now recognizes stylesheets and real delivery is tested.

OpenMAIC full pre-change Windows baseline: 16346 passed, **40 failed**, 922 skipped; 17 failed files, 1248 passed and 46 skipped. The post-change full attempt terminated with process exit -1073740791 and is not a pass. Focused native identity regression: **278 passed in 14 files**. All three production UI images and the gateway build passed. The full optional backend baseline remains incomplete. Inherited shell Next critical audit finding remains a release risk; no automatic framework upgrade was made. No release/G2 approval is implied.

Text contrast reports sample computed foreground (including ancestor opacity) against 15 actual background pixels per visible text rectangle. Decorative punctuation, hidden and disabled text are excluded; placeholders, icons, every hover/focus state and all native feature pages are not a full WCAG audit. Final measurements: 149 text runs, zero threshold failures (Home 69, Tutor 19, classroom 17, Settings 44). Reports use 4.5:1 for normal text and 3:1 for large text. Counts/results are in the four *-contrast-report.json files and verification.json. Home currently uses seven blur groups (five panels, header and dock), without per-control filters; the approximate six-group target and broader rendering performance remain C42 acceptance work.

## Reproduce

From A:/merge-kit, with Docker Desktop running and the prepared Python venv:

```powershell
docker build -f deploy/Dockerfile.shell -t merge-kit-glass-shell:local apps/shell
docker build -f deploy/Dockerfile.gateway -t merge-kit-desktop-gateway:local .
docker build --target frontend --build-arg MERGE_DESKTOP=1 -f deploy/Dockerfile.deeptutor-core -t merge-kit-desktop-tutor-web:local upstream/deeptutor
docker build -t merge-kit-desktop-classroom:local upstream/openmaic
$env:DESKTOP_UI_CHECKS='1'
$env:HOME_UI_CHECKS='1'
.venv-deeptutor/Scripts/python.exe -B -u deploy/tests/check_combined_native_sso.py
```

The isolated fixture additionally uses the previously built native core API and pinned PostgreSQL/Caddy images. Run disposable Docker jobs sequentially: preservation checks snapshot every pre-existing container/volume. Do not initialize or delete the persistent owner stack. Opt-in root hooks are recorded in patches/ui; the DeepTutor build arg and classroom runtime flag default off outside the integrated deployment.

## Human gate

Approve the shared material/navigation direction or request adjustments. Recommend approving this foundation and continuing central native settings/provider integration. Default: wait for the owner's visual decision, as required by UI-STANDARD. C39–C54 and all 118 parity rows remain mandatory; no row is promoted by this review.
