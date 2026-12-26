# 0039 · Native export references and section evidence

19 December 2026 · Private Step 3A candidate. Extends [0038](0038-connected-knowledge-and-citation-copies.md) and [0037](0037-section-summaries-and-timed-evidence.md).

## Match the slide the learner actually exports

A user can edit in memory, reorder a lesson, lose access to one original, or export a lesson without narration. The saved source association by itself cannot certify the current slide. The native script exporter also drops silent slides.

In a source-bearing export, send only the stage ID and up to five scene IDs with hashes of their serialized ID, type, content, actions and title. Require the current owner, workspace permission and saved edition. Match against the stored lesson claims and live stage. Accept one additional representation calculated on the server for legacy slides that the native editor opens with `schemaVersion` set to 1. This covers the editor's existing read-time migration only. A changed title, action, field, newer schema or edited content cannot use that exception. The client also checks the snapshot again after the response.

Check source access and the exact passage for each eligible slide. Recheck earlier claims after other sources are read and confirm the lesson state before returning. A changed or unavailable original contributes no new reference. The server returns the original quotation, unit, character, edition, OCR flag and an owner-scoped code for each verified claim. The code only points back to the original claim. Looking it up in Search & compare rechecks the saved work and source access. It conveys no model permission. Downloads and saved notes remain independent user copies. Removing an original cannot retract copies already made.

## Keep the native download controls

Pin the supported native source files at compile time. Review upstream drift explicitly. Apply the following additions only in the integrated Camus shell.

- Keep native narration. In Markdown and Word, use the verified excerpt for a silent reading slide and attach the location. Encode markup in added Markdown quotations. A lesson without eligible slides retains its native behavior.
- Add a locator to the corresponding PowerPoint speaker notes, including decks in resource packs. Leave quiz answers out of placeholder notes. Keep the Classroom ZIP manifest and files intact and add an ordered text index alongside them.
- Use the existing source footer in the offline HTML copy. Preserve the native player, original lesson, media and interactive content.
- A saved notebook passage already carries its code and fenced source excerpt. Use the existing whole-notebook Markdown export. A code in an older copy can cease to resolve. Codes explicitly copied into Word or a flashcard remain ordinary text. No automatic attribution is added to free-form notes.
- If verification fails, warn and preserve the ordinary export behavior. Never recertify learner edits, infer a source from similar content or fabricate missing narration. The slide's own text, including any earlier printed location, remains learner content.

When the learner pastes a whole locator, exclude the labeled edition fingerprint before checking for exactly one reference. Keep rejecting multiple references. Reveal the highlighted passage inside the current dialog while retaining keyboard focus. A late reply should leave a learner working in a different control alone.

## Preserve evidence in difficult documents

Measure continuous gutters in unrotated PDF coordinates using substantial prose blocks. Require at least two blocks per column and sustained vertical overlap. Handle isolated centered labels between column bands. Keep the original reading order when confidence is inadequate. Verify the token multiset and byte ceiling before accepting the reordering. No existing derivative or original is rewritten.

After ordinary topic retrieval, use bounded FTS lookups for opposing language in the authorized range. Require a real seed passage, one matching topic concept, another shared concept and compatible opposite directions. Inspect at most three distinct directions and focus sets, with at most 96 rows per lookup inside the existing deadline. Retain both quotations within the existing evidence budget even when a model picks only one. Show an omitted passage for review. Only a validated relation between two model-selected quotes can produce a possible disagreement label. This English vocabulary is intentionally limited. It does not infer general semantic equivalence, causality or whether a finding is correct.

## Scope

No new dependency, credentials, background model call, source authority, data migration, upstream patch or Home control. Home continues to open the existing Library and saved sessions. Native downloads stay with the lesson or notebook. Unlinked legacy work, arbitrary edited slides and imported copies receive no automatic reassignment. A physical-device review, representative publications and complete whole-work lesson synthesis remain open.
