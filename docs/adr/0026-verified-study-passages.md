# ADR 0026 — Native notes, saved lessons and verified passage pairs

**18 December 2026 · Private candidates.** This extends [scoped evidence](0025-native-document-comparison.md) and [resumable extraction](0024-resumable-pdf-evidence.md). The existing Library panel owns the temporary comparison. The learner’s original files, grants, preferences, chat selection and teaching profile retain their existing authorities.

## Source boundaries

- A notebook belongs to the selected workspace. Bind the catalog ID, update time and record count. Load the selected notebook in read-only mode and bind the actual ordered record IDs, titles, types and saved responses to the derivative. The text is a saved note that may contain generated content. Exclude summaries, request metadata and the original question from the body. A record link returns to the native notebook.
- A saved lesson belongs to Classroom. Reopen its authorized manifest and bind its revision and ordered scene IDs, positions and revisions. The page worker asks for a bounded set of scenes by ordinal. The gateway authorizes those IDs, checks the returned membership and stage and rechecks the manifest. The first request never sends an arbitrary client-provided scene or URL to the worker. Classroom receives its own credentials only.
- Read static slide text, visible shape text, image captions, table cells, literal formulas, questions and speech. Do not execute interactive HTML or index grading keys, explanations or private scene metadata. A scene without usable text stays unavailable. A verified excerpt reopens its actual projected scene and checks its fingerprint. Preserve the scene ID and return to the original lesson. Classroom still owns playback, assessments and editing.

## Evidence and comparisons

Keep the selected bounds in every lookup, page read, embedding operation and citation. For long ranges, distribute ranked matches over up to eight intervals. Prefer recorded chapter boundaries when the outline covers the range well. Use physical unit ranges otherwise. Keywords use local full-text ranking and optional vectors use the configured native embedding binding. A quoted phrase uses local text, including adjacent passage chunks of the same unit. The returned quotation always preserves the indexed characters.

Page mentions are navigation suggestions. Use unique labels within the authorized range, or physical numbers on unlabeled pages. Only available pages may be suggested. Loading a neighboring unit or page mention goes through a new source check. Returning to the original passage repeats citation verification.

Require one selected hit per edition before verifying a pair. Reauthorize both sides around verification. Check revision, source and edition identity, range, citation ID, offsets and Unicode text. Discard both on failure and discard the surrounding page after checking the quote. Changing the query, range or sources, or hiding the tab clears evidence. The two excerpts help the learner compare sources directly. A claim about their agreement or contradiction would require its own evidence check.

## Storage recovery

The native document cache is disposable. Parser revisions isolate changes to extraction. Existing original formats and stored learner data do not change. The Library can review the byte count for the currently authorized edition and request explicit removal of that index. Bind confirmation to the edition directory and file identities, sizes and timestamps. Reject a changed review, symlink or active lease. Serialize cleanup with the writer and remove only the enumerated derivative files. A new search index and any paid embeddings require separate user actions. No automatic reclamation of older editions or other users’ indexes occurs.

## Limits

Large scene responses retain the gateway metadata ceiling. Long notes and chapters retain the unit budget. Keyword and vector results are samples, even at full indexing coverage. A human can inspect the original to check OCR and layout. Neither a successfully checked pair nor a page mention proves a generated answer. Source enforcement and claim verification during native Chat and Classroom execution remain separate acceptance work.
