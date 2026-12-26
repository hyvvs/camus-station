# Native ChatGPT recovery checkpoint — 2026-12-02

The installed app completes a real gpt-6.2-sol plain native Chat reply and a kept-active Socratic turn. The latter calls native read_skill, loads the reviewed guidance, completes without an error, and its final answer exactly matches the reopened saved assistant message.

## Changes

- Preserve provider HTTP status and allowlisted error codes. Authentication and malformed-request errors no longer become false gateway/Ollama transport advice.
- Return a safe specific OAuth failure reason to the existing Settings error presentation. Reconnect and the original AI settings header remain; the added callout was removed following owner feedback.
- Strip unsupported prompt_cache_breakpoint protocol metadata from ChatGPT-plan input blocks. Preserve actual text, tool arguments, schemas, reasoning items and call IDs; other configured providers retain their native path.
- Retain authorization through temporary renewal failures; handle documented terminal renewal codes without erasing the saved registration or changing the selected model.
- Preserve original strict signature, issuer, audience, temporal and nonce validation. A speculative clock adjustment was not used by the successful sign-in and was removed. The historical rejected-identity sub-check remains unproven.

## Verification

- Gateway suite: 226 tests, one original skip, zero failures. Run with the pinned gateway dependencies and PYTHONPATH=services/gateway;packages/contracts/python: `python -B -m unittest discover -s services/gateway/tests`.
- Shell: 67 tests pass: `node --test apps/shell/tests/*.test.mjs`.
- Original native SDK/error-classifier contract: `python -B deploy/tests/check_native_provider_errors.py`. Network disabled, read-only disposable container; no account or model contacted.
- Isolated production browser fixture 40a83f9b97 passes failed-OAuth return, normal header/no added recovery callout, original native streaming, transcript reload, both drafts, Back/Forward, unsaved Settings guard and Classroom action. Zero cross-engine document requests/SSO/page errors; pre-existing containers/volumes retained.
- Actual owner-account acceptance: plain native reply matched; native read_skill loaded guidance; Socratic turn completed; final reply equals persisted content on reopening. Four earlier skill requests were rejected before inference; the nested cache-marker correction resolved that failure. Further live model tests stopped after acceptance.

Final installed Shell: 57c8fbbab78298fdb4c20955caf3b8edb44849d59e57a9289e6f597652fd9272. Gateway: 6a5748cb0260469ce1e414b09200ea7b1c775f7670f0793c83d507778178ba88. Exact pins are in deploy/compose.continuous-local.yaml. Original Tutor runtime, other containers/volumes, effective model settings, current authorization and conversation IDs remain. Encrypted consistent vault snapshot and exact-image rollback accompany the prior restored eight-volume backup.

## Prior continuous cutover and scope

Actual browser export/readback, unchanged native schemas, restored server baseline/upgrade/rollback and settled draft/context regression were verified before the provider correction. The live older-conversation return observation remains a separate S2 check. No whole stage/row is promoted: all 118 requirements/32 tasks/equal journeys remain, including full Classroom and starter workflows. No direct desktop/browser mouse or keyboard control is authorized; use read-only screenshots and backend diagnostics.

Detailed screenshots, production/failure logs and the secret-free live receipt are retained locally and excluded from this public source checkpoint. Automatic approval review rejected publishing those additional artifacts without explicit owner approval. Raw events, actual transcripts, browser exports, OAuth tokens, encrypted vault snapshots and private deployment configuration are never published.
