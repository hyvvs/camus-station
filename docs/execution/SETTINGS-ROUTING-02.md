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
5. The Camus adapter now compares the reviewed catalog at commit under the single-worker native service lock. The opaque review includes changes hidden by native redaction. Preserve the native editor for unrepresentable configurations. The [field map](SETTINGS-FIELD-MAP.md) distinguishes current scope from planned learner controls.

## Reproduction and bounded evidence

Product commit `101a13b`. Five immutable local image IDs are recorded in each private test folder. The two changed images are Shell `88ec2c7a` and Gateway `418ed0df`. Tutor API `b0efe3b6`, Tutor Web `618ce8eb` and Classroom `2f6a2a4c` are unchanged. No engine sources, live account, models, learning data or trusted-provider configuration were edited to obtain these tests.

- `deploy/tests/check_ui_release.py --settings-only` takes the same five full local image IDs via `--shell`, `--gateway`, `--tutor-api`, `--tutor-web` and `--classroom`. It retains the full network isolation and identity checks. The default release run still includes inventory and other workflows.
- `merge-kit-combined-10cff6ccf6` passed Settings and the inventory of 95 routes and 220 states with zero findings for the automated criteria. Review captures are private under `docs/qa/2026-12-12-routing/REVIEW.md`.
- `merge-kit-combined-3dca369a31` passed through both actual APIs and Chromium. It exercised scoped apply, cancel, focus return, unrelated values, option retention, drift, restoration, both quiz choices with duplicate model IDs, native Classroom verification with the selected saved provider, Chat streaming, Stop, continued conversation, reopen and load recovery. The provider was an isolated local responder. The five Settings widths included 320px. Assignment reviews were captured at 360 and 1440. Across 13 measured views, 382 sampled text runs passed with minimum ratio 4.77.
- The gateway unit suite ran 283 cases with 3 platform or environment skips. Shell ran 129 with no skips. Tests cover each service, inheritance/Off/reset, invalid choices, locks, lost responses and conflicting undo. The original task implementation resolved each of the ten distinct task scopes to the chosen provider and reset to the original catalog in `deploy/tests/check_native_task_inheritance.py`. The real bridge and native SDK classified simulated 401 and 503 failures correctly in `deploy/tests/check_native_provider_errors.py`.
- Separate read-only offline containers using the same API image executed `check_native_liteparse.py` and `check_native_final_engines.py parsers` and `video`. Verified original PDF and Office ingestion, scan OCR, physical page references, structured table, link and embedded image handling, Docling, MarkItDown, PyMuPDF4LLM and 25 native video frames plus the self-contained HTML player. Synthetic inputs only.

## Document sources and service execution · 18 December 2026

**What the learner sees.** A completed Chat answer can show Retrieved pages directly below its text. Each control opens the matching page image and an excerpt. The list preserves retrieval order and groups repeated hits on a page. On reopening a saved chat, View sources fetches only that message’s trace on demand. This is a list of passages returned to Chat. It does not certify individual claims in an answer.

**Scope and trust.** The continuous frontend adds one component next to the original answer at build time. It keeps the native trace, Reading links, Mastery and message actions. Only structured retrieval records from a selected knowledge base with a relative PDF key, SHA-256 digest and physical page index qualify. Camus converts that index once to a one-based page number. It uses the original workspace, checks saved session, message and turn identifiers, and opens a same-origin page preview that must match the recorded digest. No path or link from generated prose is used. A stale page returns an explanation and a retry path. A missing trace cannot fabricate a citation.

**Reproduction.** Run `deploy/tests/check_ui_release.py --source-only` with the same five full local image IDs as the Settings suite. Use a disposable workspace and the contained network. The model endpoint, credential, speech, search and media responses are synthetic. Each native service and the browser build run locally. This command never needs personal keys.

- Browser batch `56e5c75a1e` uploaded a two-page PDF to Knowledge. A random answer appeared only on page two. The native index ranked page two first, and Chat returned its exact value. Page one held a control answer. Selecting each page, reopening the session and refusing an obsolete digest passed. A hit test located the visible preview above the composer at 1440, 768, 390 and 320 px. A rejected embedding credential left the original file intact. After correcting that credential, Retry succeeded without another upload. Independent top-one queries matched both pages in both indexes and both saved uploads retained the original hash.
- The same batch exercised speech synthesis to transcription, SearXNG results and a citation, image bytes, and video submission, polling and byte transport through the original Tutor adapters. Classroom used deployment-configured providers with saved assignments for speech, transcription, images and video. A stale edit returned 409. Restoring the previous assignments matched the original slots and providers. The video transport check uses a known byte sequence and a result URL. It does not measure video quality.
- Settings batch `f14d65f046` passed assignment and undo across both engines, a Classroom model response, Chat stop and recovery, navigation, shared material readback, stale revision refusal and retained references. The coverage includes eight Tutor services, ten task assignments and 21 Classroom roles. Individual execution checks cover a subset of those assignments.

**Home impact.** The existing recent session opens the same saved Chat. Evidence stays with the answer and original workspace. There is no separate history, tile, learner profile update or implicit material import. Long books, cross-engine source scoping and claim-level support still require the learning-materials acceptance ledger.

## Verification after resuming · 18 December 2026

- `node --test` in the shell passed 139 checks, including invalid source fields, ranking and de-duplication, turn identity, pagination and native answer preservation. The branding audit checked 92 inputs. Gateway connection, model routing and settings suites passed 18 tests.
- The original Classroom suites for agent model routing, web search, image and video generation, settings, provider configuration, quota and timeout behavior passed 1,248 tests. The optional SearXNG smoke test initially skipped because it expects a configured service. It passed separately against a loopback responder that required the exact original query and returned a structured result. No public web query was sent.
- Batch `3559f83e13` repeated the source and service workflow and added a 1,500-page synthetic PDF with similar distractor passages. The same browser upload and native index finished in 3.16 s from submission to observed completion. Independent queries returned the correct edition, random value and physical page as the first hit on pages 3, 750 and 1,498, in 134, 30 and 30 ms respectively. The original page endpoints returned each matching edition. The fixture uses sparse text and deterministic test embeddings. L2 still needs dense sections, scans, cross-references, realistic models, measured costs, and the full question set.
- Home batch `b2f60bca4c` reopened the same conversation, chapter and lesson, retained local tasks, switched palettes and covered sparse layouts, search, partial failure and retry. The citation surface adds no Home widgets.
- The original Classroom audio, media, model probe, PDF provider and service route suites passed 1,314 more tests. Together the Classroom runs passed 2,563 tests including the separately exercised SearXNG check.
- The pinned native Tutor test image `a6ca471c` ran with networking disabled, its standard first-run defaults and temporary storage. The extended Knowledge, RAG, voice, generation, model selection, agent, channel, Partner and group subset passed 2,518 tests and 26 subtests. The 47 skips cover optional LightRAG (28), GraphRAG (14), PyArrow (3), Matrix nio (1) and one opt-in provider integration case (1). The installed API lacks these four optional imports. The native task inheritance and bridge error checks passed against the pinned API image, including a permanent 401 and retryable 503.
- The production shell `7611226c` installed over `58746562`. The private eight-volume backup `source-preinstall-03593b8551` on G passed full reads and digest verification. A separate ten-service restore passed upgrade, restart and rollback with no egress. Only the installed Shell changed. The other nine services, account and learning default, native settings, conversations, materials, notebooks, Partners, Memory, appearance, backgrounds and volume inventory passed preservation checks. The receipt is in `source-ui-af815dda`. G2 review for the existing Chat screen remains open in the private `docs/qa/2026-12-18-source-pages/REVIEW.md`.
- All 283 gateway contract tests passed across isolated runs. Windows ran 280 directly, the two signed identity checks passed separately with the pinned Node workspace and synthetic keys, and Linux ran 281 including the storage symlink check. Linux skipped the same two host Node tests.

## Provider changes and recovery · 18 December 2026

Product commit `713733c`. Both installed engine source trees are unchanged. The gateway image `44b3ea33` reuses the installed runtime and updates three Python modules. Every gateway Python file matched the working tree by SHA-256. A fresh offline Dockerfile build could not resolve the package index because its install layer was uncached. No dependencies were added or fetched.

### User-visible behavior

- Switching the shared default changes inherited Classroom grading. A Partner explicitly assigned to another model keeps it. Removing that managed model stops the stale request before transport. An explicitly assigned backup remains eligible under the native Partner policy. Adding the model back restores the original primary without replacing the saved key. Models added independently in the advanced editor remain available.
- Provider saves and deletes share the native assignment lock. An older editor cannot revive a deleted provider ID. A provider revision change during request upload cancels that request before transport. ChatGPT has its separate existing authorization path.
- Returning to an empty Chat setup can require deleting the generated profile. Camus checks for additional profiles, additional models, custom headers, task references and visible Partner primary or backup references before changing either engine. A conflict asks the user to review those choices. The gateway rechecks the destructive step during restore or compensation. At this checkpoint the final read and write could still race. The conditional save below addresses this for the supported service.
- No Home or navigation changes. Saved chats, sessions and explicit choices retain their existing owners and storage.

### Reproduce on disposable services

Use the five immutable images from the acceptance receipt with `deploy/tests/check_ui_release.py`. Keep the model fixture isolated and use a separate invocation for each flag. Each run checked teardown, the original containers and volumes, and the closed test port.

| Test | Result |
|---|---|
| `--provider-only` · `022906b9e6`, extended `7c87669f24` | Two distinct synthetic provider keys expose the same model ID. Native Partner turns and actual Classroom short-answer grading prove which provider answered. Inheritance, explicit overrides, stale review, conflicting saves, stale undo, backup, recovery, Partner restart and restoring defaults passed. The extended suite checked all 14 text roles by reading the effective assignment after both switches. With the primary removed, a pinned quiz returned the original grading error (HTTP 500), and a Partner without an explicit fallback reported failure. Neither silently used the other active model. Channel turns using the original inbound handler and outbound queue reached the same Telegram thread across a model change. No listener or external delivery. |
| `--packaged-provider-only` · `5ae30a4ef0`, extended `4a80720ffa` | Same suite with the private packaged Tutor image `b85f27af` and proxy `812aabae`. Pass the packaged API as `--tutor-api`. Original receipt, proxy digest and absence of application source/configuration binds verified. This local service test covers the packaged proxy and API. Installer publication remains separate. |
| `--settings-only` · `769f60e2c7` | Scoped settings, draft retention, stop and recovery, navigation, shared material readback, both native editors and saved roles passed. Thirteen contrast captures, 382 visible text runs, zero failures. Repeated with `CHATGPT_RECOVERY_UI_CHECKS=1` in `c1657592dd` (13 captures, 391 runs, zero failures). A synthetic disconnected account and failed OAuth callback showed the existing single reconnect action and specific error. A gateway test checked both engine handles through disconnect and recovery using synthetic issuer replies. |
| `--source-only` · `875994c008` | PDF ingestion, failed indexing and recovery, citation previews, stale digest refusal, three first-hit page searches (131, 26, 25 ms), voice, search, images, video and service assignment restoration passed. |

The initial removed-model regression returned HTTP 200 instead of 422. Before the empty-restore guard, the original no-default restoration conflicted after a second profile had been added. The final regression requires HTTP 409 with both sets of assignments preserved. An unavailable model in a pending activation returns the specific `model_unavailable` error, while a stale editor revision returns a conflict.

