# 0101 · Concurrent draft recovery

26 December 2026 · Work 4 · S5-01 and partial S5-02 · Extends [0100](0100-course-message-recovery.md)

## Which draft wins

An unresolved Classroom skill message belongs to its original owner, workspace, destination and attempt. Prefer the newest reminder in the submitting tab, then check the shared reminders. A second tab can inspect delivery without receiving the original question or files. Dismissing another attempt leaves this one intact.

Compare the editor revision throughout restoration. Typing and erasing text counts as an edit. Changing courses, slides or attachments also invalidates a delayed restore. Recheck the target and current owner before applying anything. A late acknowledgement clears the workbench question only while the same edit and course selection are still present. Normal native attachment and slide settlement continues.

## Partial saves and independent clients

When a protected question references a course, try to save a digest of its owner-visible revision manifest alongside the original tab copy. The digest includes each referenced course and its scene identifiers, order and revisions. No course contents or extra identifiers go into shared storage. Discard the digest with its attempt. Initial capture is best effort with a 2.5 second timeout. An old draft or unavailable storage can lack a pin. In that case current title, selection, snapshot and consistency checks still apply, but they cannot identify every historical edit.

Before restoring, read fresh manifests, then the documents and then the manifests again. Refuse mismatched scene membership, order, a partial outline or a concurrent change during this read. A new blank course may legitimately have no scenes and an empty outline. A changed original revision, withdrawn course or changed slide requires explicit reselection. Keep the question and surviving files available through the existing review controls. These checks protect restoration. They do not freeze a document after it is restored or sync draft text across devices.

## Interruptions before and after the first write

A new protected claim creates one digest-only ticket on the existing private volume. Only an exact retry can enter under the same claim after current admission checks. Before the first native session creation, material binding or message write, acquire the exclusive started file and consume the ticket. All later operations in that request share the same admission. Use exclusive creation because racing renames to the same target can all succeed on Windows.

A delivery lookup is read-only. An unused ticket allows draft review. It never schedules a job. After the first possible write, only the saved receipt or the exact committed evidence in 0100 confirms delivery. A pre-ticket crash, a consumed ticket with no durable evidence, a rollback or a legacy claim can remain unconfirmed. Keep the draft and require conversation review. A timeout alone cannot justify sending again.

## Scope

No document, skill, job or message schema changes. The private ticket and browser digest are optional recovery metadata. No new screen, provider call, permission grant or automatic retry. See the [handoff](../STATUS.md) for reproduction, limitations and the independent-client test.
