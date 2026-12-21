# 0063 · Skill checks during work and reviewed package changes

21 December 2026 · Private Work 4 candidate. Extends [personal instruction selection](0062-personal-skill-installation.md).

## Decision

A picker decision describes an available skill at that moment. Check the original authorization and exact version again when handing guidance to an engine. A user can pause a method, revoke access, switch versions or edit the native source while a worker is waiting. Reject stale work and preserve the conversation.

### Reviewed jobs

1. Resolve the authenticated owner, workspace, conversation and engine. Use a unique job ID for each new request. Only trusted, reviewed manifests can request capabilities.
2. Select the pinned skills and verify their workspace enablement, immutable file hashes, inherited notices, content digest and instruction body. Check applicable trust, explicit refusal, version and capability grants. Re-read the selection after loading the files. A prompt alone confers no tool rights.
3. Save a fingerprint under the private skill chat's job directory, keyed by engine and hashed job ID. It binds the request, installation, conversation and preference revisions, selected manifests and consent. A repeated preparation must match the first pin, even after worker replacement. The receipt contains no text, instructions, credentials or capabilities. A torn receipt prevents reuse. The private directory follows the existing backup boundary. Receipt retention currently follows that of the chat storage.
4. Record withdrawals separately from the original policy records. A later approval permits new work while keeping the previous job invalid. Unrelated chat decisions do not invalidate each other. Every continuation must also pass current policy checks. Existing stores require no migration. The supported deployment has one gateway writer.

### Chat

The explicit skill message path checks before the native send. In the packaged local worker, the kept Socratic binding must match the saved native session, canonical chat, approved prompt and license. The worker checks before preparing the manifest, before constructing the execution context and after waiting for learner input. The private gateway returns only an opaque pin. The native resolver checks original account and workspace access and the exact installed prompt. A missing authority stops the bound turn. A paused or ended binding can still be detached after package removal.

### Classroom

The private source-aware build guards personal skills consumed by the native agent. On each lease, retain the native resolution and deleted-skill receipts for the current branch. Recheck user skill ID, owner-scoped availability, metadata, prompt and virtual file before context preparation and on both sides of tool execution. Keep the native allowlist, timeouts, teaching workflow, built-ins and cancellation. A post-call refusal cannot undo an effect already completed by an authorized tool. No vendor checkout changes.

### Package controls

In General, expand **Package** under a reviewed item in Skills. Enable or disable it, review a staged version, switch back to a retained version or confirm removal. The review shows the version, licenses, changed file counts, notice changes and potential executables. Display update and rollback according to registration order. A version switch invalidates all existing workspace enablements and leaves old chat bindings on their original version. A fresh enablement is required. Registration leaves the active version in use until a switch.

The gateway accepts decisions only for stored versions, authenticated sessions and the installation and scope revisions the user saw. Approval of a new archive remains an independent trusted action through `stage_update` with a reviewed import. The browser cannot supply review authority, execute files, fetch updates or expand privileges. The existing removal operation atomically unpublishes the selected package and removes its private versions. Native copies, chat transcripts, notebooks and generated outputs remain separate. If cleanup is interrupted, the package stays unpublished and Skills reports pending cleanup.

## Verification and boundaries

Use the focused checks in `test_skill_execution.py`, the native Classroom harness in `deploy/tests/check_classroom_skill_lease.py` and the private restore procedure in [STATUS](../STATUS.md). The restore check uses the two previously reviewed starter blobs on disk, verified against their original Git IDs, and a synthetic two-version package. It runs the packaged worker callback with the projection returned by the real native session API. No provider messages are needed.

Keep S5-01 active. General packages use the reviewed gateway path. Personal instructions, native copies, arbitrary imports, agent-created skills and channels do not yet share one durable cross-engine selection receipt. Classroom validates the current lease and uses native recovery rules on a new lease. A user skill edited in place between leases still needs durable version reconciliation. Native copies can remain separately selectable after registry removal. The current reviewed starter is pinned to one approved source. Rolling out a new source needs independent review. There is no automatic updater, public archive review endpoint, general executable runner or automatic consent.