Windows ran 286 of 289 gateway tests. The two Node identity checks passed separately with the pinned Classroom workspace. Linux ran 287 of 289, including the symlink check, plus 44 contract tests. All 74 deployment tests passed across Windows and the seven Linux-only filesystem cases. Shell passed 139 tests and the branding audit examined 92 files. The original CLI launched and stopped twice with 25 modules, a read-only package, working frontend and API, a reusable cache, and no external network.

### Installed state and limits

The private G-drive backup `provider19-preinstall-6f39b6cb58` passed a full read and hashes on all eight archives. The first restore probe observed a 502 when the shell was already serving but the gateway was still starting. Waiting for the actual gateway CSRF route as well as Home and Tutor resolved the race in the rehearsal. The isolated copy passed exact upgrade, restart and rollback. Receipt `provider19-bcf4a3c6` confirms only the gateway was replaced. Account and model metadata, settings, sessions, materials, CoWriter, Partners, Memory, appearance, backgrounds and volume inventory passed preservation checks. The production dashboard returned HTTP 200.

The owner readiness endpoint reported one ChatGPT connection, zero additional shared providers, a configured text model, and unselected Tutor embedding, search, voice, image and video services. Classroom has browser speech recognition available and no assigned speech synthesis, image, video, web search or document provider. These are configuration observations only. No account tokens, personal prompts or connection identifiers belong in the evidence. No live model or channel traffic was used.

## Live text and active requests · 18 December 2026

### Two approved requests

Before the client change, the installed Chat and Classroom runtimes each returned HTTP 200 and the expected `OK` using the selected ChatGPT account and `gpt-6.2-sol`. Chat used the native OpenAI-compatible provider with the active configuration and Responses transport. Classroom used the compiled model verification handler with its normal authentication and chat completions transport. Each received one short synthetic prompt. The checks limited transport to one outbound model request per engine, without personal materials, conversation history or saved test conversations. No extra live requests are authorized. These checks cover text access through the two adapters. Checking a saved conversation and generating a complete lesson end to end require separate evidence.

The live checks used API `b0efe3b6`, Classroom `2f6a2a4c` and gateway `44b3ea33`. The updated installation was checked through local readiness and readback only. Further workflow checks used disposable, network-isolated services. The owner has one shared ChatGPT connection. No additional live service or messaging credentials were supplied.

### Active requests during a change

A reproducible failure occurred when saving a shared default while a Partner reply and Classroom grade were waiting on the same provider. The grade completed but the Partner retried on a closed client. [Patch 0006](../../patches/deeptutor/0006-active-turn-client.md) at `0560cff` keeps a borrowed SDK client alive through the Python agent turn. Settings still invalidate the cache for new requests. A turn releases its client on completion, failure or cancellation. Revocation and provider rejection retain their existing handling.

| Scope | Repeatable result |
|---|---|
| `deploy/tests/check_native_turn_clients.py` | Matched both source hashes in the installed API image. Concurrent users, cancellation, reset, eviction, exceptions and shutdown passed with the network disabled. Provider error classification and task inheritance checks also passed. |
| `--provider-only` · `b7745ab7bb` and `--packaged-provider-only` · `d8465a3991` | After a synthetic 401, the next Partner and grading request succeeded with unchanged settings. The fixture held both requests during a default change. They each finished on their original connection exactly once. The later Partner retained its explicit selection and grading inherited the new one. All 14 text roles, fallback, removal, conflict, restore, Partner restart and local channel thread checks passed. |
| `--settings-only` · `8ad876b90a` with `CHATGPT_RECOVERY_UI_CHECKS=1` | Five widths, 13 captures and 391 visible text checks with zero contrast failures. Drafts, navigation, stopping Chat and synthetic account recovery passed. |
| `--source-only` · `0e954a4446` | Indexed a PDF, recovered a failed index, retrieved cited sources, reopened previews and refused stale content. A 1,500-page synthetic register indexed in 3,633 ms. Pages 3, 750 and 1,498 ranked first in 145, 31 and 30 ms respectively. Voice, search, images and video used local responders. These measurements cover the test corpus only. |

