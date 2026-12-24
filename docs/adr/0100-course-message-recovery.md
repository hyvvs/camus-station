# 0100 · Recovering course and slide messages

24 December 2026 · Private candidate · Work 4 · S5-01 and partial S5-02. Extends [reopening interrupted skill messages](0099-reopening-skill-messages.md).

## An existing course uses two requests

The first action opens a native idle conversation. The second delivers the learner's question. Keep those IDs separate. Before opening the conversation, record an attempt for the question under the personal owner context, current workspace and course. Its identity includes the original text, ordered material IDs, course and element references and skill decisions. Pass the original skill choices through both calls. Only the second request confirms the question. Reusing the idle room alone cannot settle it.

Check for a different workspace, account or pending attempt before handing over the message. Keep the existing worker authorization checks and the native course and reference checks. A delivery check never starts a job.

## Restore into an empty composer

In the original tab the composer can accept the draft if empty or if it still contains just the automatic mention for this course. Keep a newer draft, uploaded file, manual course selection or slide pick intact. Read each referenced course from the owner's document route. Require its exact ID and the original title before rebuilding an unambiguous inline mention. For slide elements compare scene, element ID, element type and the native text snapshot. These checks cover the selection. They do not compare whole documents. Text snapshots are bounded and non-text elements may lack them.

A changed or unavailable target requires review. Interactive selectors require a fresh selection because a saved document cannot authenticate a live embedded target. Offer **Restore without references** to keep the wording, skill choices and available files for review. A missing file still needs explicit confirmation. A transient lookup failure leaves the recovery request intact. Never edit a course from the recovery control.

## Quota pressure

The submitting tab first attempts a direct session copy. If that fails or the serialized payload exceeds 160,000 code units, try browser gzip compression. Limit the source and expanded copy to 700,000 code units to accommodate JSON escaping around the native 100,000 character question. Validate the original request digest after decompression. No unrelated data is evicted. Shared storage holds only opaque IDs, timestamps and digest keys. A full shared area can still use the original tab's space. If the tab cannot hold a copy, keep the current editor and warn the learner to copy the draft before leaving after an uncertain send. This is temporary recovery, subject to the existing seven-day reference lifetime and browser storage availability.

## Several editors on the same host

A Classroom tab can keep an owner feed, conversation and course updates open together. Reopening the same job with other drafts open could leave the course document, manifest and navigation waiting behind live HTTP responses. The local HTTP adapter uses four origin-wide Web Locks for Classroom streams. Requests for an available slot race, then the winner cancels the other waits. Every six seconds a holder checks for contention. If a reader is waiting, the existing client reconnects from its native event cursor and refreshes owner or course state as usual. Closing the reader cancels a queued wait. On a full navigation the old page releases its reads before the new request needs a connection. If navigation is cancelled the native client reconnects with its saved cursor. No lesson or generation request is stopped by rotation.

Only slot numbers are shared. Browsers without lock coordination and HTTPS sites use the native connection path. During contention some live updates can arrive later. The composer, navigation and delivery checks do not wait for a stream slot.

## A service interruption after commit

A private hook records only digests of the native session and, for messages, the server-generated client request ID. The hook runs inside the existing native transaction. The candidate may survive a rollback. A missing final receipt resolves only against a currently visible committed session and, when needed, the exact user message event. Read events in pages from that session only. A matching question, title, timestamp, reused sequence or idle room is insufficient proof. An exact retry goes through the same admission checks and cannot schedule another run under the claim.

The native schema and event format remain unchanged. No pending record grants data access or permission to execute a skill. Legacy attempts without a surviving receipt or witness remain uncertain. See the [handoff](../STATUS.md) for controlled interruptions, restoration and limits.
