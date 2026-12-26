# 0064 · Carry a skill choice into native work

21 December 2026 · Private Work 4 candidate. Extends [the two native pickers](0062-personal-skill-installation.md) and [reviewed job checks](0063-reviewed-skill-execution.md).

## What the learner should see

Choose one or more personal skills in ordinary Chat. If an instruction has changed since review, the picker asks about the specific edit. If another edit occurs before dispatch, the turn stops and asks the learner to select again. A learner can remove the affected choice and keep the others. An unchanged choice can continue after a question. The native composer, capabilities, transcript and original management tools stay available.

A Classroom worker taking over the same message must keep the original version. If that version is gone or changed, stop before a model or tool can consume a replacement. A later message can select the new version. A channel message may use a configured backup model after a provider failure, provided the same skills are still available to the same Partner.

## Boundaries

1. **Picker to message.** In the continuous shell, associate the gateway decision with the native resource array for that draft. Keep surviving choices through immutable reducer updates, multi-select and replay. On submission carry only the ID, native layer and optional reviewed digest in the transient command options. Preserve the native submission identity on exact retries. No global last-choice cache or new browser storage. The existing native retry store can retain the original submitted command.
2. **Admission.** Remove those options before capability routing. Resolve the real actor, workspace, grants, precedence and selected names through the native resolver. Compare a reviewed personal digest with the same canonical text used in the gateway. A choice can tighten access only. Capture the effective identity and exact instruction hashes on the private execution object. A selection with no picker receipt starts with the version available at admission. An empty selection still inherits the authorized catalogue. For inherited builtins keep provenance and rely on the packaged image for immutable instructions.
3. **Dispatch and tools.** Recheck before assembling the manifest, before constructing the model context, after waiting for a learner reply and around native skill reads. The actor and workspace travel with task-local state. Existing source-restricted turns and kept starter checks continue through their own paths. A missing snapshot cannot silently reconstruct a queued explicit choice in a stand-alone desktop worker.
4. **Classroom takeover.** When desktop integration is enabled, store a private fingerprint under `data/.camus-skill-jobs` in the Classroom data volume. Hash the owner, session and consumed user message sequence for the directory. Hash each consumed user skill ID for its file. The value covers the ID, handle, title, description, body and rendered virtual file. The worker attempt can change. Restore against the current owner's visible skills before building the agent. Use exclusive creation and refuse collisions with different contents, duplicates, partial records or missing skills. Revalidate at preload, context projection, stream dispatch and around tool execution. Builtin-only messages write nothing. Native teaching runs retain their own tool and context handling.
5. **Partners and channels.** Bind the selection inside the native Partner content context for its private identity or assigned workspace. Keep that context's decision for both primary and fallback attempts. Re-resolve before orchestration and on file reads. Always restore the previous context on exit. Sending a message grants no new access.

## Checks

- `deploy/tests/check_skill_execution.py` runs the actual native turn manager, SQLite and Partner runner in an isolated offline container. It covers successful reads, simultaneous selections, shadowing, permission changes, concurrent tasks, queued edits, answering a question, model fallback and private or shared web, group, Telegram and Feishu inputs. Providers are simulated.
- `deploy/tests/check_classroom_skill_lease.py` exercises the native agent runner with fresh worker attempts, edited and deleted instructions, same-name replacement and later selection. The shell checks also exercise incomplete records and owner separation.
- `deploy/tests/check_chat_controls.cjs` uses the real browser picker and WebSocket on a disposable installation. It changes a personal skill after selection and requires the native rejection before generation. The original owner installation is never the fixture.

## Remaining work

A new draft or future turn loaded from names alone has no historical approval receipt. Distinguish that case from an exact submitted retry. Reconcile retained native copies with package retirement and revocation without deleting files. Carry one authorization decision through disconnected channel queues, new processes and agent-created skills. Keep each destination independently reviewable. The instruction fingerprint makes no claim about arbitrary scripts, auxiliary assets or permission to run code.

The Classroom receipt directory follows the volume backup and retention boundary. There is no automatic removal of old receipts. A deployment with multiple Classroom replicas needs shared durable storage before claiming worker portability. These checks cover local desktop configurations. Physical devices, real messaging providers, public distribution and the complete teaching-layer acceptance remain separate.
