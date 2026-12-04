# SETTINGS-SYNC-01: scoped learning defaults without native option loss

S3-02/S4-02 increment; all118 requirements/32 tasks/three equal journeys remain mandatory. No native source patch, dependency change or persistent data-format migration. Original native APIs/validators/stores remain authorities. This is the existing Connections & models screen, not a new screen or competing settings system.

## Observed problems and correction

- The model selector always requested both engines although the adapter already supported a single target. The same compact Use in checkboxes now select Chat, Classroom or both for saved ChatGPT and API/local connections. Neither selected disables Apply; the existing review/cancel/focus behavior remains.
- Repeated activation trusted a journal phase. It now rechecks the saved connection and actual selected native profile/model/route, rejecting drift without writes. History describes a past application rather than asserting the current default is configured.
- Reselecting a generated profile rewrote supported native headers, additional model entries and Classroom provider options. Matching managed routes now use default-only native writes; existing supported and unknown options remain. A manually customized route is refused rather than overwritten.
- A second engine could change during the first engine's write. Each target is reread immediately before its write; Classroom retains its original revision CAS; a final semantic readback verifies both. Failed requests restore only their own defaults and keep concurrent choices.
- An older review of the same model could restore over a newer review because both use the same generated IDs. Restore checks the existing review history, including intervening disjoint choices. The older button is disabled and the server also rejects it. Disjoint restorations remain usable; later restoration skips already-restored history instead of resurrecting it.

## Verified source checks

Five added regression cases fail on the original adapter before corrections. Sixteen focused native-settings cases pass after correction; the full gateway suite runs270 tests, one original skip, zero failures. Shell75 tests pass. Tests include original failure/lost-response rollback, locked-role restrictions, owner isolation, expiration, unrelated native edits, explicit per-engine writes and interleaved restore history. No real account/model call is made.

## Production and installation — verified 2026-12-03

Final isolated production **e562c2da9e** passes on exact Shell **sha256:8d12f00d5e4fa6c20af9c0078ccd037c0b0a7aefc878b6519eb71f10088c6da6** and Gateway **sha256:fd075e2ba0d92e181507979bc9369804dc58ffae750ca06230cbc16937c434f2**. The firstparty pair is now installed; original full25 APIb17fc685/private worker1fd68c6b/Classroom97809766/native web618ce8eb/proxy4c6e91c6 remain unchanged.

The actual existing UI creates a local fixture provider, selects each target separately, cancels/reviews/applies, checks original native readback, edits supported options through original native APIs, reselects without option loss, rejects an older restore and manual default drift, verifies repeated activation and restores the native choices and canonical learning value. A targetless selection cannot apply. Restored choices intentionally retain profiles/options; explicit synthetic native cleanup keeps the test's later original empty-default teardown valid. No owner profile is pruned or inferred from this fixture cleanup.

Five widths1440/1024/768/390/320 and review-dialog bounds pass. Graphite/Daylight/Paper have183 measured visible text runs, minimum ratios4.77/5.11/5.16, zero failures. Production captures were inspected; private agent rubric17/20(no zeros), existing-screen refinement only. Prior owner visual approval remains pending before a new screen. Settings operations make zero real model turns; ordinary transport acceptance uses only the explicit synthetic model service.

The same production run passes the original persistent frame, both drafts, Settings unsaved guard, Back/Forward, streamed synthetic native reply/reopen/reload and original native action; capability readback(8 services/21 roles); material/file/Reading/Book/Knowledge metadata, durable selection/CAS/deletion; and owner/scope/context/navigation regressions. Zero cross-engine document requests, SSO handoffs or page exceptions. All disposable resources are removed, pre-existing containers/volumes retained.

Eight original-data backup volumes were restored with original identities/modes into internal no-egress networks: exact full-profile upgrade, restart and older-image rollback pass, preserving original account/default/settings/conversation IDs and captured material metadata. Clones are removed. Live installation preflights running work, snapshots the encrypted vault/native metadata/session IDs and records exact image rollback, then replaces only Shell/Gateway. Existing gpt-6.2-sol/account authorization, learning value, all-workspace conversations, native config, volumes and the other8 runtime containers are preserved. Native25/readiness/material metadata readback passes. No owner desktop/browser/mouse/keyboard operation or reconnect.

Source270 gateway tests(one original skip) and75 Shell tests pass; no dependency or native source change. No full native-suite rerun is claimed for unchanged native images. Private evidence: docs/qa/2026-12-03-settings-sync/REVIEW.md and .phase0-artifacts/settings-sync-{production-final,restored-stack,owner-install}.log; separate private restore/install/source-backup receipts retain exact IDs. QA artifacts and credentials are excluded from source publication.

## Boundaries still open

This completes neither C3 nor S3-02/S4-02. Full canonical field writes/import/reconciliation across all8 Tutor services and21 Classroom roles, full provider lifecycle/references/deletion, configured non-text capability execution, secret-only native edits behind redaction and all three learning journeys remain in EXECUTION-PLAN. Original standalone CLI/SDK/native modes remain present; this increment does not reverify them all.

The original Tutor settings API has no revisioned compare-and-set. The fresh guard narrows its last-check/POST race but cannot make that native transaction atomic. Classroom's native revision guard remains atomic. Generated transport secret-only changes cannot be proven from redacted GETs; semantic route verification is not credential/inference verification. Preview/Apply cannot silently repair drift. No automatic retry of an uncertain write is added.

## Reproduction

Run the gateway tests with PYTHONPATH=services/gateway;packages/contracts/python and .venv-deeptutor/Scripts/python.exe -B -m unittest discover -s services/gateway/tests -v; run node --test apps/shell/tests/*.test.mjs.

Build the gateway candidate offline from the previous installed74b5f9f3 image, copying only first-party native_settings.py/connections.py. Build the production joined frontend using deploy/prepare_continuous_context.py, frozen native assets and the matching original Classroom action build. Set SETTINGS_SYNC_CHECKS, DIRECT_WORKSPACE_UI_CHECKS, CONTINUOUS_NATIVE_CHECKS, CONTINUOUS_OWNER_ADMIN_CHECKS, CONTINUOUS_FRONTEND_CHECKS, CAPABILITY_READINESS_CHECKS, MATERIAL_RESOLUTION_CHECKS, MATERIAL_CATALOG_CHECKS, MATERIAL_SELECTION_CHECKS, CONTEXT_RESOLUTION_CHECKS and SELECTED_CONTEXT_CHECKS to1; run deploy/tests/check_combined_native_sso.py. Mutable tags are frozen to exact IDs before start. Browser tests use a fresh synthetic owner and isolated model fixture; screenshots, native diagnostics and backup receipts remain private. All disposable resources must be removed before running another Docker rehearsal.
