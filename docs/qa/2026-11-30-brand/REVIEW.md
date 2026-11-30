# Herbart branding - production review, 2026-11-30

The owner delegated choosing and applying a philosopher-inspired educational name and simple logo. **Herbart** is now applied and installed locally. [ADR 0010](../../adr/0010-herbart-product-identity.md) and [brand guide](../../BRAND.md) record the choice, historical source and original H/book-fold vector. The name, descriptor and geometry have one first-party definition. Native builds use small opt-in metadata adapters; native engine credits remain explicit attribution.

## Production captures

| Surface | Desktop 1440x900 | Compact 320x640 |
|---|---|---|
| Home | [Capture](brand-home-1440x900.png) | [Capture](brand-home-320x640.png) |
| Guided tutor | [Capture](brand-skill-chat-1440x900.png) | [Capture](brand-skill-chat-320x640.png) |
| Appearance | [Capture](brand-appearance-1440x900.png) | [Capture](brand-appearance-320x640.png) |
| Native Chat | [Capture](brand-chat-1440x900.png) | [Capture](brand-chat-320x640.png) |
| Classroom | [Capture](brand-classroom-1440x900.png) | [Capture](brand-classroom-320x640.png) |
| Providers | [Capture](brand-connections-1440x900.png) | [Capture](brand-connections-320x640.png) |

[Sign-in](brand-sign-in-1440x900.png), [light mode](brand-light-1440x900.png). These are real production pages with disposable synthetic identity and real empty state, without model calls or response mocks. Existing owner-authorized painting is unchanged. Fourteen captures are committed here; hashes of all 32 captured states (including intermediate viewport sizes) are recorded in manifest.json, with explicit committed flags. The complete ignored fixture is .phase0-artifacts/merge-kit-combined-0058d33b96.

## Verification

- Implementation fdbb696; native brand patches 4e9c848 and 118370c. Final production shell/native images and installed immutable IDs are in [manifest](manifest.json) and [local update](local-update.json). Tutor skin is 66 changed lines against v1.7.4; classroom skin 36 against v1.5.0; separate unchanged behavior patch 49.
- Windows shell: 16 tests pass; production build exit 0 before final label-only cleanup. The exact final source Docker production build exits 0. Both native integrated production builds also exit 0.
- Tutor frontend: 1,407 Node and 1,464 unit tests pass, 262 unit files. Classroom identity: 278 tests / 14 files pass. Its older full baseline remains 16,346 pass / 40 fail / 922 skip and prior post-patch full attempt crashed. These focused checks are not a full-suite green claim. Gateway source is unchanged; its earlier 97-test results remain recorded in the Appearance checkpoint.
- Final combined Chromium acceptance exit 0: **30 layout cases** across six routes, each at 1440x900, 1024x768, 768x1024, 390x844 and 320x640. Actual document titles, canonical header name/path, visible compact mark, document/header bounds, decoded ICO and equal ICO/Apple bytes across all three origins; native root icon routes and retained classroom attribution; saved/reloaded light appearance; zero browser exceptions. Sign-in name/title captured before credentials are entered. Real native SSO, host-bound sessions, replay 403, forged-header stripping and logout denial all pass. See [acceptance log](acceptance.log), [browser steps](browser-acceptance.log) and [layout metrics](brand-layout-metrics.json).
- **231 visible text runs** pass pixel-backed contrast sampling at normal 4.5:1 / large 3:1 thresholds. Minimums: Home 4.81, guided tutor 5.49, Appearance 6.00, Chat 4.23 (large heading), classroom 4.02 (large heading), Providers 6.68. Six reports, computed text rectangles and corresponding text-hidden background images are committed. This is sampled default-state evidence, not a full WCAG audit or light-mode contrast claim.
- Final exact tested images installed into the existing owner 8081 project; shell title Herbart and shared SVG/ICO/Apple bytes verified after installation. Unsigned native icon/shared-asset requests remain 401. Existing volumes, unrelated containers and 8080 preview preserved. No provider credentials read or changed, no owner reinitialization.

Initial checks failed because Playwright 1.57 deliberately aborts intercepted URLs ending /favicon.ico (its server/frames.js requestStarted branch). The browser test uses a harmless query on that same real route for byte/decoding checks; exact shell paths additionally return 200 through HTTP. No response substitution or production route workaround. A later guided-tutor assertion caught two labels that had not been replaced due to shell stdin encoding; the source was corrected, rebuilt and the complete final run passed. These attempts are not counted as passes.

## Visual review

Self-assessment, criteria in UI-STANDARD order: backdrop depth; glass transparency; separate panels; pill navigation; icon dock; dense real data; one focal accent; typography/contrast; copy/cleanliness; motion. Existing material/layout is preserved; the identity adopts its theme text colour and small mark replaces the long wordmark on compact widths. Scores describe observed production captures and retained interaction behavior, not an owner acceptance decision.

| Surface | Ten scores | Total |
|---|---|---|
| Home | 2,2,1,2,2,1,2,2,2,1 | 17/20 |
| Guided tutor | 2,2,1,2,2,1,2,2,2,1 | 17/20 |
| Appearance | 2,2,2,2,2,1,2,2,2,1 | 18/20 |
| Native Chat | 2,2,1,2,2,1,2,2,2,1 | 17/20 |
| Classroom | 2,2,1,2,2,1,2,2,2,1 | 17/20 |
| Sign-in | 2,2,2,2,2,1,2,2,2,1 | 18/20 |

Five differences from the supplied Clack references: (1) original H/book mark instead of Clack's symbol; (2) owner-authorized painting instead of the city/car wallpaper; (3) learning routes and compact bottom dock instead of editor chrome; (4) responsive full Appearance page rather than a fixed editor settings window; (5) native learning controls retain functional layouts while sharing the product identity. Branding fixes are the canonical mark/wordmark, browser and Apple icons, consistent titles/sign-in, compact header fit and clearly separated engine attribution. No exact reference-match claim. Prior seven Home blur groups and broader native layout/performance/accessibility work remain open.

## Scope and reproduce

Branding is complete for the shared chrome and listed surfaces. This does not complete the 118 requirements, provider/tool consolidation, encrypted shared credentials, official ChatGPT registration/access, live model inference or full native parity. Existing Appearance visual review, G2 and public-release gates remain. Naming/application was explicitly delegated; no additional naming permission is required.

Build fixed local images as described in the Appearance/desktop reviews, then run from PowerShell:

```powershell
$env:BRANDING_UI_CHECKS='1'
$env:HOME_UI_CHECKS='0'
$env:APPEARANCE_UI_ONLY='0'
.venv-deeptutor/Scripts/python.exe -B -u deploy/tests/check_combined_native_sso.py
```

Use only the harness's random project and port 18105. Do not run another disposable Docker job concurrently; it asserts preservation of every pre-existing container and volume. Logo exports regenerate with npm run build/dev in apps/shell. No native volume or service identifier rename is needed.
