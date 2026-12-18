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
5. The Camus adapter now compares the reviewed catalog at commit under the single-worker native service lock. Redacted secret-only changes outside Camus can evade the comparison. Preserve the native editor for unrepresentable configurations. The [field map](SETTINGS-FIELD-MAP.md) distinguishes current scope from planned learner controls.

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
- This closes the reproduced interval for the supported single-worker settings service. The [native check](../../deploy/tests/check_native_catalog_writes.py) verifies admin enforcement, exclusion of a competing thread and the absence of suspension points in the three pinned handlers. Review those assumptions on every engine update. Separate processes, external file edits and secret-only changes that produce identical public data are outside this comparison. Camus does not copy provider secrets into review tokens.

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

## Remaining work

Verify lifecycle, cross-editor conflicts and recovery through consuming workflows for each service, including embeddings/indexing and retrieval, speech, search, generation, media, agents and channels. Exercise supported live providers separately from the isolated transport checks, with explicit prerequisites, data-sharing scope and cost controls. Confirm standalone, desktop and deployment variants and maintain the prior visual review gate. No whole capability or requirement passes from an assignment count or a synthetic reply alone.
