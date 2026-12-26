# Populated learning surfaces and scoped native confirmations

2026-12-11 through 2026-12-12. UI-COH-01 covers existing native surfaces.

## Observed problems

- Knowledge deletion used a browser confirmation outside the Camus surface. The warning includes actual workspace usage and must remain exact.
- An asynchronous confirmation could reappear after Home/Back. A delayed native workspace-usage lookup could also finish after leaving its target.
- A valid native API-created knowledge base could open as "No knowledge base selected" because the retained catalogue did not include it yet.
- In Reading, Enter/Space on a nested Delete annotation button was handled by its ancestor annotation row, preventing the native button from activating.
- The continuous frontend had no explicit native Classroom editor build flag. The native editor is default-off, so the existing Edit action was unavailable in this build.

## Changes and preservation

`apps/shell/lib/native-branding.json` guards exact original source hashes and applies small build-time adapters. No physical engine source changes or data-format changes.

Knowledge uses the existing first-party `useWorkbenchConfirmation` and original native PickerShell focus/Escape contract. Original impact lookup, translated warning, native deletion, error handling and selection callbacks remain. The helper cancels navigation/unmount/scope changes; a generation guard rejects a stale impact lookup. Warning paragraphs retain their original line breaks. A catalogue miss whose original detail endpoint resolves triggers one original force-refresh without a spinner; the existing alias handling remains, and missing/denied/abandoned lookups do not gain access or manufacture a resource.

Reading's row key handler ignores events originating from descendants. The row still responds to its own Enter/Space, and the original nested button/annotation callbacks remain.

`deploy/Dockerfile.continuous` exposes the original `NEXT_PUBLIC_MAIC_EDITOR_ENABLED` build argument, defaulting to true for Camus. This enables the original desktop editor; it does not replace the editor, change owner/read-only guards or enable the separate agent workbench runtime. An explicit false build value remains available. Original narrow-window playback behavior and course persistence remain native.

All providers, native technical IDs, required attribution, learner text, engine options and storage authorities remain. The Reading verifier distinguishes owned labels from learner annotation/PDF content; it does not rewrite either.

## Additional defects found during production checks

- A chapter turn after Knowledge could re-fetch the previous route and reload the whole workspace. Only same-origin client chapter changes in the same Book and explicit workspace use the framework history API. Native URL scoping, reader state, saving, Back/Forward, cross-book links, other queries and hashes retain their existing handling. The regression exercises ten Home/Back cycles and verifies heading, persisted location and no document or chapter Flight request on keyboard turns.
- A saved quiz could update progress and then fail when adding the question to the bank. The current native Book lacks a legacy optional chat attribute. The image overlay in `deploy/Dockerfile.book-assessment` checks the exact router hash and replaces only that attribute read with a default-empty lookup. Existing page conversation precedence and a legacy book link survive. No chat, schema, migration or extra assessment is created. The desktop test uses a matching overlay on its bridge-bearing image. Local deployment uses the API with the existing bridge mount. Each derivative inherits its own parent's runtime configuration.
- Header, pager, syntax, focus, timeline and panel colors now respect the shared surface. The chapter loading status stays readable at full opacity while its native orb animates. A deliberate hold of the original response tests both loading and settled content. Short Classroom edit windows scroll internally to preserve the control targets. Edit and stage return, title readback and keyboard focus are tested. The Shell image makes its own optimized image cache writable to its node process.
- The system editor label now reads Camus Station in the bundled locales, including reversed French wording. Real filenames, links, provider names, learner content and license records are preserved.
- Production review exposed Home's fixed evening greeting, a legacy Classroom slogan and incorrect singular slide labels. Home uses Chat's local day boundaries and refreshes the date when the page becomes visible or the hour changes. Classroom reuses its own translated question on desktop. Its original mobile subtitle remains. Native card values and invariant units survive.

## Verification

The 46 progress/export/reading and 23 Knowledge upload/Book assessment cases pass on the baseline and the extracted corrected router. Shell source checks include native callback/API preservation, one guarded catalogue refresh, and original-versus-adapted row keyboard behavior. Production image/control/contrast/recovery results and exact installation status are recorded in docs/execution/UI-COH-01.md when verified. Isolated synthetic saved content is not a real provider, retrieval, generation-quality or whole-learning-journey acceptance claim.


Run `node --test` inside `apps/shell` and `node apps/shell/scripts/audit-native-branding.cjs` from the root. Build the isolated router with an empty context, no network and the verified local parent. Use the existing native test executable with `deploy/desktop/check_native_setup.py <binary> --learning-ui --ui-shell-image <shell-id> --ui-tutor-image <desktop-api-id>`. Repeat using `--memory-ui` to test interruption and saved document recovery on a disposable installation. The Memory check selects its API by immutable ID and verifies the random project, service and matching installation labels before restart. The registry of in-flight jobs is process-local. Recovery means an honest interrupted state and safe retry, never a silent rerun.


The broad offline regression command is `python deploy/tests/check_ui_release.py --shell <id> --classroom <id> --gateway <id> --tutor-api <id> --tutor-web <id>` using the gateway development interpreter and full local sha256 IDs. This uses the API with the local bridge mount. Only the disposable proxy has loopback ingress. The two application networks must be internal. The runner reuses the combined browser checks and writes private results under the generated test project. The installed owner stack is excluded.

For a quick repeat of only the rendered route checks, append `--inventory-only` to that command with the same five IDs. This retains the real isolated native services and checks the frame, system branding, layout and 16 control roles for empty accessible names on entry, narrow, modal and palette states. It skips the broader workflow and full contrast passes. The default still runs all 33 original switches. A route count is not a count of successful operations.
