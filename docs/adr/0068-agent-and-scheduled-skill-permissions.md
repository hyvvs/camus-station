# 0068 · Skill permissions for agents, child calls and scheduled work

21 December 2026 · Work 4, S5-01. Extends [native skill layers and resumption](0067-skill-layers-and-resumption.md) and [reviewed packages](0063-reviewed-skill-execution.md). Applies to the private desktop candidate.

## Decision

Use the existing permission records. **Allow** covers the selected skill, version and capabilities in this conversation. Unattended privileged work requires a workspace or applicable trusted decision. A chat refusal or revocation still blocks an unattended call. An approved instruction without privileged capabilities does not need an extra grant. These rules never create a workspace grant from a chat choice.

For an agent assignment the trusted adapter supplies the job, agent, exact skill and version, maximum capabilities and optional schedule identity. The gateway resolves the enabled installation, reviewed metadata, live permission and package bytes. The parent must have an existing job receipt. A child needs its own approval and can request at most the capabilities actually approved for the parent. Only the root can designate a schedule. Reject repeated job or skill identities in a chain. Include the parent's checkpoint in the child's digest. Recheck ancestors after reading the leaf and check all job receipts again before returning only the leaf guidance.

Reuse the hash-only job store. The first preparation can create a receipt. A continuation must find a matching one. A cancellation marker prevents re-admission, including a late first preparation. Cancelling a child leaves a parent and its other children intact. A new approval or a switch back to an old package version cannot revive the old job. The gateway still checks the installation instance, activation revision, conversation revision, withdrawal history and all reviewed files. Only trusted code may construct assignments or request job cancellation. No model-supplied grants, public dispatch endpoint, new runner or executable skill permissions.

## Native workers

- Chat and Partner reads retain their parent context. Nested scopes can narrow the current authorized copies. A child checks the parent's original scope as well as its own. Closing a parent, cancelling a task, changing a selected copy or losing a grant blocks later reads, including a worker thread holding a copied context. An independently admitted conversation can select the current copy.
- In the desktop Classroom workbench, the existing owner, message, course and personal skill checks still run. At the model and tool boundaries, read the current worker and attempt and check for a stored cancellation. A lost lease retires the old worker. A received cancellation uses native cancellation settlement. Check again before returning a tool result. Closing the run invalidates its remaining callbacks. The original teaching path is unchanged.
- The private kept-skill worker sends the schedule identity only for actual reminders. The gateway matches the stored native projection and reviewed Socratic starter. The schedule and invocation belong to the receipt. An ordinary turn or another schedule cannot resume it.

## Scheduled work

The local SQLite scheduler records a digest of the scheduling turn's effective skills and policy when a guarded turn creates a reminder. A legacy reminder starts with the first validated selection seen by this adapter. Each firing also has its own identity using the owner, job, creation and due time. Replayed channel metadata cannot authorize a different occurrence. A changed selection requires review and a new schedule. Historical rows, messages and settings remain in their native stores.

For Chat, enter the native owner and workspace, narrow resources to saved choices, check the session, learning restrictions, reading grant and kept skill before dispatch and again before publication. Source-bound conversations stay on the restricted passage path. The ordinary reminder worker refuses to send their history to a general model. For Partners, check the actual content scope and delivery on the way into the runner, before persistence and before scheduled delivery. Skills cannot recursively schedule another occurrence from a running reminder.

While a callback is pending, watch the actual schedule row. Cancel the callback if it changes or disappears. The native completion path compares the original row under a write lock before updating, rescheduling or deleting. Concurrent edits and cancellations win. The Chat prompt and reply use one SQLite transaction with the original append logic and an additional session check. A failed second write rolls back both. No database or upstream storage format changes. Build hooks verify the pinned scheduler, repository, session writer and Partner sources. Separate hook keys keep the two service and two executor digests distinct.

## Limits

Cancellation stops subsequent work at these boundaries. It cannot retract an external action or a stream chunk already delivered. A process loss between publication and recording the schedule's completion still needs delivery deduplication. No exactly-once claim. A native text edit restored byte for byte between two observations has no durable native revision history. The versioned reviewed package path has stronger evidence. Independent hosts need shared receipt storage. See [the prior decision](0067-skill-layers-and-resumption.md) for missing transport IDs and account policy limitations.

The generic privileged assignment path was tested using synthetic reviewed packages. The reviewed starter is instruction-only. This does not enable arbitrary package code, commands, hooks or networks. Inline review and withdrawal for future privileged invocations, including a plain explanation of unattended scope, remain to be connected to the existing Hub and Settings before claiming a single complete permission experience. See [STATUS](../STATUS.md) for evidence.
