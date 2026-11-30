# Camus Atelier, light themes and Connections review

Implemented and installed locally; real ChatGPT authorization/inference and owner visual acceptance remain pending. Naming was delegated by the owner (ADR 0011). No full-product parity, merge or release claim.

![Connections](connections/connections-empty-1440.png)

![Reviewed model change](connections/connections-review-1440.png)

![Camus Home](appearance/brand-home-1440x900.png)

![Protected light theme](appearance/light-forced-dark-protected.png)

## Verified

The production appearance run is merge-kit-combined-3596aa1b90; the final installed Connections/native run is merge-kit-combined-6db24c39e6. Logs, exact image IDs, runtime/harness hashes, sampled backgrounds, contrast runs/reports and selected captures are alongside this review. These are isolated synthetic owners. The test provider serves a synthetic transport response; it establishes settings/routing behavior, not real inference or tool quality.

- Thirty brand/header/icon responsive cases across six routes, all canonical icon bytes on three origins; native SSO, replay denial, forged-header replacement and logout.
- Sixteen Daylight/Cream combinations: wallpaper on/off, glass/reduced transparency, normal/increased contrast. Explicit color-scheme protects the app from the tested Chromium force-dark flags; settled light baseline vs forced-dark mean pixel error 0.0000. Native Chat/classroom protected too. Other extensions/engines are not universally certified.
- Appearance sample: 1407 text runs, zero failures across 25 reports. Final Connections: 35 text runs, zero failures; minimum 6.48:1. This is sampled contrast, not a full WCAG audit.
- Shared private provider save; reviewed model default application in both actual native APIs; key redaction; actual private model-catalogue transport; restoration of both native defaults and canonical metadata; reload; native advanced model controls; widths 1440, 1024, 768, 390, 320.
- Windows gateway 143 run: 142 pass, one symlink skip. Offline/non-root/read-only Linux gateway 143 run: 141 pass, two Node-only skips covered on Windows; Linux symlink case passes. Contracts 29 pass on both; shell 16 pass and Windows/current Docker production builds exit 0.
- Tutor frontend Node 1,407 and unit 1,464 pass / 262 unit files. Classroom focused identity/settings/models/SSRF selection 1,094 pass / 47 files. Historical full classroom baseline 16,346 pass / 40 fail / 922 skip, and earlier full-run crash remain unresolved; not a full-suite green.
- Installed exact tested image aliases in the existing 8081 owner project. All volumes, unrelated container IDs and 8080 preview retained. Public Connections 200, unauthenticated connection metadata 401, public internal-provider ingress 404.

The app uses Camus Atelier in titles/consent and Camus in compact chrome, with an original C/book mark. Native metadata title-only follow-ups are c716ffc and 9f28023. Native skin totals remain Tutor 66 / classroom 36, with the independent classroom behavior delta 49; no provider/dispatcher source patch.

## Observed visual assessment

Criteria in UI-STANDARD order: backdrop depth; glass fill; separate panels; pill navigation; icon dock; real data density; focal accent; typography/contrast; copy/cleanliness; motion. Scores are self-assessment of production captures/retained interaction, not owner approval.

| Surface | Ten scores | Total |
|---|---|---|
| Home / Chat / classroom | 2,2,1,2,2,1,2,2,2,1 | 17 |
| Appearance / Connections | 2,2,2,2,2,1,2,2,2,1 | 18 |

Differences from the Clack reference: original Camus identity, the owner-authorized painting, learning-focused actions, responsive full Settings pages and preserved native advanced layouts. Refinements applied: semantic light fallbacks/cream text/account button; browser recoloring protection; fixed-size nav icons with wrapping labels; reviewed apply/restore controls; direct native advanced-model entry. Existing motion remains restrained; the requested broader elevation/scroll transitions follow real LLM acceptance in ADR 0011. Seven Home blur groups vs approximately six, full accessibility/performance, broader native layouts and owner visual review remain open.

## Limits and next work

Official OAuth protocol, encryption, identity/plan separation, refresh/revoke, usage errors, tool/structured-output translation, reasoning round trips, logout and return-to-workspace tests are synthetic. The owner must perform the actual OpenAI consent; then verify real streamed tutoring, read_skill/tool execution, transcript restart and generated classroom content. Current identity is one explicitly provisioned local owner; a previously linked browser can return through verified ChatGPT identity while its native identity remains valid. General new-user/multi-user onboarding, all provider-specific/service mappings and the capability wizard are still required.

All 118 requirements remain mandatory and no full row is promoted. Native optional modules are not fully installed in the limited core/server profile; the observed defusedxml error remains open. Native features/options are retained; current first-party mapping covers chat defaults and native advanced settings remain reachable. G2, new-screen visual acceptance, release/license and merge gates remain.

Initial failed attempts are retained as history, not counted as passes: a select label needed a precise accessible name; a combined contrast sample ran before the final resize settled and was corrected without changing thresholds; an incorrect shell build context was stopped and the standard apps/shell context used. Unit-test fixture/name mistakes were corrected before the final green runs.

Reproduce with the fixed local image aliases using PowerShell: set BRANDING_UI_CHECKS=1 and CONNECTIONS_UI_CHECKS=1, then run .venv-deeptutor/Scripts/python.exe -B deploy/tests/check_combined_native_sso.py. Run the offline suite with docker compose -f deploy/compose.contract-tests.yaml run --rm --no-deps contract-tests after tagging/building its current gateway image. Tests create and remove only their random fixture project on 18105; do not run overlapping disposable Docker jobs.

Committed logs normalize line endings and trailing whitespace; original raw logs remain in the ignored artifact directory. A final source whitespace cleanup does not change behavior; the gateway image was rebuilt and local public probes rerun.
