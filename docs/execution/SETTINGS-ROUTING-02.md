# SETTINGS-ROUTING-02 · shared assignments and native execution

Work order 2 · S3-02 and S4-01/02/03 · 2026-12-12 · active

## What works in Connections & models

Choose an existing model or provider for a single purpose without replacing every learning default. The current assignment, the resolved provider and model, and the engine's readiness are distinct. Expand background tasks to set a specific exception such as Reading quizzes. Classroom Quizzes has an independent setting. Use the existing advanced controls to create or edit native service profiles, custom headers, transport, limits and other engine options.

- The eight service entries, ten task types and 21 Classroom roles come from the running authorities. No hardcoded second catalog. Deployment locks, permission failures and configuration-only roles retain their authority. Provider-only capabilities do not require a fictitious model.
- The same compact review shows the proposed provider and model on phones and desktops. Cancel or Escape makes no write. Saving refreshes dependent settings. Undo is offered for a recoverable assignment while its version is still current. Advanced settings remain accessible.
- A provider's declared capabilities describe its intended uses. They cannot supply a missing native speech, search, vision, indexing or generation configuration. Changing an endpoint or provider kind requires an explicit key replacement or removal if a key was stored. ChatGPT retains its existing selection when available.

## Write contract and recovery

1. Read the redacted catalogs under the current identity. GET `/gateway/connections/readiness` is read-only. Expose opaque, signed choices bound to the owner, engine, catalog state and role. Filter unavailable managed providers. Existing assignments remain inspectable.
2. POST `/gateway/connections/routing` uses the existing write and CSRF checks. Serialize with the native default apply/restore lease. Read fresh state, validate the choice against that role and reject a stale review, cross-role choice or locked setting before writing.
3. Submit the smallest native change. The service registry accepts a default or task choice. Classroom accepts one revisioned slot set or clear. Preserve unknown fields, unrelated providers, overrides and native options. A model change discards incompatible model-specific thinking as in the original editor. Explicit Off and returning to inheritance replace the slot override.
4. Read back the selection, including after an ambiguous server failure. Never retry a mutation automatically. A failed verification requires a refresh. The encrypted vault retains one reversible prior assignment per owner and engine, without copying credentials. A later change blocks stale undo.
5. The Tutor registry lacks an atomic compare-and-set between last read and POST. Redacted secret-only changes outside Camus can evade the comparison. Preserve the native editor for unrepresentable configurations. The [field map](SETTINGS-FIELD-MAP.md) distinguishes current scope from planned learner controls.

## Reproduction and bounded evidence

Product commit `101a13b`. Five immutable local image IDs are recorded in each private test folder. The two changed images are Shell `88ec2c7a` and Gateway `418ed0df`. Tutor API `b0efe3b6`, Tutor Web `618ce8eb` and Classroom `2f6a2a4c` are unchanged. No engine sources, live account, models, learning data or trusted-provider configuration were edited to obtain these tests.

- `deploy/tests/check_ui_release.py --settings-only` takes the same five full local image IDs via `--shell`, `--gateway`, `--tutor-api`, `--tutor-web` and `--classroom`. It retains the full network isolation and identity checks. The default release run still includes inventory and other workflows.
- `merge-kit-combined-10cff6ccf6` passed Settings and the inventory of 95 routes and 220 states with zero findings for the automated criteria. Review captures are private under `docs/qa/2026-12-12-routing/REVIEW.md`.
- `merge-kit-combined-3dca369a31` passed through both actual APIs and Chromium. It exercised scoped apply, cancel, focus return, unrelated values, option retention, drift, restoration, both quiz choices with duplicate model IDs, native Classroom verification with the selected saved provider, Chat streaming, Stop, continued conversation, reopen and load recovery. The provider was an isolated local responder. The five Settings widths included 320px. Assignment reviews were captured at 360 and 1440. Across 13 measured views, 382 sampled text runs passed with minimum ratio 4.77.
- The gateway unit suite ran 283 cases with 3 platform or environment skips. Shell ran 129 with no skips. Tests cover each service, inheritance/Off/reset, invalid choices, locks, lost responses and conflicting undo. The original task implementation resolved each of the ten distinct task scopes to the chosen provider and reset to the original catalog in `deploy/tests/check_native_task_inheritance.py`. The real bridge and native SDK classified simulated 401 and 503 failures correctly in `deploy/tests/check_native_provider_errors.py`.
- Separate read-only offline containers using the same API image executed `check_native_liteparse.py` and `check_native_final_engines.py parsers` and `video`. Verified original PDF and Office ingestion, scan OCR, physical page references, structured table, link and embedded image handling, Docling, MarkItDown, PyMuPDF4LLM and 25 native video frames plus the self-contained HTML player. Synthetic inputs only.

## Remaining work

Verify lifecycle, cross-editor conflicts and recovery through consuming workflows for each service, including embeddings/indexing and retrieval, speech, search, generation, media, agents and channels. Exercise supported live providers separately from the isolated transport checks, with explicit prerequisites, data-sharing scope and cost controls. Confirm standalone, desktop and deployment variants and maintain the prior visual review gate. No whole capability or requirement passes from an assignment count or a synthetic reply alone.
