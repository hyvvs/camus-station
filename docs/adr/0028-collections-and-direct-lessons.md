# ADR 0028 — Native collections, renewed access checks and lesson reuse

**18 December 2026 · Private implementation.** Extends [ADR 0027](0027-generated-lessons-and-editions.md) and [the verified passage model](0026-verified-study-passages.md). No change to native records, grants, stored selection or account formats.

## Organizing materials

In Library → Search & compare, join native collection labels only to rows the current account and workspace can already list. Get Reading membership from authorized workspace tabs, lesson folders from the stage listing and folder catalogue, and file folders and renamed titles from the paged Classroom library. Keep the original filename searchable. Walk cursors only while known source IDs remain. Stop on a repeated cursor and keep originals available on a folder lookup failure.

A local filter uses the collection kind and ID. Never insert folder metadata in a saved pointer or use a label to authorize a read. Duplicate titles within a kind receive stable ordinals for the visible set. Removing a collection does not remove a document. Refresh on tab return and drop old request results on workspace changes. Keep explicit source selection and range checks.

## Authorization during work

Revalidate the session and complete selection around each operation, before sending requested lesson scenes to the worker and between split scene reads. For streamed files, recheck after eight MiB or five seconds at the next chunk, confirm byte count and withhold the final chunk until access is current. Hash verification uses the same stream checks. Reading rechecks the native assignment when loading a unit and before committing it. A denied read leaves the current unit queued.

Withdraw visible evidence on tab hide or access loss, pause automatic batches and recheck metadata on return. A folder move alone does not determine permission. Checks cannot retract material that was already sent to a provider. Active model and tool dispatch still require their own checks. Preserve the existing authorized cache partitions and the explicit local index removal control.

## Evidence fidelity

- Index a saved generated Classroom stage in place using its native identity, manifest and scene reader. Reuse never requires exporting a lesson. A missing grant or changed edition prevents reusing the proof.
- Exclude pending and absent transcripts even for a saved pointer. Distinguish chapter markers from spoken evidence. For an available local recording, append the native segment time to its scoped original URL. Treat transcript text as a transcription and let the learner check the recording.
- Reconcile new PPTX imports against the native ordered slide text and image bytes. Under the supplemental parser budget, retain otherwise dropped blank positions as gaps in coverage. Keep the native extraction on disagreement. Preserve the parser used for a prior Reading import on refresh and partition newly derived PPTX file indexes separately. Never silently migrate existing notes or offsets.
- A missing stored unit should prompt local reindexing. Keep originals intact. This is separate from recognizing and removing a blank slide.

See [the evidence and limits](../execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#native-collections-and-direct-reuse--18-december-2026).
