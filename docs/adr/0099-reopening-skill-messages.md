# 0099 · Reopening interrupted skill messages

24 December 2026 · Private candidate · Work 4 · S5-01 and partial S5-02. Extends [retrying a skill message](0098-retrying-skill-messages.md).

## Chat

A failed message can remain on screen after another tab has edited, replaced, discarded or delivered it. Filter recovered records by the conversation's workspace. Before retry, edit or tail resend, compare the selected session, recovery owner, current workspace, unsent message, saved command and original submission ID. Repeat the checks after waiting on files or permission decisions. A changed record requires reopening the conversation. Preserve the native in-memory fallback for an unsaved draft. An incomplete cross-tab record still requires review.

Reuse embedded file bytes. For a native attachment link without bytes, check its scoped path with a one-byte range request, cancel the response body and refuse redirects. An unavailable file requires reattachment. A transient failure keeps the draft for another attempt. The check never contacts a third-party file host. Native submission replacement and permission checks still decide acceptance.

## Classroom

A read-only lookup on the original sessions route accepts an opaque delivery ID. Match its owner-scoped claim and receipt against current visible conversations. Return only the matching conversation ID on success. A claim with no verifiable receipt is uncertain. Keep the existing list response when the header is absent. A missing receipt never authorizes a send. No automatic replay, permission grants or changes to the learner's saved work.

The personal installation shares opaque attempt IDs and timestamps indexed by owner context, workspace, destination and a digest of the complete request. Each submitting tab retains its own reference so opening a confirmed conversation elsewhere cannot turn Retry into a new submission. Use a short browser lock for choosing an attempt when available. Server admission stays authoritative. A change to a file, destination, question or selection produces a separate request. A Dismiss action clears a reminder. It cannot cancel an accepted job.

Where browser storage allows, keep up to 65,536 UTF-16 code units of the serialized request in the submitting tab's session storage. This includes text, material references and selected versions. File contents stay with their existing owners. Other tabs can check delivery using shared references. A new tab does not need the message text. Browsers can clone session storage when duplicating a tab. References expire on access after seven days. The legacy session key remains readable in General. If shared storage is blocked, retain the previous tab-only fallback. Shared-account installations without a personal draft context use memory for attempts.

Only offer a restore in an empty composer for an eligible matching request in the original tab. Recheck the owner, destination, saved request, current editor and receipt before restoring. Recheck each referenced material in its owner's library. A missing file requires a second, explicit choice before restoring the surviving set. A connection error or denied read never counts as permission to omit a file. Restore native skill handles and original version pins for review. Keep complex course and slide bindings on their original native paths. The original owner and worker checks still apply at send time.

## Evidence and limits

See the [Work 4 handoff](../STATUS.md) for executable checks. The browser cases use isolated installations and disposable files. Separate account and workspace keys are also exercised with controlled storage. No guarantee of recovery after browser data is removed or of visibility on a different physical device. A process loss between claim and receipt still requires reconciliation. This change introduces no service, database migration or new screen.