Run these browser flags separately using the [disposable services procedure](#reproduce-on-disposable-services) above with the new API or private packaged API. Shell passed 139 tests and the branding audit examined 92 files. Deployment passed 67 Windows tests and seven Linux filesystem cases. The focused original client and service suite ran 1,292 passes and one skip on each side of the change. The isolated Matrix check below exercised the skipped retry path.

### Optional provider coverage

- Run `python deploy/tests/check_native_rag_pipeline.py` against the pinned local native test image. The original LlamaIndex integration test ran with a disposable catalog, six loopback embedding calls, retrieval through the agent tool and cleanup. No real documents or external embedding account are needed.
- Run `python deploy/tests/check_optional_providers.py .phase0-artifacts/provider-extras20` with the same local test image. Prepopulate a private cache with each [locked wheel](../../deploy/tests/optional-provider-wheels.json) from PyPI under its group directory. Place the [o200k_base tokenizer](https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken) under `encodings/fb374d419588a4632f3f557e76b4b70aebbca790`. Both sides of the mount check the hashes. The runner uses a separate temporary Python path per group, including child processes. It disallows downloads and fails on skips. Matrix retry passed 1 test, LightRAG passed 190 and GraphRAG with PyArrow passed 107 with three warnings.
- These 35 wheels exercise selected imports and operations with dependency resolution disabled inside temporary containers. Production compatibility is still open. Matrix and GraphRAG need different aiofiles versions. PyCryptodome, Tenacity, NLTK and LiteLLM constraints need separate review. No libraries were installed in the app. No external graph service or real Matrix delivery was tested.
- The original TypeScript engine passed 76 tests on Linux with Node 22.23.4, including two symlink fixtures unavailable on Windows. The original agent subset passed 291 tests against the reference source with the client fix and 291 against Camus with the isolated identity expectations in `deploy/native-test-copy.json`. Both TypeScript variants ran. The only expectation changes were the two product names in the disposable test copy. Original tests are preserved.

### Installation and recovery

The personal API is `sha256:ba1f214b5a8805f2c5cd52ca9e576fe6811bb7a2b4e7a28dc56c607841e345ac`. The isolated build used the verified previous API `sha256:b0efe3b6eff780eb75c9ea6aa75c50b5cf50ac1ec176aecfd7583a34b5192d54` and copied only `deeptutor/runtime/agentic/client.py` and `deeptutor/agents/loop/pipeline.py` from the patched Chat source to the same paths under `/app`. The private desktop runtime was regenerated with `deploy/desktop/prepare_runtime.py` and tested as `238eff51`. No public installer changed.

All eight archives in private backup `inflight20-preinstall-a6c5decaf2` passed digest and full-read verification on G. The isolated restore passed upgrade, restart and rollback. Receipt `inflight20-f221c1f8` records replacement of only the Chat API. The other nine services, volumes, saved connection, model settings, conversation identifiers, materials, CoWriter, Partners, Memory, appearance and backgrounds passed preservation checks. All 25 modules were ready. The eight Tutor services, ten task assignments and 21 Classroom slots were readable. Home and the study data model were unchanged.

## Editor conflicts and job recovery · 18 December 2026

All checks below used isolated test data. No additional live calls were made. No production code, account settings or Home behavior changed during this batch.

### Concurrent settings

The browser workflow `--provider-only` (`300b3f2328`) and private packaged equivalent `--packaged-provider-only` (`0cafd65169`) repeated the Partner and Classroom checks above.

- The advanced Chat editor pinned the Reading quiz to another model. A stale shared save returned HTTP 409 and left that choice intact. A newly reviewed shared choice applied. The advanced editor then switched to inheritance. An older shared undo returned 409 and preserved the newer value. Returning the quiz to its original state preserved the rest of the task catalog, active Chat selection and Classroom slots.
- Two shared changes using one initial revision raced for the quiz assignment. Exactly one succeeded. The winner matched the native selection, the other returned 409 and undo restored the original catalog. The corresponding Classroom test still refused a stale save and undo after an edit to another slot.
- This covers shared writers and out-of-date reviews. These tests preceded the conditional write adapter below. They did not cover a direct native writer entering the final read-to-write interval.

### Document recovery and video

`--source-only` (`72202fe12d`) uses the same five personal image pins. [The recovery check](../../deploy/tests/check_index_recovery.py) runs after the original PDF ingestion, failed embedding and retry, repeated citation lookup and 1,500-page ranking checks.

- Rebuild the recovered knowledge base against a real local index and synthetic embeddings. At the final verification boundary, request cancellation through the native handler. A second rebuild and a cancellation using the previous task ID both return 409. Verify the journal reports cancellation. Repeat with a new test worker that exits at the same boundary. A reader reports an interruption. Only that worker exits. The application service stays up.
- After each event, start a separate reader process. The raw file digest, first-ranked result, evidence text and source page match the original PDF. An explicit rebuild in a new worker uses the same source. The journal links the two task IDs, clears the previous cancellation, and reports a usable version. Repeat the fresh-process lookup. This covers explicit recovery, with no automatic resubmission or re-upload.
- A local video responder returns terminal failure, provider cancellation or a running job. The original Chat video adapter propagates failure, respects its poll timeout and accepts local cancellation after three polls. A fresh request returns the expected test bytes. The compiled Classroom video route returns its fixed failure message without including the provider's error body. Retrying reaches the result URL and the original Classroom assignments are restored. Stopping local polling gives no guarantee that a remote provider stops rendering.

### Original Classroom regression

The existing dependency links referenced the old A drive. Used a separate G-drive test copy, pnpm 10.28.0 from the existing cache with `install --frozen-lockfile --offline --ignore-scripts`, and the repository's DSL, geometry, generation and storage TypeScript builds including schema generation. The first copy lacked built packages and the MDX examples. Restored these prerequisites in the test copy and left all original expectations intact.

Vitest 4.1.8 passed 1,015 tests in 67 files with two workers, `envDir: false`, `TEST_LOAD_LOCAL_ENV=0` and an environment without credentials. Select the non-Postgres suites under `tests/server/model-config` and `tests/settings` plus non-sandbox unit filenames containing any of `polled`, `video-manifest`, `workbench-video`, `generate-video`, `interrupt`, `cancel`, `resume`, `abort`, `quota-retry`, `model-fetch-timeout`, `generation-retry`, `sdk-retry-gate`, `retry-boundary`, `recovery`, `media-retry`, `tts-retry` or `tool-timeout`. This is unit evidence for the original logic. Long-running, saved production lessons across a full process restart still need workflow evidence.

## Saved Classroom jobs · 18 December 2026

[Recovery runner](../../deploy/tests/check_classroom_job_recovery.py) and [three-process test](../../deploy/tests/classroom_job_recovery.ts). The test exercises the original generation engine, PostgreSQL run records, worker leases, checkpoints and owner-bound lesson documents. It uses synthetic step responses from the original generation test suite. No live model or existing app database is involved.

1. Process A starts an automatic three-scene lesson. It verifies the first scene in the saved document and its narration checkpoint. A synthetic step remains pending during scene two. The worker exits without finishing the job.
2. Process B reads the saved identifier from the temporary database. It takes over the expired lease with an incremented generation. Only scenes two and three request content. The outline and agents are reused. The completed document contains each expected scene once and in order.
3. Process C checks that a completed job cannot be claimed again and reopens the document. The scene IDs and successful completion state still match.

The three processes each passed their assertions. The seven original database suites also passed 102 tests, including takeover of an already-submitted video job, stale-worker rejection, quota recovery, session events and workspace model settings. These cover the original engine with local step responses. Installed desktop restart during a live model or media request and provider-side billing behavior remain outside this check.

### Reproduce

Use the prebuilt private Classroom copy described above under `.phase0-artifacts`. The copy needs the original generation tests and repository assets with the four built workspace packages. The runner checks the source fixture against the checkout and appends the new test to its helper definitions in a temporary directory. It excludes local environment files and inherited credentials. Run `python deploy/tests/check_classroom_job_recovery.py .phase0-artifacts/classroom-recovery21/app --contracts` to include the original database suites. The runner uses the existing pinned PostgreSQL image with a random password, loopback-only random port and in-memory data. It stops only the test container on exit.

## Conditional saves and service recovery · 18 December 2026

**Reproduction and fix.** The regression in `test_direct_write_between_snapshot_and_commit_wins` changed the embedding selection from the native editor after the gateway had read the catalog. The first run incorrectly reported HTTP 200 and a verified save. It now returns 409 and keeps the editor's choice. For shared defaults, overrides, reset and undo, the gateway sends the hash of the exact reviewed, redacted catalog as `If-Match` to [the installed adapter](../../services/native-engine/catalog_writes.py). The adapter checks current administrator access and compares the catalog under the original service's lock through the native apply operation. The original advanced editor stays usable.

- A missing precondition fails with 422. A stale one fails with 412 before any write. The gateway reports a conflict and never compensates an operation that was refused, even if a different writer just selected the same default. An unavailable adapter fails closed. Ambiguous replies retain the existing readback and recovery path.
- Before removing the last generated Chat default, recheck current Partner primary and backup references and pending model or task drafts. A new reference blocks that reset. Classroom continues using its revisioned slot API.
- This closes the reproduced interval for the supported single-worker settings service. The [native check](../../deploy/tests/check_native_catalog_writes.py) verifies admin enforcement, exclusion of a competing thread and the absence of suspension points in the three pinned handlers. Review those assumptions on every engine update. The later credential check below supersedes the earlier redacted-only comparison. Separate processes and concurrent external file writes remain outside the lock. Camus does not copy provider secrets into review tokens.

### Provider and restart checks

Use the five immutable images with `deploy/tests/check_ui_release.py` as above. Personal inputs use shell `7611226c`, gateway `a726e45f`, Chat API `ba1f214b` with the reviewed bind, Chat web `618ce8eb` and Classroom `2f6a2a4c`. For packaged runs use the exact API from the private `deploy/desktop/prepare_runtime.py` receipt. The final private build used API `31683c3f` and proxy `6bd68570`. Tests use synthetic identities, disposable storage and local responders.

| Check and local evidence | Result |
| --- | --- |
| `--provider-only` · `589016c664` and `--packaged-provider-only` · `5db13c9905` | Both rejected missing and stale write conditions. Simultaneous saves had one winner. A native edit survived stale save and undo. Held Partner and Classroom requests finished on their original connection. The next requests respected saved overrides and inherited defaults across all 14 Classroom text roles. Also exercised removal, explicit backup, local channel delivery, restart and restore. |
| `--source-only` · `35094c6a75` and `--packaged-source-only` · `e3cd7893b0` | Both original uploads, failed embedding and retry, scoped citations, reopen, stale source refusal, first-ranked pages 3, 750 and 1498 in a synthetic 1,500-page edition. After cancellation and worker interruption a new process recovered the original file and page. Synthetic speech, transcription and image rejections on both engines were followed by successful requests. Native search recovered from 503. Video failure and retry passed. |
| `--settings-only` with `CHATGPT_RECOVERY_UI_CHECKS=1` · `ba081136c3`, repeated with final proxy `aa3bf69e4d` | Scoped writes, native readback, both drafts, Settings guard, navigation, reconnect and interrupted chat recovery using isolated credentials. |
| `check_continuous_proxy.py` with `CAMUS_CONTINUOUS_FRONTEND=1` and `compose.proxy-smoke.yaml` | Both addresses retain authorization, success, 400, 413, 429, 502 and unrelated 500 responses. Also verified byte ranges, downloads, streaming, WebSockets, bounded read retries and a single received POST. |
| `check_classroom_job_recovery.py .phase0-artifacts/classroom-recovery21/app --contracts` | Saved lesson start, resume and reopen in three processes plus 102 original database cases. |
| Native scripts under `deploy/tests` | `check_native_provider_errors.py`, `check_native_task_inheritance.py`, `check_native_turn_clients.py`, `check_native_catalog_writes.py` and `check_native_rag_pipeline.py` passed. The original local retrieval test made six synthetic embedding calls. |

**Voice failures.** The first rejection test failed because the browser could receive private provider text even after the settings were restored. The [edge configuration](../../deploy/Caddyfile) handles HTTP 500 for authenticated Classroom speech and transcription POSTs only. It returns the existing JSON error code and a recovery instruction. Both ordinary and trailing-slash paths were checked. This covers the Camus browser response boundary. It makes no claim about private upstream logs or standalone servers. The active proxy used the reviewed configuration after an idle restart.

### Optional provider requirements

Run `python -B deploy/tests/report_provider_requirements.py .phase0-artifacts/provider-extras20` with the existing native test environment and private fixture cache. It reads the pinned API image metadata with networking disabled, verifies the files, wheel tags and Python version, then checks required packages, environment markers, requested extras and reverse dependencies. It reports unmet requirements without installing or resolving anything. The base image had 303 distributions and zero detected gaps. The original offline SDK checks again passed 1 Matrix, 190 LightRAG and 107 GraphRAG tests.

- Matrix needs PyCryptodome compatible with 3.10. The installed version is 4.7.0. The isolated fixture uses 3.23.0.
- LightRAG's Google client requires Tenacity below 9.2.0. The installed version is 9.2.1. The isolated fixture uses 9.1.4.
- The two isolated replacements each cleared the declared requirements in their own test set. Replacing a shared runtime dependency requires a separate compatibility decision. Neither was changed.
- The GraphRAG subset has 14 unmet requirement edges, including nine distinct missing packages and two version mismatches (NLTK and LiteLLM). The Matrix and GraphRAG fixtures also pin different aiofiles versions. Keep these profiles isolated. Passing adapter tests does not establish a complete, installable dependency set.

**Preservation.** Private G backup `review23-preinstall-78819be1a2` includes eight clean-shutdown volume archives with complete reads and hashes. The isolated restored copy retained identity, workbenches, materials, notebooks, settings, appearance, conversations and all 25 packages through upgrade, restart and rollback of the gateway and Chat adapter. Only the gateway container was replaced on the personal stack. After the later proxy restart, all ten IDs, volumes, both native catalogs, desktop revision, selected model and conversation IDs matched. Verified adapter and gateway file hashes and all three write routes without a personal model call. No public binary, provider dependency or upstream source tree changed.

## Credential changes and active services · 18 December 2026

**Save conflict.** The regression changed just an API key in the native editor between review and save. Both public catalogs were identical. The old adapter accepted the obsolete write with HTTP 200. The [native check](../../deploy/tests/check_native_catalog_writes.py) now requires 412, translated to a reviewable conflict in Settings. The newer credential stays in place. A fresh choice succeeds.

- Only the authenticated administrator review receives an opaque revision. The adapter signs the complete native catalog with a domain-separated HMAC using the existing installation secret. With no installation secret, restarting the worker expires the review. The normal redacted catalog, stored schema and original editors stay unchanged.
- The [adapter](../../services/native-engine/catalog_writes.py) recomputes the reviewed fingerprint under the same lock as the native write. This covers catalog fields hidden by redaction, including credentials. It does not serialize independent workers, manual file changes during commit or changes outside the catalog.
- Undo to an empty Chat default removes a generated profile. Camus verifies that its credential still matches the managed bridge before changing Classroom and again under lock at removal. A missing or replaced credential blocks removal. No raw key enters the review or browser. Partner references and pending edits still block unsafe removal.
- Classroom already revisions its native store. The [browser checks](../../apps/shell/scripts/check-provider-lifecycle.cjs) rotate a key in each original editor API, reject a stale Classroom role and stale Chat default, task and undo, then verify readback. The scenarios ran with disposable settings on the personal profile (`a95dd5b9bc`) and private packaged profile (`7501a71ce6`).

**Running jobs.** The following use local synthetic providers and the existing native clients. No personal provider connection or paid request is used.

| Reproduction | Observations |
| --- | --- |
| `python -B deploy/tests/check_media_switch.py` | With networking disabled and temporary data, speech, transcription, image, video and cited web search blocked simultaneously at their first endpoints. Five guarded default changes committed before release. All jobs finished there, including the original video poll and download. A second round reached the new endpoints once each. |
| `python -B deploy/tests/check_classroom_job_recovery.py .phase0-artifacts/classroom-recovery21/app --contracts` | The [Classroom search tool](../../deploy/tests/classroom_search_switch.ts) retained its endpoint and citation across a saved search change. The next request used the replacement. Temporary PostgreSQL also passed three-process lesson resume, reopen and 102 database cases. |
| `CAMUS_MEDIA_SWITCH=1` with `check_ui_release.py` and the five pinned images as above | Two isolated browser clients shared one synthetic workspace so the Settings connection remained available while all four media handlers waited. One revisioned write changed all four slots. Every original request finished on its original provider. Follow-up requests used the replacement exactly once. Original assignments were restored. This tests concurrent clients. A single browser connection pool previously stalled when saturated with four held jobs and event streams. |

**Diagnostics.** Before the correction, the packaged run `2ee295bdf4` found synthetic generation, render and transcription error text in Classroom service output. The browser already withheld it. The [Classroom adapter](../../apps/shell/continuous/classroom-diagnostics.mjs) now replaces warning and error arguments for the covered provider tags before the native logger formats them. It keeps operation, level, timestamp and bounded status, timeout or cancellation details. The original exceptions reach the same native handlers. This does not cover every logger, log level or third-party SDK.

**Final image checks.** The private Classroom build used the pinned base images without installing dependencies. The [context builder](../../apps/shell/scripts/prepare-classroom-identity.cjs) verifies the original logger hash. The [runtime step](../../deploy/Dockerfile.classroom-identity) excludes the exact inherited middleware chunk only if absent from the new manifest and unchanged from the base. The shell's single-action lookup was refreshed from the compiled Classroom manifest after checking the original filename and export. The shell runtime configuration and all prior layers were identical. The gateway receives the same action ID. Production and test inputs must stay paired. A mismatch fails before launching the combined fixture.

- Shell `635072d0`, Classroom `1d62ae9d`, gateway `6c37e887`, Chat web `618ce8eb`. Chat API `ba1f214b` with the reviewed adapter or `4d597efe` with the embedded adapter in the private package.
- Personal `--source-only` · `e65d0d3c1e` and private `--packaged-source-only` · `70a435e8db`, both with `CAMUS_MEDIA_SWITCH=1`. No test key or private provider error marker appeared in gateway, Chat, Classroom or proxy logs. Both verified the active media switches, native retries, file recovery after cancellation and interruption, stored citations and top-ranked pages 3, 750 and 1498 in a 1500-page fixture.
- Same-tab contention · `CAMUS_MEDIA_SWITCH=queued` with `--source-only` · `f15148e554`. When the same browser tab issued all four requests and the save, deliberately withholding every response exhausted the test deadline. The new check issues the save, lets transcription complete, then verifies the committed selection before releasing the three remaining operations. Every result used the correct provider. Treat a queued save as pending until confirmed. The independent-client test still requires all four jobs to remain active across the write. The [later simultaneous save check](#native-deployment-and-simultaneous-saves--18-december-2026) supersedes this limitation for the tested four-job scenario.
- Personal `--provider-only` · `0edcba1a0b` and private `--packaged-provider-only` · `9f3e89fa80`. Both ran 15 provider scenarios, including credential-only edits. They also called the paired native action with a missing synthetic ID and verified its original response. No user session was targeted.
- `--settings-only` with `CHATGPT_RECOVERY_UI_CHECKS=1` · `195015e3ae`. Reconnect was tested with a disconnected fixture. Scope, cancel, save, undo and readback passed in both engines, along with two drafts, Back/Forward, interrupted chat, keyboard retry and 42 captures including contrast backgrounds. No real ChatGPT request was made.
- Native service suite · 1111 passed and 26 subtests passed after initializing the disposable data directory with the native setup routine. Shell · 140 passed. Gateway · 295 tests with three Windows skips and two Linux skips, plus separate Node identity checks and 44 Linux contracts. Deployment · 77 tests with seven platform skips.
- `check_optional_providers.py .phase0-artifacts/provider-extras20` verifies every fixture wheel's resolved version and path, selected module imports and an independent interpreter's original package inventory before and after the suite. Matrix 1, LightRAG 190 and GraphRAG 107 passed. The declared runtime conflicts above still apply. No shared package was installed, replaced or enabled.

**Preservation.** Before replacing services, the local app passed the idle checks. All eight clean-shutdown archives in `review24-preinstall-06f5b99ab4` on G passed full reads and hashes. An offline clone passed coordinated upgrade, restart and rollback of the exact paired images and Chat adapter, with workbench, notebook, material, appearance, identity, conversation and package comparisons. The clone was removed. The local update replaced only the gateway, shell and Classroom containers. The original API image loads the first-party Chat adapter from its existing mount. Readback verified the installation hashes, protected review, original redacted catalog, model choices, account metadata, all workspace conversation IDs, desktop settings, 25 packages, volume inventory and seven untargeted container IDs. No public binaries changed.

## Embedding changes and provider coverage · 18 December 2026

**What happens to saved documents.** The default embedding selection applies to a new index. An existing Knowledge base keeps its published vector space until an explicit rebuild succeeds. A key change at the same endpoint keeps that space usable. Changing the endpoint can change what its vectors mean, even if the model name and dimensions match. Restore the original address or explicitly reindex with the intended provider. Do not silently send a failed lookup to the global default.

**Reproduction.** Run `python -B deploy/tests/check_embedding_switch.py`, then repeat with `--packaged` using the existing private runtime receipt. The [runner](../../deploy/tests/check_embedding_switch.py) uses the personal Chat API image `ba1f214b` with its read-only adapter or the packaged image `4d597efe`. Each uses an isolated network namespace, disposable storage, a generated two-page PDF, native Knowledge background jobs, real Settings saves and the original LlamaIndex and RAG paths. Local responders invert two vector axes while advertising the same model name and dimensions. Each cited hit must match the file, source hash, page index, text and distinct reference value. These tests establish routing and publication behavior. They do not measure semantic ranking quality.

Both profiles passed ten scenarios each, exit 0.

- Changing the default while an import waited for its first response preserved the original binding. A second index used the replacement. An active search and concurrent searches returned the right pages for their respective indexes.
- A rebuild with an explicit target survived another default change. A key change during retrieval kept the binding and both pages readable in a fresh process.
- A 401 during replacement preserved the published index in the running process and a fresh reader. A live search finished on its original connection after an endpoint edit. Subsequent lookup refused the incompatible endpoint before making any embedding call. Restoring the endpoint recovered access. Retrying the rejected rebuild published the expected index.
- Revoking the old key immediately exposed a second call in the same rebuild. The runner now distinguishes this case from an ordinary rotation. Revocation caused a failed or partial job with the old index still readable. An explicit retry succeeded using the replacement key. With overlapping keys the active rebuild finished, then a fresh reader used only the new key.
- Rebuilding against a local Ollama-compatible endpoint sent no authorization header. A second index still used its original provider.

**Provider and deployment checks.** All rows below used synthetic identities or documents. The runs used no personal model calls, real service credentials or external channel deliveries. They made no change to the installed application, upstream trees or dependency versions.

| Reproduce | Observed result, exit 0 |
| --- | --- |
| `python -B deploy/tests/check_provider_variants.py` | [Offline runner](../../deploy/tests/check_provider_variants.py) on pinned native test images `a6ca471c` and `620943a0`. Chat passed 1,393 client and CLI tests, 853 Knowledge and parser tests and 723 Partner and channel tests. Two expected OS skips. Classroom passed 2,740 tests across 212 files, including provider selection, errors, media, retrieval and search. No skips. |
| Separate host cases | In a private copy run `python -B -m pytest -q -p no:cacheprovider tests/services/llm/test_codebuddy_provider.py::test_fetch_codebuddy_models_finds_a_shim_under_a_path_with_spaces` on Windows. The synthetic command shim passed. With Git's GNU grep available in the private Classroom workspace run `node node_modules/vitest/vitest.mjs run --maxWorkers=1 --testTimeout=60000 tests/media/media-placeholder-lease-guard.test.ts`. All 30 checks passed. The Darwin-only MinerU process check remains open. |
| `python -B -m unittest discover -s services/gateway/tests` with the gateway and Python contracts on the import path | 294 passed on Windows, three skipped. Both signed host tests passed separately with the pinned Node workspace and matching verifier. The Linux gateway ran all 17 connection tests and the skipped symlink check. All 297 cases covered across runs. [Relay tests](../../services/gateway/tests/test_connections.py) verify shared handles, OpenRouter key rotation, refusal to carry a saved key to a local endpoint, explicit credential removal, uninterrupted streams and the next request for both engines. HTTP transport was simulated. |
| `check_ui_release.py --provider-only` and `--packaged-provider-only` with the five images above | Disposable browser runs `da57695982` and `0ea5c1dd97`. Saved Partners, local channel delivery, Classroom grading, 14 text roles, key changes, concurrent saves, explicit pins, undo and rejection recovery passed. Pre-existing container IDs and volume names were preserved. |
| `python -B -m unittest discover -s deploy/tests` | 70 passed on Windows, seven Linux-only skips. All 15 render boundary cases passed on Linux, covering those seven. |

The initial parser fixture needed executable scratch for a disposable binary. Only that offline suite gets it. Classroom validation needs the original example and README files and a hostname lookup. The runner supplies read-only files and a static test-only mapping with networking disabled. Endpoint checks are unchanged. The separate PostgreSQL repeat stopped before database creation at the 17 GiB free-space guard. The previous 102 database cases remain earlier evidence. Do not count this attempt as a rerun.

## Native deployment and simultaneous saves · 18 December 2026

**Standalone first.** These are separate acceptance boundaries. The native source trees and installed provider data stayed unchanged. Test homes, logs, project copies and backups used G:. The checks reused local dependencies and images on the PC.

| Reproduce | Observed result, exit 0 |
| --- | --- |
| [Deployment profiles](../../deploy/tests/check_native_profiles.py) with `python -B deploy/tests/check_native_profiles.py` | Compose resolved Chat source, development and registry, Classroom main, opt-in video export and loopback database development. Original defaults, service membership and ports checked on isolated copies. Configuration only. No registry pull, live export or operator deployment. |
| [Native CLI and Web](../../deploy/tests/check_native_packaged_web.py) with `--expected-modules 25` inside the offline personal and packaged API images | `ba1f214b` and `4d597efe` each discovered 25 modules. Two detached start/stop cycles per profile served the real frontend, API, proxy and static assets. Runtime cache reused, package unchanged and ports released. Linux containers on Windows. |
| Native Chat `pytest -q tests/cli tests/app tests/runtime tests/modules` on `a6ca471c` | 624 passed and 33 skipped initially. Reran Redis integration, stress and both engine suites with the original built TypeScript engine and temporary Redis on isolated container loopback. 31 passed including 1,000 turns across four workers and 200 sessions. Detached console launcher passed separately on Windows. Terminal IUTF8 case still platform conditional. |
| Desktop `node --test apps/desktop/test/*.test.mjs` in the original Chat tree and [macOS CI](https://github.com/hyvvs/camus-station/actions/runs/50310951535) at `17b60cf` | Windows passed 23 and skipped three. macOS passed all 26 and all 16 parser lifecycle tests including Darwin process cleanup. Signing fixtures do not establish notarization of a new release. |
| Classroom `vitest run --maxWorkers=2 --testTimeout=30000` per SDK in a private copy with built renderer and original fonts, snapshots, XML, PPTX and configuration fixtures | DSL 291, geometry 73, generation 341, importer 281, renderer 190, editor 634 and storage 1,256 passed. Restoring missing original fixtures in the copy resolved initial renderer and configuration failures. Root `tests/packages tests/standalone-player tests/config tests/runtime` passed 332 across 26 files. |
| Storage `*.pg.test.ts` with `STORAGE_PG_CONTRACT_REQUIRED=1`, private `PG_CONTRACT_URL`, one worker and 60 s timeout | 276 more passed across seven files on temporary PostgreSQL `721873c3`, loopback with capped RAM storage. SDK total 3,342. Seven conditional skips remain in the base run. Four tests require real concurrency and ran on PostgreSQL. Three need an S3-compatible service. This does not replace the separate job recovery suite with its 17 GiB guard. |

**Simultaneous requests.** In disposable Chromium run `bf7afc7150`, four held media requests plus the board and calendar feeds occupied all six HTTP/1.1 connections. A second browser still read revision 3 after three seconds. The queued PUT completed only after releasing a job. The previous regression had released transcription before confirming persistence.

The continuous shell now [reserves a connection](../../apps/shell/lib/settings-connection.mjs) when a local Settings request has waited 250 ms with media active. Only an open calendar feed yields. It reconnects after 250 ms with the same credentials mode and subscribers. On connection the native calendar sends its latest revision. No media cancellation, second write, provider reassignment or board disconnect. HTTP/2 and HTTP/3 skip this behavior. Standalone pages are unchanged.

- `node --test tests/*.test.mjs` in `apps/shell` passed 144 including fast saves, unrelated origins, reconnect, event forwarding and teardown.
- With candidate shell `28f3ba2467d9`, `CAMUS_MEDIA_SWITCH=queued` and the corresponding five image pins, run `deploy/tests/check_ui_release.py` separately with `--source-only` and `--packaged-source-only`. Runs `8bacfdd8d7` and `cfa17e7cfd` confirmed same-tab saves in 330 and 324 ms respectively while speech, transcription, image and video requests remained held. The [browser check](../../apps/shell/scripts/check-classroom-services.cjs) compares the saved revision and slots from a peer, releases the jobs, checks old and next selections and restores the fixture. The packaged run also observed a later peer calendar change through the original reminder listener. These timings describe those runs only.
- Both browser profiles repeated document indexing, scoped retrieval, citations, obsolete source refusal, interruption and recovery with synthetic providers. No personal model usage or external delivery.
- Repeated the full source tests with a competing stale edit. Personal `dc09e0c0a8` (324 ms) and packaged `4b12934357` (331 ms) each refused the stale write with 409 before releasing any job. Both verified the saved revision and slots, reminder refresh from the peer, original jobs completing once and the next jobs following the new assignments. The gateway, Chat, Classroom and proxy diagnostic scans found zero test key matches.

**Providers and recovery.** Candidate Chromium Settings run `b8c89efad3` passed writes, cancel, undo, focus, contrast and interruption at five widths. Personal `--provider-only` run `3eb5ca421f` and packaged `--packaged-provider-only` run `50c1a25cb5` passed concurrent edits, all 14 Classroom text roles, inherited versus pinned choices, stale undo, removed model refusal, credential rotation and same-thread channel delivery in a closed fixture. Browser runs exited 0 and verified pre-existing volume names and container IDs after cleanup.

Run these scripts under `deploy/tests` from the repository root with the project Python environment and local test images. All exited 0.

- `check_media_switch.py` verified five Chat operations through native services. Original providers completed speech, transcription, image, video including polling and download, and cited search. The next requests used the saved providers once each.
- `check_native_turn_clients.py` verified simultaneous turns, cancellation, eviction, failure and shutdown released the native clients.
- `check_native_provider_errors.py` exercised 12 rejected HTTP statuses plus connect failure and timeout for each of ChatGPT, API, OpenRouter and local connections on both routes (112 synthetic results). Error bodies passed through the original native SDK and agent classifier. Disconnect stayed permanent and rate limits and service interruptions stayed retryable. The private fixture detail was absent from returned errors and checked diagnostic tags.
- `check_optional_providers.py` and `report_provider_requirements.py` with the private `provider-extras20` fixture cache confirmed 1 Matrix, 190 LightRAG and 107 GraphRAG passes. The 303-package base still has zero declared gaps. The [incompatible optional versions](#optional-provider-requirements) remain isolated. No installed dependencies changed.

**Installed and reversible.** The previous bootstrap was rebuilt byte-for-byte before changing it. The network-disabled incremental shell build replaced the bootstrap source and both served copies while preserving the original Next build. The stateless shell changed from `635072d0ace4` to `28f3ba2467d9`. Local backup `shell26-73991adbe5` contains the previous pin and script with both image overrides. Revert the web shell alone with the previous override using `up -d --no-deps --no-build --pull never shell` on the owner project and restore the corresponding pin. Never recreate the data services for this change. HTTP 200 and script SHA-256 `ddeba0e66a9eecaaf36b084eb2627e1a044f69a551ab485ad38d240992772536` matched. All ten services running. Nine other container IDs and the complete volume name set matched. Existing tabs load the change on reload.

## Isolated providers, storage and deployment · 18 December 2026

**Scope.** The private workspaces used G:. The test harness created synthetic connections and random local identities. It did not use learner data, personal provider keys, paid model requests or external channel delivery. No change to either upstream tree. The following commands ran from the repository root with the existing test interpreter. The final runs exited 0.

### Optional dependency compatibility

Use the [private cache layout](#optional-provider-coverage), including the 31 additional [locked wheels](../../deploy/tests/optional-provider-wheels.json) under `graph-runtime/`. Verify the original notices as recorded in the [license ledger](../../THIRD_PARTY_LICENSES.md#isolated-provider-tests-18-december-2026). Run `python -B deploy/tests/report_provider_requirements.py .phase0-artifacts/provider-extras20 --complete` and repeat with `--packaged`. Both personal API `ba1f214b` and packaged API `4d597efe` have 303 base packages and zero baseline gaps. All three isolated sets have zero remaining declared requirements on both bases. The opt-in report fails if a base or isolated set has gaps. The original, smaller diagnostic remains available without the flag.

| Separate process | Additional inputs | Compatibility and execution |
| --- | ---: | --- |
| Matrix | 7 wheels | PyCryptodome 3.23.0 in place of 4.7.0 in the worker. aiofiles 24.1.0. Original retry test passed. |
| LightRAG | 13 wheels and tokenizer | Tenacity 9.1.4 in place of 9.2.1 in the worker. The original Google client constraint holds. All 190 tests passed. |
| GraphRAG | 46 wheels | aiofiles 25.1.0, NLTK 3.9.4 and LiteLLM 1.100.1. The latter requires OpenAI below 3. The installed Agents SDK requires OpenAI 3. The isolated combination uses openai 2.54.0, openai-agents 0.20.0 and websockets 16.1.1. All 107 tests passed. |

Run `python -B deploy/tests/check_optional_providers.py .phase0-artifacts/provider-extras20 --complete --profile NAME` for `matrix`, `light` and `graph`. In the original test image `a6ca471c` the base matches the API distribution metadata plus three test packages. The worker verifies every artifact and version, runs `pip check`, exercises original tests, rejects skips and compares the original interpreter inventory after completion. For the larger graph set both pip staging and destination use the same capped RAM disk. This fixed the initial 448 MiB temporary directory overflow. Real GraphRAG LanceDB created a local index, reopened it, ranked all three supplied vectors correctly and removed one record. This measures storage behavior using deterministic vectors. Semantic quality and a complete live graph build remain separate.

Matrix and GraphRAG require incompatible aiofiles versions. Never combine these directories or insert them into the shared gateway or agent environment. These are isolated compatibility tests. Enabling a production process still requires an explicit runtime boundary, independent lifecycle and errors, a check of the actual configured service, and the applicable dependency review. Keep existing engines and defaults available.

### Service and storage execution

- `python -B deploy/tests/check_classroom_job_recovery.py .phase0-artifacts/classroom-recovery21/app --contracts --storage --ram-only` passed four process and search checks, 102 original database contracts and all 276 PostgreSQL SDK tests. The saved lesson survived relaunch, resume and reopen. The original 17 GiB guard remains on normal runs. The new mode requires off-system-drive scratch on Windows and at least 15 GiB free on C:. The database uses a read-only container, a 640 MiB temporary data directory, no swap, no persistent logs and a 1 GiB memory cap. Its random loopback port and instance are removed on exit.
- `python -B deploy/tests/check_classroom_s3.py .phase0-artifacts/metadata27/weed-4.58-linux` passed the three original SDK contracts in the pinned Classroom test image `620943a0`. The unmodified server and the real AWS SDK ran as a non-root user on container-only loopback with networking disabled. No external bucket, host port, credentials file or persistent data mount. Hashes of the storage source and tests matched. The bucket was empty before and after round trip, idempotent replacement, missing reads and repeated deletion. All seven previously conditional base storage cases now have execution evidence across PostgreSQL and S3. Hosted vendor-specific policies remain untested.

### Fresh deployments and recovery

- `python -B deploy/tests/check_native_profiles.py --registry` checked six Compose variants and the official `ghcr.io/hkuds/deeptutor:1.7.4` index `sha256:368dac975e38956f46fe26e5e594a4420e43ca676293f0e9f347232742c18947`. Both amd64 and arm64 manifests matched their digests. The upstream release workflow strips the leading v. Its floating latest tag was different. No layer downloads, image execution or changes to the pinned Camus release followed from the manifest check.
- `python -B deploy/desktop/check_fresh_runtime.py --candidate windows` and the same command with `macos` assemble fresh recipes without replacing installer receipts. Runs `42d476e85a` and `1e7b3652e9` passed 12 checks each. Both ran on Windows Docker using the respective shell.localhost and localhost origins. All ten pinned services started without checkout mounts, with all 25 Chat modules available. A synthetic assignment preview made no writes. Missing local model discovery blocked activation and left both engines unchanged. Starting a temporary loopback model catalogue allowed the same reviewed choice to apply. A full restart retained the original session, chosen model, eight Chat services, 21 Classroom roles, volume mappings and marker bytes. Undo restored both original sets of choices. The first test draft had reused a pre-session token. The check now refreshes it through the normal authenticated form endpoint. The strict origin rejection remains in place.
- An unavailable model list previously led to generic instructions to check native controls. The candidate message directs the user to the provider and model access in Connections & models. The same 12 checks on each platform with `--gateway sha256:7b8ade47ca58de15e2a62195f44b467c225ce0d62a3cf0bc85c8d02cf71d5fc7` passed in `7d0ac7e70a` and `792b8ebdb0`. The offline build changed only `/gateway/native_settings.py` over `6c37e887`. The personal gateway and installer pointers were left unchanged. Both setup tests confirmed cleanup and unchanged owner inventory. Real OS installation, registry deployment and operator upgrades remain separate.
- `python -B -m unittest discover -s services/gateway/tests` with the gateway and Python contracts on the import path ran 297 on Windows with three skips. Two original identity cases passed with the pinned Node workspace, the original symlink case passed on Linux alongside 21 model-setting tests. `python -B -m unittest discover -s deploy/tests` ran 79 tests with seven Windows skips. The 15 Linux render contracts covered these skips.

### Personal gateway rollout · 18 December 2026

The private pre-change source backup is `source-2026-12-18-8ddee7f8e`. After moving 70 old pip download pairs (801,938,522 bytes) to a private cache backup on G and rechecking all 140 SHA-256 digests, C had 17.39 GiB free. No Docker pruning or volume removal was needed.

The idle check covered chat turns, generation and Memory. Verified the new image differs by one layer and the installed module matches the reviewed source. Retained both images and rollback pins. Stopped the gateway alone and fully read the offline state archive under `gateway28-f9ab6adfcd` on G. Replaced that service with `--no-deps --no-build --pull never`. Committed the local pin only after both health and Home served, the actual environment matched and the original nine other container IDs and complete volume set survived. All commands completed successfully.

Using the normal local workspace flow, compared masked account settings, both native configurations, desktop preferences, materials and saved conversation IDs before and after. The 8 and 21 service rows, 18 and 21 routing rows and 25 ready modules remained available without model calls. This changes recovery guidance only. The public installer receipt stays separate.

### Private optional providers · 18 December 2026

**Scope.** The private API candidate uses the production Partner manager and Knowledge pipelines. The standard owner image, desktop installer, stored accounts, workspace data and enabled channel choices stay unchanged. These SDKs are opt-in. The test identities and files existed only on the isolated stack. All model responses came from a loopback fixture. No external accounts were used.

**Build and reproduce.** Use the [reviewed cache](#optional-provider-coverage) and the [complete dependencies](#isolated-providers-storage-and-deployment--18-december-2026). Keep notices and the publisher sources with the private cache. The build uses the pinned local API, copies only locked wheels and tokenizer data into the SDK context, checks hashes before and during the build, disables network resolution, then runs pip check and import checks independently. The final image uses the original unprivileged user. To avoid a second copy of the large SDK layer, a trusted, already-built SDK digest can replace `--cache PATH` with `--reuse-sdk sha256:…`. Verification checks base layers, user, selected profile manifests and installer hash. Use only a locally built digest you trust.

```powershell
python -B deploy/build_provider_runtime.py --cache .phase0-artifacts/provider-extras20 --profile matrix --profile light --profile graph
# Set $api to the full Private API digest printed by the build.
python -B deploy/tests/check_provider_runtime.py $api
python -B deploy/desktop/check_fresh_runtime.py --candidate windows --providers $api
python -B deploy/desktop/check_fresh_runtime.py --candidate macos --providers $api
python -B deploy/desktop/generate_recipe.py --platform windows --providers $api
```

The full operation suite expects all three profiles. A subset can be built by repeating only the desired `--profile` arguments. The deployment checks follow the selected subset. The private recipe command writes a separate folder. Retain the previous image and recipe. To revert, use the previous recipe and unchanged volume mappings. First stop any channel or indexing work and verify the data backup. Never discard an index or switch a knowledge base to another engine automatically.

**Runtime.** The API loads the first-party adapters from the private image. Neither the global interpreter nor the agent's Python environment receives a conflicting SDK. Each Matrix Partner has a separate channel process. Each graph operation has its own process. Bounded JSON pipes carry configuration and results, with no listener, shell command interpolation or pickle. Child processes use the same local filesystem authority as the API. Dependency isolation does not create a security sandbox. The existing per-user and per-Partner checks, API guards, data directories, index formats and provider permissions still apply.

- Matrix uses the original SDK channel, allow lists, Partner paths, media, transcription, reply threading, formatting and native manager retry logic. The schema check compares every field, including secret fields, with the original class. The loopback server exercised an allowed inbound message, a denied sender, one failed outbound attempt followed by one accepted threaded message, graceful stop, restart and unexpected process exit followed by recovery. No channel was enabled in the owner app. Live homeserver policy, attachments, sync recovery across server disconnects and the separate encrypted-room prerequisites need their own checks.
- LightRAG keeps publication, write ownership and binding validation in the native API. The child receives the accepted indexing snapshot, owner, role limits and embedding configuration. Progress returns through the existing callback. The native Knowledge service indexed a text file and recorded its receipt. A held embedding request was cancelled and the next lookup returned the saved passage with a source.
- GraphRAG uses the native settings snapshot, structured model probe, Parquet receipts, LanceDB storage and source mapping. The real Knowledge service indexed the synthetic file. A wrong-size embedding response during append raised the original typed dimension error. Reopening and querying returned the original passage without changing the saved embedding selection. The fixture implements streaming and non-streaming model calls. Semantic accuracy, long-book quality, other query modes and live model limits remain separate.
- SDK `1a4e664dad61` and API `031d5ec41d0a` were exercised locally. The API test used no host source mounts. The full isolated deployments used `--gateway sha256:7b8ade47ca58de15e2a62195f44b467c225ce0d62a3cf0bc85c8d02cf71d5fc7` as well. Windows profile `0421ba3587` and Mac profile `d7cd0431e1` each passed 14 checks on Docker Desktop for Windows, including provider discovery over authenticated native routes before and after restart, Matrix off by default, both graph preflights reporting installed packages, shared model selection and Undo. Both retained the existing owner inventory. The separate Windows recipe `904b350d00` had ten pinned services and zero checkout mounts.
- Deployment unit suite ran 85 tests on Windows with seven OS-specific skips. All 15 render contracts passed on Linux including those seven. The RAM-only PostgreSQL run passed four Classroom job operations, 102 contracts and 276 storage cases. The offline S3 emulator passed three contracts and the test bucket was empty at cleanup. All six native deployment profiles resolved. Provider diagnostics passed 14 cases for each connection kind and both routes. The Linux Python 3.11.18 build lacks IUTF8.
- `python -B deploy/tests/check_provider_variants.py` reran 1,393 Chat client, 853 Knowledge, 723 Partner and 2,740 Classroom tests successfully. The Windows command shim and Darwin process lifecycle cases were skipped on Linux. See the [earlier host evidence](#provider-and-restart-checks) and [macOS run](https://github.com/hyvvs/camus-station/actions/runs/50310951535). The six profiles, provider errors, deployments, recovery, storage, and final isolated operation checks exited 0.
- During staging the private backup on G received 4,064 old npm cache groups and 70 Electron and NuGet downloads, verified before removing their C copies. Together with the earlier pip move these freed 2,308,077,449 bytes of cached downloads in total. The SDK build and other disk activity used some of the freed space. No installed tools, images, volumes or rollback tags were removed.

**Rollback and reactivation.** Rerunning the same candidate commands with the extended test gave 18 passes each on Windows profile `a6a5d68891` and Mac profile `a889beed94`. After startup and restart, the check replaces just the optional API with the standard packaged image and command, verifies the original discovery results, then re-enables the private image. Both changes use the same synthetic workspace, no pulls and no dependency restarts. Saved service choices, session, volume mappings, marker bytes and nine other container IDs persisted through both changes. Undo then restored the initial native selections. An independent SHA-256 pass verified all 6,705 archived cache files. The rehearsal used synthetic volumes. No owner data was copied into either optional deployment.

## Restored installation and provider upgrades · 18 December 2026

**Restored state.** On Windows Docker Desktop the [restore check](../../deploy/desktop/check_restored_providers.py) used a consistent 18 December cold backup on G and the private production image from [the previous check](#private-optional-providers--18-december-2026). Only use this with the trusted operator's backup and local Docker Desktop. The standard packaged API starts first. No login, outgoing model request, message delivery or public ports are required. The clone opens its own local workspace session at each checkpoint. The independent synthetic upgrade test below keeps one session throughout.

```powershell
$providerImage = 'sha256:031d5ec41d0a216f10ba414ca33ac6582833781b2473a9009c02f8abb7f05a8f'
python -B deploy/desktop/check_restored_providers.py --backup $verifiedColdBackupFolder --providers $providerImage
python -B deploy/tests/check_provider_runtime.py $providerImage
python -B deploy/desktop/check_fresh_runtime.py --candidate windows --providers $providerImage --upgrade
python -B deploy/desktop/check_fresh_runtime.py --candidate macos --providers $providerImage --upgrade
```

- The restore rejects incomplete snapshots, unknown mounts and network reuse. All eight archive digests, member counts and restored file bytes matched. Eight temporary filesystems were held open while switching images. The ten services had only internal networks. The service logs were disabled. Nothing was mounted from the running deployment.
- Baseline, optional activation, restart, return to standard and reactivation all passed. All 25 modules remained ready. Both transports worked and reported 8 Chat and 21 Classroom rows without sending model requests. Matrix discovery and both graph package preflights tracked the image. No partner had Matrix enabled.
- All 12 comparisons matched at every checkpoint. They cover both settings views, learning model, stage list, conversation IDs, desktop appearance and backgrounds, notebooks, materials, documents, Partners, groups and memory. This verifies the listed views. It does not imply a full post-start database byte comparison. All temporary services, networks and volumes were removed and the ten owner container IDs, images and mounts matched.
- A concurrent protocol test initially inherited the owner project label from the API image and polluted a container count. The fixture now sets its own label. The repeat passed including the owner inventory. Eight [host-only tests](../../deploy/tests/test_restored_providers.py) cover valid and invalid archives and unsafe restore targets. The execution contract workflow runs these on each push and pull request.

**Operator update.** Both [fresh installation](../../deploy/desktop/check_fresh_runtime.py) profiles passed 22 checks on the Windows Docker host, with synthetic selections on shell.localhost (`4a963bd7fe`) and localhost (`7f3d975c71`). In addition to replacing only the API and restoring it, the test rolled back the shell, gateway and Classroom to the three earlier image IDs from the cold manifest with the standard packaged API. It then upgraded all four again. The six other container IDs, existing session, native storage marker, mapped volumes and original provider assignment survived each transition. Undo restored both original sets of selections. This is a private Compose update. Desktop update delivery is separate.

**Provider operations.** The protocol fixture used the production optional API with networking disabled, temporary data and synthetic content. The Matrix client recovered a dropped poll using the original cursor, saved one permitted image in the Partner directory, rejected an oversized declaration before download and rejected a second oversized body after download. A threaded image reply retained both reference IDs. Duplicate local paths produced one upload and an oversized file produced a warning. A separate rejected text send retried once. No external room or model was used.

All nine retrieval modes returned a result with a source containing Oran from the synthetic passage. LightRAG used naive, local, global, hybrid and mix. GraphRAG used basic, local, global and DRIFT. The first DRIFT attempt exposed a fixture error. The primer and follow-up require different response shapes. The fixture now supplies the requested shape and the real client validation is intact. The saved embedding selection survived every query. Wrong-dimension append rejection, cancellation and reopening passed. This checks execution and source propagation with a synthetic model. It does not evaluate factual or teaching quality.

**Active operations.** Repeat both `deploy/tests/check_media_switch.py` and `deploy/tests/check_embedding_switch.py` with no arguments, with `--packaged`, and with `--providers $providerImage`. All three disconnected API variants passed. With the optional profile the tests load the same worker adapters as production. Speech, transcription, image, video with polling and download, and cited search finished on the original connection. The following requests used the replacement exactly once. Each embedding run passed ten checks including active import, concurrent retrieval, incompatible endpoints, key rotation, a simulated 401 mid-rebuild, preserving the published index, re-opening pages and local fallback without credentials. A shared receipt check rejects unreviewed and empty groups. Provider test containers use a separate project label without relaxing the ten-container inventory guard.

**Native installer lifecycle.** [Windows and both Mac builds](https://github.com/hyvvs/camus-station/actions/runs/50339478402) passed at `ea88438`. Each hosted runner passed 9 Rust and 8 WebView checks. Windows x64 passed 14 installer checks. Both Intel and Apple Silicon Macs passed 18 DMG checks each. The tests started with four inert [fixture files](../../apps/desktop/scripts/installed_runtime_fixture.py) in a previously unused local runtime directory. The recipe, environment, identity file and receipt survived first install, same-version replacement, reopening the hidden application and removal. Existing directories are refused and changed files are preserved. No personal desktop interaction or release publication. These tests cover the native wrapper. A distinct shipping release pair and the full private engine workload on physical Macs remain separate checks.

**Regression checks.** The offline provider suite passed 1,393 Chat client, 853 Knowledge, 723 Partner and 2,740 Classroom tests. Linux's two conditional cases have separate evidence from the original Windows provider discovery test repeated here and the [Darwin parser job](https://github.com/hyvvs/camus-station/actions/runs/50310951535). The three isolated dependency suites passed 1, 190 and 107 original tests respectively. The review also covered the SDK input hashes, native catalogue conflict tests, 14 simulated failure cases per connection type on both routes, all six Compose configurations and the previously pinned public registry manifests for amd64 and arm64. No registry layer was installed. Deployment discovery ran 93 tests with 7 Linux-only skips. Gateway discovery ran 297 with 3 platform or workspace skips. All skipped cases ran on the corresponding Linux or Node fixtures, including all 15 renderer tests, one symbolic-link case and both signature tests.

**Storage.** A repeat stopped at the 15 GiB reserve and cleaned up its own project. 63 old pip download entries totaling 3,506 MiB were copied to private storage on G, checked by SHA-256 and verified again before removing their C copies. Lossless filesystem compression retained 12,060 Cargo and 3,188 npx cache files with matching hashes. No Docker pruning or live service replacement. The installed gateway, API, owner volumes and account configuration remain unchanged.

### Pinned registry inventory · 18 December 2026

**Scope.** The owner approved the [two exact registry manifests](../../THIRD_PARTY_LICENSES.md#pinned-registry-inventory-18-december-2026) for isolated local testing only on 18 December. The private Camus runtime has its own dependency profile. Preserve all notices and keep personal installation, live accounts and distribution outside this comparison.

Run `python -B deploy/tests/check_native_profiles.py --registry --compare-providers $providerImage` using the full private image ID above. This passed all six configurations with an empty registry client directory. It checks the SHA-256 of the release index, both Linux platform manifests and both linked attestation manifests. Buildx reads the SPDX metadata by immutable index digest. The local comparison reads Python distribution metadata from the verified optional image's base interpreter in an offline container. No public image layers are executed. Registry digest matching does not authenticate a publisher signature.

| Linux target | Package records | Python name/version pairs | Different versions | Other components | Declared field contains GPL | Declared NOASSERTION |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| amd64 | 1,085 | 236 | 44 | 34 | 277 | 182 |
| arm64 | 1,081 | 236 | 44 | 34 | 277 | 179 |

Python pairs are normalized and deduplicated. A different version means that the same name exists at a different version in the private base. Other components include bundled libraries and scanner entries with no distribution by that name in the base. The last two columns count records across the entire inventory. They are review signals only.

Both attestations list OpenAI 3.57.0 and LiteLLM 1.110.2. The private base has 3.60.0 and 1.111.1 respectively. Neither public inventory lists matrix-nio, lightrag-hku or graphrag. Absence from the inventory does not rule out a separately installed extension. Do not silently substitute the public image for Camus. Use the isolated runtime check below for each reviewed digest. Keep real accounts, runtime volumes and the private worker image out of the test.

### Isolated registry execution · 18 December 2026

**Reproduction.** Use Docker Desktop with the exact [reviewed manifests](../../THIRD_PARTY_LICENSES.md#pinned-registry-inventory-18-december-2026) preloaded one at a time. The test uses the local desktop engine and refuses to pull any images. Use the existing Redis and Python fixture images by their full IDs in [check_registry_runtime.py](../../deploy/tests/check_registry_runtime.py). On Windows run the checkout and scratch directory off the system drive. Run each command only while its reviewed image is available.

```powershell
python -B deploy/tests/check_registry_runtime.py amd64
python -B deploy/tests/check_registry_runtime.py arm64
```

The registry entrypoint runs as UID 1000 with a read-only root filesystem. A unique internal network connects it to Redis and a synthetic provider. There are no published ports, external accounts, host mounts or personal services on that network. Two memory-backed volumes stay mounted in the fixture during container replacement. Each run compares the owner container IDs and checks for leftover containers, networks and volumes bearing its run label.

**Acceptance sequence per architecture**

1. Load the real `/chat` page, check the API readiness endpoint and ping Redis. The root route redirects to Chat.
2. Save provider A using the settings API. Check the returned catalog for unmasked keys and execute the original Python completion client inside the running image.
3. Restart the service, compare the catalog and run A again. Select B and run it. Reject an invalid edit with HTTP 400 and verify the previous catalog survives.
4. Save a rejected credential on B. The local endpoint returns HTTP 401 exactly once. The native adapter exposes `invalid_api_key` via `LLMAPIError` without carrying the numeric HTTP status in the message. Require the exact provider code and no visible credential. Correct only the key and verify success on B with the same public settings.
5. Recreate the service over the same temporary storage, recheck B and return to A. Check all six successful responses and one rejection in order, the unrelated service settings and both file markers. Each model call starts a fresh client process. This tests persistent selection across process boundaries. Concurrent in-flight jobs have their own tests above.

**Results.** The Linux amd64 and arm64 manifests each passed all six checkpoints on Docker Desktop. The arm64 process reported `aarch64` under emulation on x64. Its Python 3.11.18 does not expose `termios.IUTF8`. Neither result establishes native Mac integration or eligibility to distribute the images. Each temporary digest was absent before the test and removed individually afterward. The original image inventory was retained. No Docker-wide cleanup, service replacement or live account request was performed.

### Camus provider regressions across builds

Use the full verified optional image ID above for `$providerImage`. Run each script from the project root without arguments, then with `--packaged`, then with `--providers $providerImage`. The first run uses a separate instance of the same image as the installed API. The second uses the packaged API's own files. The third verifies the private build receipt and loads `camus_providers`, including all three worker groups. All model and media endpoints are synthetic.

| Script in `deploy/tests` | Behavior checked |
| --- | --- |
| `check_native_catalog_writes.py` | Admin checks, stale editor conflicts, locking, Partner references, draft retention and restore |
| `check_native_provider_errors.py` | 14 failures per connection kind and engine, 112 cases per run, error redaction, retry handling and recovery |
| `check_native_task_inheritance.py` | Native task overrides and inheritance with identical model names on different providers |
| `check_native_turn_clients.py` | Concurrent turns, cancellation, reset, eviction and releasing retired clients after errors and shutdown |
| `check_embedding_switch.py` | Indexing, retrieval, incomplete rebuilds and credential changes |
| `check_media_switch.py` | Speech, transcription, images, video and cited search on either side of a settings change |

All 18 runs passed. The Windows deployment suite ran 95 tests with seven platform skips. The isolated Linux API passed all 15 filesystem and render tests including those seven. Keep these tests separate from genuine credential acceptance, model quality, client installations and production service limits.

## Local provider recovery and live test scope · 18 December 2026

**Partner channels.** A synthetic Matrix server returned `M_UNKNOWN_TOKEN` to the current channel manager. The manager still reported `running`. The [Camus bridge](../../services/provider-workers/matrix_bridge.py) now waits for a successful sync before showing the running status. It reports temporary sync failures as reconnecting and clears that message on recovery. Rejected credentials stop the worker after one denial and present an action in the existing Partner settings. Only a fixed state crosses the status pipe. No raw server error, account ID or access token is shown. Sender restrictions, channel events, thread metadata, attachments and native retries are preserved.

The optional Matrix profile lacks the encryption store. Starting a channel configured for encryption now keeps that requirement, reports the missing capability and makes no connection. The installed seven-wheel profile is unchanged. The additional `matrix-nio[e2e]` requirements include atomicwrites, cachetools, peewee, python-olm and the native libolm runtime. A compatible build with reviewed dependencies and a dedicated encrypted test room is needed before encrypted delivery can be verified.

**Classroom storage.** [Six S3 checks](../../deploy/tests/check_classroom_s3.py) ran with a local object server and the original Classroom SDK. The [three additional tests](../../deploy/tests/classroom_s3_recovery.ts) cover a lost upload acknowledgement after a real write, reopening with another client, idempotent retry, independent copies in two namespaces, cancellation, interrupted reads, a missing bucket, and a 30-second signed link. Reads that could otherwise look like deletion raised an error. Reopened bytes matched and the temporary bucket was empty at cleanup. All requests stayed on container loopback. Hosted policies are still unverified.

**Reproduction.** The previous image is retained as a rollback artifact. Its receipt belongs to the preceding source revision. Use the new candidate for this revision, with the original SDK, no layer downloads and a private workspace on G. The backup variable refers only to the operator's verified cold backup directory. These tests do not activate the candidate in the installed application.

```powershell
$providerImage = 'sha256:c1407ab0a0e1cf72437e1aa6a779ced7537c4cb57fc9807269e68e1f45b3d72d'
$gatewayImage = 'sha256:7b8ade47ca58de15e2a62195f44b467c225ce0d62a3cf0bc85c8d02cf71d5fc7'
python -B deploy/tests/check_provider_runtime.py $providerImage
python -B deploy/tests/check_classroom_s3.py .phase0-artifacts/metadata27/weed-4.58-linux
python -B deploy/desktop/check_restored_providers.py --backup $verifiedColdBackupFolder --providers $providerImage
python -B deploy/desktop/check_fresh_runtime.py --candidate windows --providers $providerImage --gateway $gatewayImage --upgrade
python -B deploy/desktop/check_fresh_runtime.py --candidate macos --providers $providerImage --gateway $gatewayImage --upgrade
```

All six [Camus provider regressions](#camus-provider-regressions-across-builds) passed again with `--providers $providerImage`. All eight archives verified on the memory-backed clone. Each of five checkpoints retained the 12 tracked categories, 25 modules and 29 readiness rows. Windows recipe `52e3f34aeb` and macOS recipe `900464c64e` passed 22 checks each on Windows Docker Desktop. The Windows deployment suite ran 95 tests with seven platform skips covered by 15 Linux passes. The personal installation stayed on its standard API. No new screen, navigation route, Home action or database change.

**Knowledge.** Both graph engines cancelled a lookup during a held embedding operation. New readers reopened the published indexes with their saved embedding choices. All nine modes returned sources containing the expected location. The [isolated runner](../../deploy/tests/check_provider_runtime.py) now reports aggregate HTTP calls separately from the number of embedded inputs.

The table records one offline run on a three-sentence fixture. The nine modes reused their respective indexes. The diagnostic includes intentional failures. Real model responses, batching, retries and graph complexity can change these counts. There was no live usage.

| Local operation | Text requests | Embedding requests | Embedded inputs requested |
| --- | ---: | ---: | ---: |
| Model compatibility check | 1 | 0 | 0 |
| LightRAG index and naive query | 3 | 4 | 5 |
| LightRAG local, global, hybrid and mix | 8 | 4 | 10 |
| GraphRAG index and basic query | 4 | 5 | 6 |
| GraphRAG local, global and DRIFT | 11 | 3 | 3 |
| Two cancellations and one incompatible append | 0 | 3 | 3 |
| Entire local rehearsal | 27 | 19 | 27 |

## Text routes and stream recovery · 18 December 2026

**Live scope A is spent.** Before the gateway update, Settings reported one selected ChatGPT connection with plan access. Both native catalogs matched the managed profile and `gpt-6.2-sol`. The two short synthetic probes used installed Chat `ba1f214b5a88`, Classroom `1d62ae9daced` and gateway `7b8ade47ca58`. No material, tools, prior conversation, saved test thread, generated lesson or paid fallback was requested.

| Native client | Observed result | Evidence limit |
| --- | --- | --- |
| Chat · Responses | Expected reply matched. SDK retry count was zero. | The diagnostic harness expected to block transport during rehearsal. Its HTTP client hook missed the installed SDK wrapper. The counter recorded no request despite the reply. The gateway had no matching access log. Treat this as the one authorized Chat test. Its provider HTTP status and outbound count are unverified. No second Chat attempt was made. |
| Classroom · Chat Completions | One forwarded request, HTTP 200 from the bridge and verification handler, expected reply matched. | The compiled handler ran with normal owner verification and the saved provider. A transport guard limited it to one synthetic turn. The rehearsal returned a local fixture with zero forwards. |

A future test must inject the [bounded Chat transport](../../deploy/tests/provider_probe.py) into the explicit diagnostic client. First run it against a synthetic responder in a network-disabled container. Require exactly one observed attempt and one forwarded request, a 200 response and the expected match. Treat a missing observation or timeout as spent. Do not retry on ambiguous delivery. The [regression](../../deploy/tests/check_native_provider_errors.py) rejects mismatched routes, extra context, tools, a different model, excess output, unobserved replies and a second attempt, including after timeout.

**Recovery defect.** A completion event could carry a failed status or nested quota error after a text delta. Chat forwarded that event before checking it. Some malformed failures also threw before the error could be safely returned. The gateway now checks the event before either adapter forwards a completion or saves reasoning. Quota errors retain their usage guidance. Incomplete replies stay incomplete. Both adapters can process the next valid response. The initial focused test recorded 12 failures and 10 errors. All 32 combinations of eight terminal states, two engines and two delivery modes then passed, with both recovery checks.

**Offline verification.** The previous 112-case error test paired only one format per engine. The revised test runs both formats on both engines and verifies one attempted POST per failure. Each of the standard, packaged and private optional APIs passed 224 cases across four connection kinds and fourteen failure conditions. Replaying a truncated stream and a failed completion through the native Chat SDK rejected both after HTTP 200. No additional inference was used.

```powershell
$env:PYTHONPATH = 'packages/contracts/python;services/gateway;services/gateway/tests'
$providerImage = 'sha256:c1407ab0a0e1cf72437e1aa6a779ced7537c4cb57fc9807269e68e1f45b3d72d'
$gatewayImage = 'sha256:d5d306a48c2bd9b1428a9995b42db04a14da8749dce5d916b1ce4a51e500433e'
python -B -m unittest discover -s services/gateway/tests
python -B deploy/tests/check_native_provider_errors.py
python -B deploy/tests/check_native_provider_errors.py --packaged
python -B deploy/tests/check_native_provider_errors.py --providers $providerImage
python -B deploy/desktop/check_fresh_runtime.py --candidate windows --gateway $gatewayImage --providers $providerImage --upgrade
python -B deploy/desktop/check_fresh_runtime.py --candidate macos --gateway $gatewayImage --providers $providerImage --upgrade
```

All commands exited 0 with the project environment. Of 298 gateway tests, 295 passed and three skipped on Windows. The 50 Linux checks covered the symlink case on the candidate. Both skipped Node owner checks passed on the matching isolated Classroom source. Windows recipe `652d0d0dda` and macOS recipe `31d0dbb8fd` each passed 22 checks on Windows Docker Desktop. Both removed only their own temporary projects. Native Mac host verification remains open.

**Owner install.** Only `provider_bridge.py` and `response_bridge.py` changed in the single extra layer above the previous image. Both files were compared with source, with the original versions checked against `2ead4bd74`. The initial preflight stopped at image lookup with an unset candidate ID. The corrected ID came from the verified build receipt. Two idle checks passed before stopping the gateway. The offline archive on G in `gateway32-f822ae8a86` was read back in full. Health and Home served, nine other container IDs and the volume set were unchanged, and the readback matched the desktop settings, both native catalogs, masked provider state, materials and saved conversation IDs. All 25 modules, 29 readiness rows and 39 routes remained available. The personal API and optional worker choices stayed unchanged. Retain the previous gateway for rollback. Live results above predate this change. Post-install checks used zero model calls.

### Live test approvals

No live allowance is outstanding. The earlier and renewed two-test ChatGPT allowances are both spent. Approval for a test image or local dependency does not cover API usage, delivery to people, cloud storage or installing workers in a personal workspace.

| Proposed scope | Permission and limit | Acceptance |
| --- | --- | --- |
| A · ChatGPT text routes · spent | Two short synthetic tests authorized, one per engine on the existing selected account with `gpt-6.2-sol`. No extra requests, real workflow, saved conversation or paid fallback. | [Both matches and the Chat instrumentation gap](#text-routes-and-stream-recovery--18-december-2026) are recorded. Do not retry under this allowance. |
| B · Real learning workflow | Separate approval of provider, model, input scope, request and spend limits before a new synthetic saved chat, follow-up, or minimal generated lesson. Keep results in a disposable workspace. | Save, interrupt, resume and reopen. Allow for title generation, planning and multiple native model calls. |
| C · Documents and graphs | Identify text and embedding models, choose ordinary indexing or a named graph mode, and agree request limits and a total budget. One short synthetic passage and one question. Include provider checks and batch counts. | Verify cited retrieval after reopening. Do not retry failed paid submissions without budget. |
| D · Search and media | Specify allowed endpoints, models and total budget. Proposed per selected capability, one search, one short text-to-speech clip, one synthetic transcription, one small image or one shortest supported video. Agree polling and result downloads for asynchronous jobs. | Verify citations and reopen saved outputs. Ensure a failed or stopped job does not duplicate a submission. |
| E · Partner channel | Specify a dedicated test room and account. Explicit permission is needed to read the test room and send one synthetic thread reply and one tiny image. Use only a room containing test data. | Check sync, thread, attachment and restart on an actual homeserver. Encrypted rooms also require a compatible reviewed worker. |
| F · Hosted object store | A dedicated empty test bucket with temporary narrowly scoped listing, upload, read, signing and deletion permissions for test objects only. Agree request and storage limits. | Confirm policy, private signed access, reopen, deletion and no test objects left. Stop if the bucket is nonempty or cleanup cannot be verified. |

Use only the selected Settings connections or operator-managed test credentials. Never include a key, token, signed URL or personal data in a test report. Before any live run, verify the agreed request ceiling can be enforced. Count failed attempts against it. Stop at the agreed limit and document incomplete steps. Use local faults for retry checks unless real interruption is authorized. Do not change the personal default or disconnect an account to simulate failure.

### Remaining configured checks

| Capability | Prerequisite and recovery check |
| --- | --- |
| External text, embeddings, search, voice, image and video | For each real endpoint agree the account, permitted synthetic material, model and usage limit first. Exercise a native operation, interrupt or reject it, restore the provider and confirm the next saved choice. Verify citations after retrieval and media reopening after completion. Both ChatGPT allowances are spent. |
| Optional channels and graph services | Use an explicitly authorized test room or tenant with the private workers. Confirm homeserver sync recovery, attachment policy, cancellation and graph build and query against approved model endpoints. The local responder covered rejected and revoked authorization, recovery, attachment policy and both graph cancellations. Live room and encrypted-room compatibility still require separate evidence. Never send a message or upload learner material as part of the default regression. |
| Operator and native platform installs | Same-version wrapper replacement and private four-service rollback passed. Both approved registry images passed isolated provider recovery. Verify full private engine setup on target platforms, a separate release pair when available and real bucket policy only in a dedicated empty test namespace. Keep the optional terminal case conditional on an interpreter exposing IUTF8. |

## Original acceptance scope

Verify lifecycle, cross-editor conflicts and recovery through consuming workflows for each service, including embeddings/indexing and retrieval, speech, search, generation, media, agents and channels. Exercise supported live providers separately from the isolated transport checks, with explicit prerequisites, data-sharing scope and cost controls. Follow up with target operator deployments beyond the isolated registry and private Compose checks, full original desktop learning workflows on native hosts, any additional approved remote storage and the terminal case on a host exposing IUTF8. Keep the previous visual review gate. No whole capability or requirement passes from an assignment count or a synthetic reply alone.

## Implementation checkpoint · 18 December 2026

The remaining local Work 2 changes are installed or available as an opt-in private build. The separate [external checks](#remaining-configured-checks) remain open. No live login, AI inference, message, remote storage write or new public release was used for this checkpoint.

1. **Chat controls.** In the main Chat, Materials preserves the native file, book, reading, history and Knowledge picker. The Skills menu combines the original per-turn selector and reuse policy with saved chats and the existing Socratic binding. Personalization opens the original response and persona controls. The native fallback remains in secondary composers. This does not turn on the proposed learner model. Source transforms reject unexpected upstream changes.
2. **Provider permissions.** Both engine routes now check explicit capabilities before forwarding uploads for embeddings, speech, transcription, images, video or search. Each denied submission initially returned 200. All 20 denial and re-enable cases now pass without changing native configurations that lack a capability list. Existing results and cancellation remain available.
3. **Opt-in installation.** The desktop exporter accepts only a matching Windows and macOS proof pair after successful fixture cleanup. It checks recipe bytes, service identities, current worker receipts and the optional upgrade path. It no longer selects recipes by file date or rewrites a bundle during verification. The optional profile has a separate pointer and its own pinned [manifest](../../apps/desktop/runtime/profile-providers.json). The original [manifest](../../apps/desktop/runtime/profile.json) is unchanged. Existing installations use their saved identity even without the archive. Selecting the new bundle on a fresh install makes GraphRAG, LightRAG and Matrix available without enabling channels, migrating content or choosing providers for the learner.
4. **Encrypted messaging.** The isolated worker has [four locked additions](../../deploy/build_matrix_encryption.py) and [notices](../../deploy/notices/matrix-encryption.txt). Missing support, a missing device ID or an unavailable device store stops encrypted startup. Verified a real local device store across reopen, a synthetic encrypted attachment round trip and native sync restart against loopback. A real encrypted room and delivery require scope E.
5. **Deployment.** The private profile uses shell `3797c1398b78`, gateway `187131c47974` and worker API `27f42ba23aab`. The personal workspace received only the first two, after idle checks and a verified cold backup on G in `camus-controls-bc15d92fb8`. Original API, other containers, volumes, settings, material catalog and conversation IDs matched. All 25 modules remained available. The production browser check initially failed with a clipped Skills panel. The fixed version clears the panel edge and reserves space for the dock. Temporary screenshots are in the private proof folders below.

### Reproduce the local checkpoint

From the repository root with the approved SDK and exact input cache on the development drive. Use the existing offline asset build for Shell and the approved gateway build. Keep personal-only images and full reports out of Git. The archive is 6,083,226,112 bytes, SHA-256 `d2bc34423c37717a57c75c845f197d18dae93c2596b1c6d4514c733c92020dc3`. Rebuilding may change image and archive identities. Review a new manifest before pinning it, never relax the equality check.

```powershell
$profileImages = (Get-Content apps/desktop/runtime/profile-providers.json -Raw | ConvertFrom-Json).images
$api = $profileImages.'tutor-core-api'
python -B deploy/build_provider_runtime.py --reuse-sdk $sdk --profile graph --profile light --profile matrix
python -B deploy/build_matrix_encryption.py --providers $baseProviderImage --cache $matrixCache
python -B deploy/tests/check_provider_runtime.py $baseProviderImage --matrix-only
python -B deploy/tests/check_provider_runtime.py $api
python -B deploy/tests/check_native_provider_errors.py --providers $api
foreach ($platform in 'windows','macos') {
  python -B deploy/desktop/check_fresh_runtime.py --candidate $platform --shell $profileImages.shell --gateway $profileImages.gateway --providers $api --upgrade --chat-controls
}
python -B deploy/desktop/export_private_bundle.py --windows-check $windowsProof --macos-check $macProof --check-only
python -B deploy/desktop/export_private_bundle.py --windows-check $windowsProof --macos-check $macProof
foreach ($platform in 'windows','macos') {
  python -B deploy/desktop/check_native_setup.py $privateLauncher --platform $platform --providers
}
```

All final commands exited 0. Use the exact IDs in the matching private receipts, set `CAMUS_HEADLESS_BROWSER` to an installed Playwright Chromium headless binary if needed, and keep scratch output on G. The locally built Windows executable ran both platform configurations. This exercises the installer logic on one host. It cannot certify native macOS behavior.

| Evidence | Result |
| --- | --- |
| Shell unit suite and actual Chromium | 148 tests passed. 1440 and 390 px, PDF skill toggled via keyboard with count and reset, original attach action, Materials clear of dock, Personalization list and Escape. |
| Provider and worker isolation | 224 synthetic failure routes passed. Both graph engines indexed, cancelled, reopened and returned sources. Provider SDK modules stayed out of the parent process. |
| Desktop fresh profiles | 23 checks per platform, including provider assignments after restarts, four-service rollback and forward upgrade. Private reports `camus-runtime-smoke-74001e3ab5` and `camus-runtime-smoke-6c04b4e70b`. |
| Private export | 10 exact service images, both recipes and selected Linux amd64 OCI graphs verified in `desktop-private-bundle-6cab0b606d`. ARM hosts require emulation. |
| Desktop launcher | 10 Rust tests, then 10 setup checks per platform, including bootstrap interruption and restart with the same identity. Private reports `camus-native-setup-check-3a73e568bb` and `camus-native-setup-check-151d9b2b8e`. |

### Separate acceptance queue

Keep scopes B–F in [live test approvals](#live-test-approvals) and the [target-host checks](#remaining-configured-checks) pending, independent of local Work 3. Both previously approved text requests are spent. Full learner journeys, live delivery, native host and release-pair acceptance remain open. No paid or external operation follows automatically from verification of a private image.
