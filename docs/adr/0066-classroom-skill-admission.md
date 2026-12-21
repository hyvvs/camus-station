# 0066 · Bind a Classroom selection before its first worker runs

21 December 2026 · Work 4, S5-01. Extends [reopened skill decisions](0065-reopened-skill-decisions.md). Local desktop candidate.

## Decision and learner experience

Previously the Classroom menu checked the personal instructions but inserted only a handle. The first worker could read an edit that appeared after selection. Keep the native handle and normal message text. Bind each reviewed personal selection to its specific draft and check it again on both opening and follow-up messages. A later selection in a different window must never replace it.

- The launch panel and workbench composer each own a small map for their current draft. Repeated handles resolve once. Removing a handle drops its decision. Re-selecting replaces only that choice. Ordinary messages and built-ins keep their native request shape.
- The first-message path, existing-course attachment and follow-ups carry only the selected IDs and version digests alongside the normal request. The session, transcript, exported prompt and model text do not gain any picker metadata.
- At submission, the server resolves the authenticated owner's current catalog. It compares the gateway version against the same personal row that the native loader wraps for the agent, including a distinct title. The original tokenizer determines which skills are actually requested. Unknown, changed, hidden, duplicated or removed picked identities return a conflict. An unselected handle supplied only as metadata cannot activate a skill.
- Directly typed handles, launch links and clients without a picker have no earlier decision to compare. For these, record the available personal version at submission. Preserve the native handling of unknown text, built-ins and confirmed deletions. A draft restored from plain text without its in-memory choices also uses this rule.

## Before commit and during execution

The generated local host binds an asynchronous context only around the two native store writes. It uses the store's existing before-commit callbacks for session creation and user messages, including messages sent while an agent is running. The hook takes the actual owner, session and sequence from the store. A changed owner or failed receipt write vetoes the transaction. Existing URL registration, material attachment, source rules, notifications, lease checks and recovery stay in place. No upstream repository files, database schema or skill storage are changed.

Opening prompts use sequence zero. A durable follow-up or opening message with materials uses its native sequence. A replacement worker restores the same private digests before agent construction. A running worker rechecks after the active message changes, as well as at the existing tool, model and resumption boundaries. An accepted edit on a different device cannot silently replace an earlier queued decision. A new request may select current instructions. Receipt storage follows the existing private Classroom volume and backup policy.

The filesystem and PostgreSQL are separate. A later transaction failure can leave an unused receipt. Conflicting or partial receipts stop reuse. No automatic cleanup or rollback deletion has been added. Multiple workers need the same durable receipt directory. Native personal instructions do not grant package execution, filesystem or network access.

## Disconnected delivery

Extend the existing Partner delivery check to the Slack event's own message timestamp and Microsoft Teams activity ID. A thread or conversation identifier is never a message identifier. Ignore inherited routing IDs on scheduled reminders so two firings cannot be mistaken for retries. Stable deliveries are checked against the original owner scope and available instruction versions. Without a stable event identifier a live queued object remains protected, but a newly created object after process loss cannot be correlated reliably. This work does not provide external delivery guarantees.

## Evidence and limits

The [handoff](../STATUS.md) separates deterministic worker checks, independent browser contexts, connected synthetic installations and external acceptance. Tests cover partial selection, concurrent requests, stale edits, deletion and recreation, disconnect before the first worker, worker takeover, cold restore and fallback. No personal account, outside provider or channel is used for testing.

Keep S5-01 open for the outstanding shared permission and version checks across native entry points. Check native workspace, assigned and inherited layers alongside direct clients, combined skill and material restrictions and queued work without reliable IDs. Preserve the original teaching workflows before expanding Hub management.
