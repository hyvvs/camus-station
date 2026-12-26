# 0060 · Correcting Memory and Mastery in another session

21 December 2026 · Work 3C · Private integration branch. Extends [0047](0047-learner-evidence-review.md), [0055](0055-corrections-during-active-study.md) and [0059](0059-stated-goals-and-practice-help.md).

## Authority and privacy

A learner can edit native Memory, revise an assessment or change a teaching preference. Each has a separate owner and history. Treating every change as a profile write would allow a note to change an explicit preference, or a pause to block a legitimate correction to a document. Keep free-form Memory content out of the Camus teaching profile, observations and recommendation prompts. Opening Memory does not enable personalization. Conversely, guidance and practice never write a Memory file or change a grade. Preserve the native Memory tools and their existing permissions. The teaching switch controls Camus personalization. Native Memory has its own settings.

These checks cover independent sessions using one workspace service. Separate installations do not acquire a synchronization service. Classroom attempts remain in the originating native store. Verifying a result on another device requires that the original evidence is available there. Never infer a missing result or upload answers to create a match.

## Saving a correction

The original workbench fetched a whole Markdown file, then replaced it on save. A second editor could undo a correction or bring back forgotten text. For the integrated L2 and L3 workbench, use the additional authenticated GET and PUT at `/api/memory/doc/{layer}/{key}/checked`. Keep the native learning guard, local desktop scope, enabled module and allowed document keys. Read the current request's native path. Return its content and a comparison value bound to the path and text with caching disabled. Never log the body or comparison value.

Under the original store's per-file lock, compare the supplied revision, use the same atomic writer and read the saved text back. A mismatch returns 409 and makes no edit. Keep the existing raw draft open, display the saved version as plain text and require explicit review before another save. Cancel returns to the saved document. A failed check offers a read retry. Never retry a write automatically. An active editor can refresh after a Memory job without replacing an unfinished draft. Keep original line numbers, rendering, citations, job controls and provisioning.

The lock covers the single native API process used by the desktop stack. Other programs or multiple independent writers to the same filesystem need their own coordination. Original API clients can still write unconditionally. The next checked save detects a changed file. This is a content comparison, so an identical restoration is equivalent. No counter, history file or schema change is required.

## Checking live evidence

The existing settings signal watches owner revisions. A corrected native path, a voided answer or an earlier Classroom attempt can change without any write to those settings. Keep the 12-second shared preference check. While a private review is visible, check native evidence every 30 seconds in addition to the existing action, return, time and consent checks.

- Match the version in the scoped suggestion with the preceding state read and the current objective. Check review timing, the quiz version and the fingerprint again before accepting a preference. Expire changed suggestions without recording a decline. Refresh open path controls when a native request changes.
- Recheck the consent window before opening history and again before using the comparison. Recompute the same exercise using the pinned question. Keep an answer and its temporary help through a clean check. Close a superseded comparison so a former answer cannot attach to a different question. Hide unavailable evidence and allow a fresh check. Never include a private draft in the request.
- Continue to check explicit writes at the service. Observing a change grants no write permission. Disabled destinations return the switch state without opening their private path profile. Standalone manual edits and original history remain available.

## Rollback and limits

Deploy or revert the shell, gateway and native wrapper together. Original Markdown, grades, quiz records, exclusions and teaching choices remain readable with their existing formats. Preserve current backups. There is no new dependency or upstream source patch. The reviewed-observation proposal, ordinary chat participation, automatic Classroom result writeback, external tests, installation and distribution are separate decisions. See [acceptance and handoff](../STATUS.md).
