# ADR 0027 — Generated lessons, structured documents and edition recovery

**18 December 2026 · Private candidates.** This extends [verified passages](0026-verified-study-passages.md) and [resumable document evidence](0024-resumable-pdf-evidence.md). Keep the original stores and the existing per-grant index format. Use a distinct parser identifier for each changed projection. A checkpoint made with a different projection cannot safely supply offsets. No bulk migration or cleanup of an earlier candidate is authorized.

## Lesson reuse

Use Classroom’s saved stage as the source, including when a job has saved only some scenes. A resumed generator may change the edition even when an existing scene stays identical. A search or citation must reauthorize the current manifest and ordered scene identities. Index only the saved content of the selected edition. Availability of every saved scene makes the index current for that snapshot. It says nothing about whether the generator has finished.

Add the learner-facing whiteboard drawings to the existing static projection in action order. Include visible text, mathematical notation, table rows and literal code. Exclude grading keys, editor instructions, interactive payloads and private prompts. Never run the code. The text follows drawing actions. Later edits can change the final board.

Keep a twelve-scene maximum and the four MiB response limit. When the metadata reader reports an oversized response, bisect the requested IDs and reassemble in requested order under a shared projection budget. Reject a single oversized scene. Reject bad membership, authorization failures or an edition change immediately. Verify the source again before returning text.

## Document handling

- New eligible Word imports go through the native safe reader and equation renderer. Preserve exact nonempty native paragraph order, then add heading hierarchy, table rows, cell boundaries and referenced footnotes and endnotes. Keep captions as text. Use native output unchanged when structure cannot be reconciled, when a required part is missing or when native media or anchors would move. Keep the existing extractor field to distinguish enhanced imports. Duplicates retain their saved units. Explicit refresh of a legacy document uses its original extraction. Preserve the native refusal when the original file is unavailable.
- For PDFs, try column order only on unrotated pages with sustained overlapping prose, a clear gutter, distinct margins and matching token counts. Preserve spanning headers and footers. Retain the native fallback for ambiguous layout. With the existing English OCR assets, a short text header over a large scan can use image-layer recognition. Accept only additional text that retains the digital header and fits the page budget. Keep the OCR marker on recovered text. Empty pages retain the explicit retry path. Unrecognized images and arbitrary complex layouts still require review against the original.
- The parser versions for saved scenes, original DOCX files and PDFs advance separately. Already saved Reading text stays authoritative. Keep the current permissions, source identity, original file storage, annotation and bookmark rules.

## Recovery

Recheck native Reading manifests and Book revisions and stale-page membership before committing a unit and before returning a result. A revision conflict leaves the in-flight unit uncommitted. Keep the earlier partition isolated. Never attach an old citation to another edition on the strength of matching quote text.

Before resuming, check the page count, endpoints, cursor and job identity. A readable SQLite database may still be missing rows. For each page being cited or embedded check row IDs, unit, offsets, reconstructed characters and fingerprint. Bind embedding scope to row IDs and recheck the native version after provider work. Keep checks local to the requested units. The metadata check alone cannot certify unvisited text. A detected damaged index uses the existing review and rebuild path. Never silently remove, rewrite or send damaged passages. Rebuilding remains a learner decision.

## Verification boundary

The local generator fixture uses separate processes, a temporary PostgreSQL database and synthetic model responses. Transfer the two saved snapshots through the authenticated native stage API in a separate disposable installation. Only the parent stage ID changes for the new store. This tests real generator persistence, Library reuse and service restart. It leaves continuous generation under a connected provider and answer-level evidence in both engines for separate acceptance.
