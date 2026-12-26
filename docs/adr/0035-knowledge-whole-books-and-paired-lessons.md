# 0035 · Knowledge originals, whole books and paired lessons

19 December 2026 · Private Step 3A candidate. Extends [0034](0034-course-renewal-and-chat-collections.md). S3-01 and S6-01 remain open.

## A registered base is a collection

A learner choosing a document from Knowledge should be able to index a particular edition, search it, compare it and restrict a conversation to it. Registration alone cannot authorize an arbitrary file. A connected external resource may have no managed originals at all.

List visible bases in the existing source picker. Opening one fetches its native file list in the selected workspace. Show supported documents, including nested originals. Distinguish like-named bases. Open PDFs at the cited page and offer downloads for other formats. A base with no supported originals refers the learner back to Knowledge. Its other query and management features remain available there.

A Knowledge document uses the existing scoped pointer contract, with kind `knowledge-document` and two opaque components derived from the exact registered ID and relative file name. These identify a candidate. They never confer access. Resolve the current workspace, registration and visible file on each operation. Reject missing, ambiguous or unavailable entries and invalid path segments. Construct the download route only from current server listings. Keep display names and raw paths out of resolution proofs and model input.

Use file size and modification time to detect metadata changes without invalidating a whole collection for an unrelated addition. The metadata cannot establish content identity. Use the existing authenticated streaming, byte count and hash checks, local index, edition review and citation verification. A rename requires reselection. No originals move. No external connector or embedding request starts from opening a collection.

## Spread a bounded evidence budget across books

Native search already uses chapter boundaries when available and equal regions for sparse outlines. It ranks within the authorized range, returns at most eight different pages and reports searchable coverage. Previously Chat retained only two hits per work, even for one long book.

Keep the highest-ranked candidate and prioritize distant candidates within long ranges. Allocate one slot per source in turn. Redistribute unused slots up to eight per work and sixteen in total, the existing maximum of eight works times two excerpts. Present them in source and reading order. An excerpt is bounded at 1,400 characters. Only the question and indexed text candidates go in the model's user message. The model may select up to eight exact spans. Validate the original page, character offset, range, citation and edition before dispatch and again before publishing the response. Show coverage for long ranges and warn for any incomplete range, including when no match was found.

Matching passages cannot establish that an entire work was summarized. Chat uses local keyword and exact phrase retrieval here. The separate semantic search option still requires its configured provider. Direct links from saved claims, richer navigation using section summaries and a full mixed-format retrieval benchmark remain open.

## Two independently authorized passages in Classroom

The existing comparison review can instead authorize a new lesson. Each review applies to exactly one operation, session, recipient, model, ordered pair of distinct sources, ranges, quotes and question. A comparison cannot authorize a save. Saving slides cannot authorize guided discussion. Missing support, a quotation attributed to the wrong edition or a changed source must stop generation.

Ask for one short excerpt and a missing phrase per original. Build two cited slides and a two-question quiz locally. The standard path saves a separate native lesson and reads back the new content and provenance. Never replace the starting lesson or automatically delete a draft after an uncertain write.

The optional guided path uses the original course planner, agents, checkpoints and scene store. Bind both passages together. Identify each slide's source and both references on the quiz. Keep only the two existing location records and section offsets in the private recovery record, without passage text, a model key or a reusable ticket. The new lesson retains its own saved content. Previous single-source records continue to open as before.

A reviewed recovery must reacquire both originals and reproduce the same plan before a retry. The Guide and Reader use the two verified passages under the same restriction. If either becomes inaccessible or changes, refuse the combined operation. Revoking removes future discussion access, leaving earlier scenes available. No fallback to open-ended research, memory, or unselected text is permitted.

## Evidence boundary

The connected checks use private loopback services and synthetic originals and model responses. A Windows host running the macOS configuration cannot establish native Mac behavior. Keep the hardware check, owner installation, live provider evaluation and public release separate. See [the handoff](../STATUS.md) for run identifiers and outstanding cases.
