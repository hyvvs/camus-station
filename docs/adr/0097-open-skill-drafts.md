# 0097 · Skill changes in open drafts

24 December 2026 · Private candidate · Work 4 · S5-01 and partial S5-02. Extends [switch recovery](0096-skill-switch-recovery.md).

## After adding a skill

An unfinished launch form already keeps the original version and fields. After the user chooses **Add to draft**, the native composer owns the text and selections. That second state also needs to survive a change from another tab.

Check the selected activation against the owner's current catalog. Reuse the existing focus, visibility, reconnect, periodic and skill change notifications. Chat subscribes for a selected package. Both Classroom composers use their existing shared catalog. A visible tab may receive a change while the menu is closed. No check sends the draft or changes a grant.

The active catalog supplies display names. If a package disappears, derive the short name from its handle for display only. Match on the complete activation identifier. Preserve native skill names and the original submission format. Approval of a staged update, rollback or reinstall never retargets an older draft.

## When access is missing

Keep the existing editor and stop control usable. Before clearing text or starting a job, hold normal submission while a selected package is missing or still being checked. Distinguish a failed lookup from confirmed absence. An inline action lets the user take the unavailable selection out of the draft. It does not uninstall a package or alter a saved reply.

Chat filters only those skill IDs through its own resource change callback. Retain every other choice, including the review pins. Classroom matches complete slash tokens by the same whitespace boundaries as admission. Leave the other tokens, mentions, punctuation and line breaks intact. Use the existing editor's replacement and mention handlers.

## Limits and checks

This check can prevent a known stale selection from clearing a draft. The service and workers remain authoritative if access changes later. The composer does not queue, retry or send automatically. No model input or package instructions enter a new persistent store.

For the next check, delay admission until permission changes on a second client. In Chat, follow the pending submission through `ChatStateAdapter` and the existing submission error in `ChatWorkspace`. In Classroom, check the restore branch in `WorkbenchChat.send` with a newer unsent message already in the box. In each case preserve the original question, attachment references and later edits separately. A retry must respect a fresh choice and a lost acknowledgement must not cause another job.

In the private restore rehearsal, leave a form and two selected drafts open, switch versions, roll back and approve again, launch with the new activation, withdraw permissions, remove and reinstall disabled. At each change, reject the old selection and read back owner-saved example text from each destination. Check the removal action at 320, 390 and 1440 pixels. Separately exercise replacement during a paused or reopened Chat turn and a disconnected Classroom worker. See the [handoff](../STATUS.md) for results and limits.
