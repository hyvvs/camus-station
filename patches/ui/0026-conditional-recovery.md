# Conditional UI and resource recovery

Work order 1 · 12 December 2026 · Camus Station

## What broke

A stale link could leave the frame empty, print an API path, label an unread page as saved or present two competing warnings. On a short screen a successful keyboard click also concealed a layout defect. The Chat explanation could scroll above its own buttons. An unreadable Book notification could sit under the dock.

## Integration boundary

- `apps/shell/continuous/resource-recovery.jsx` renders the destination chosen by the current route. It has no store or resource lookup. The existing tutor workspace adapter scopes return links. Classroom checks the original project availability response. Unknown Memory keys are rejected by their native allowlists.
- `apps/shell/lib/native-branding.json` holds exact-source guards for the small native rendering changes. Native data, translations, access services, storage, route ownership and user-authored text keep their original identifiers. No changes were made to either vendored tree.
- The context client tags only failed conversation selections with an HTTP 403 or 404 as unavailable. The application compares both workspace and conversation before displaying that result. A new selection supersedes late responses. Cold failures retain native Cancel and Retry. The link to a fresh chat appears in that same view. An unrelated sync outage keeps the original retry.
- Knowledge resolves aliases through the native detail endpoint. A missed detail can be retried after a permission or catalogue change. Success must select that exact collection. Its native Create control stays available in recovery. A cancelled request cannot reopen the previous collection. The separate delete guard remains in effect.
- Books keeps its original library fallback and domain translation. The native notification retains its duration, live status and dismiss handler. The phone inset now clears the dock. Reading, legacy video, Mastery, Partner and Notebook returns retain native destinations. The video retry still runs the original migration only in response to that flow.
- CoWriter distinguishes a failed initial read from a failed save. Initial retry re-enters the original scoped draft loader, which checks revision and restores local blocks where applicable. A settled page has the original controls, including draft preservation, revision conflicts, manual reload and review. A text-only legacy document still initializes its editor blocks. The test verifies that conversion before checking read retries for unintended writes.
- These are changes to existing screens. No new provider, feature toggle, account flow, dependency or data migration was added.

## Reproduction

Use an isolated installation with five locally verified runtime image IDs as in [0025](0025-populated-learning-controls.md). Keep the 12 GiB minimum build reserve. This run required 16 GiB before each candidate build and 14 GiB before each desktop exercise.

1. Run `node --test` inside `apps/shell` and `node apps/shell/scripts/audit-native-branding.cjs` at the root.
2. Run `python deploy/desktop/check_native_setup.py <binary> --conditional-ui --ui-shell-image <candidate-id> --ui-tutor-image <desktop-api-id>`. This uses the private desktop API with its bridge. Never substitute an owner browser or profile. The check creates a fresh installation on the dedicated test port. It denies non-local browser requests. The runner removes its own disposable project on exit.
3. Check all 21 link families on desktop and phone, including actual keyboard destinations, shared frame retention and hit targets. For Book failures the original route already returns to the library. Assert the native notification is visible above the dock and can be dismissed. Check recovered Knowledge access, saved CoWriter responses, both Memory indexes and the light palette.
4. Repeat with `--learning-ui` for populated records. Exercise `--cowriter-ui` for existing revision and import behavior. Run the combined checks for original saved and cancelled Chat behavior, supported settings, authorized material readback, and the 95-destination inventory. Keep all private captures and disposable records outside Git.

The missing-resource cases deliberately include real missing requests. A 404 in isolation does not count as a pass. Inspect the rendered response and the destination after the action. The CoWriter 403 and 503 interruptions are injected at the browser boundary. Only the subsequent reads use the real test document. No external provider quality, project entitlement, remote message delivery or complete learning journey is inferred from this evidence.
