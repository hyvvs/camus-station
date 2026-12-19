# 0034 · Renewing a lesson and connecting a collection to one conversation

19 December 2026 · Private Step 3A candidate. Extends [0033](0033-interrupted-lessons-and-memory.md). The installed app remains on its existing build.

## Resume the existing lesson

When the classroom worker asks to start a guided course, the gateway records the native run ID against the owner and the stage from which it was requested. The encrypted vault retains the original locator, edition, page, quote hash, selected offsets, gap positions, plan digest, model stamp and ticket digest. The gateway discards the raw ticket and the in-memory permission when the request ends. The recovery record contains no passage text, model output, question or model credential.

An interrupted worker can take over under a still valid grant. After loss of the gateway there is no grant to inherit. The replacement worker pauses. Open **Study a passage** on the original lesson to review its interrupted draft. Dismissing a recovery link only forgets that link. It leaves the Classroom document and source intact.

The learner sees the exact passage, edition, current model and number of saved scenes. A five-minute review binds the current session, original locator and native state. Confirmation reopens the original, reconstructs the plan using the saved positions, verifies the plan digest and checks the contents of existing scenes. A change to the original, provider or draft requires fresh review. Another chat, another stage, dismissal and simultaneous renewals cannot redeem that review. The permission is held for this run and revoked from the live worker map in a finally block.

Use the original idempotent retry command on a paused run. A completed run whose response was lost only needs validation. Never create a second stage or call the model again to resume. After the final document passes the ordinary checks, enable discussion for the resulting lesson and forget the recovery link. A lost response before a run is committed may leave an unusable link. It is safe to dismiss. Recovery applies to drafts created with this build.

## Keep a collection local to a chat

Use the existing saved native conversation, composer, turn worker, cancellation, transcript and Memory exclusion. Selecting a source elsewhere never changes the collection. Editing a range, changing order or adding a source leaves the prior selection in place until the learner confirms the replacement. Disconnecting leaves the originals and prior messages alone. The server checks the previous handle before swapping it.

Use existing scoped pointers for indexed Books, Library files, Reading, notebooks, eligible classroom materials and saved lessons. The first implementation allows one to eight distinct originals per conversation, one inclusive range per original. The bound is a per-question cost limit. It does not limit Library size or the number of pages in a book. A native folder can help find an item. Future additions to that folder never receive permission automatically.

The learner reviews the order, labels, editions, boundaries, model, persistence and source mode. Labels aid navigation. Only engine identity, workspace, edition and content checks authorize use. Remembering the selection is optional. Only the encrypted locator list and display metadata persist with its model stamp and binding digest. A fresh process reacquires each permission. Failure of any member stops delivery. No silent reduction to the remaining members, ordinary chat or another edition.

For each text question, use local keyword search inside each range. A quoted phrase requests an exact match. Send at most two matched excerpts per source to one approved Chat model, with the question and numerical passage references. Exclude titles, internal identifiers, unrelated history, other tools and Memory. Confirm each quotation against its original before dispatch and after the model returns. Require an exact substring from the claimed result for each answer. Mark partial coverage and separate optional outside explanations. Claims about a whole book, independent multi-source synthesis, direct registered Knowledge retrieval and a collection-bound Classroom planner still require separate acceptance.
