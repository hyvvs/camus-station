# ADR 0025 — Native document locators and optional semantic comparison

**18 December 2026 · Implemented in private candidates.** Extends [the page evidence decision](0024-resumable-pdf-evidence.md) under [the learning state authorities](0020-learning-state-authorities.md). The existing native sources, workspace and model catalog remain authoritative.

## Access and source identity

Opening Search & compare explicitly chooses one or two sources. Each uses an independent Library capture in the same workspace and context revision. Before a comparison, verify both captures and their expected digests. Repeat the checks after both lookups. A failed side prevents presentation of a pair. The existing gateway checks actor, exact grant, original version and session around each operation, including semantic batches. A Library selection never updates chat attachments.

Books resolve through native access checks, then read the current revision, spine, chapter and page IDs without running the generation-aware view. Use ready public-facing text, code examples and visual descriptions. Skip hidden blocks, personal notes, assessment answers and unfinished or stale pages. Reading uses its native manifest, unit references, text and saved outline, without an in-place outline upgrade or a new transcription. A manifest digest identifies the source structure. A separate fingerprint of the returned unit guards the actual text on reopen.

Original files from Library and enabled Classroom use the authenticated original-byte route. Delegate supported non-PDF formats to Reading's extractor in a bounded child without service credentials. Discard its temporary text database at completion or cancellation. Re-fetch the same original for a later retry. The native source remains in place. Keep existing PDF row identifiers and allocate a wider range for long chapters in the new parser partitions. The disposable cache can be reconstructed without changing learner records.

## Retrieval

Keyword lookup remains local. An explicit opt-in reveals the active embedding model and the information that will leave the device if the provider is remote. Preparation and search require separate user actions. No automatic embedding at startup, upload, open or keyword search.

Use the native Knowledge embedding selection, vector-space signature, adapter, role semantics and validation. Cache normalized vectors only in the same scoped derivative as their original passage. Bind configuration confirmation to this process and provider, including credential changes. Persist no confirmation key or provider credential in the derivative. Recheck around requests and reject a changed configuration. Prevent simultaneous embedding batches for an edition, deduplicate a replayed cursor and commit only validated batches. Scope the SQL cursor before dispatch and similarity scoring.

Combine bounded cosine and keyword rankings with reciprocal rank fusion. Preserve exact passage text, coverage and citation identity per work. A result is a passage for inspection. It does not establish that a claim is supported. Preserve existing native KB backends, settings and Classroom processing. This does not yet enforce a source policy inside real chat turns or generated lessons.

## Limits

The existing 2 GiB local reserve and 1.5 GiB derivative budget apply. For standalone originals, initial extraction has a 768 MiB address limit, a 35-second timeout and a 48 MiB extracted-text limit. A native unit over 2 MiB is reported as unavailable. Indexing checkpoints start after that format's initial extraction. Existing Books and Reading sources can resume by native unit. Embedding handles up to 12 passages per request batch and labels incomplete coverage. A change of process requires a fresh model check. Some original viewers can open only the source file, while the verified passage is shown directly in Camus.

Keep external provider acceptance separate. Test with private synthetic accounts and loopback fixtures, retain personal data and avoid publishing any engine image.
