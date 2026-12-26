# 0041 · Printing, timed evidence and PDF reading order

20 December 2026 · Private Step 3A candidate. Extends [0037](0037-section-summaries-and-timed-evidence.md), [0039](0039-native-export-references-and-section-evidence.md) and [0040](0040-classroom-section-lessons.md).

## Print the checked original

A learner may want a passage on paper, including its source, without exposing neighboring text, a draft, lesson answers or a conversation. Use the existing saved evidence panel. **Print / PDF** prints one verified passage. **Print lesson sources** gathers the original evidence for unchanged reading slides. Both use the browser print dialog and its available PDF destinations. Keep the existing plain text, notebook, native download and original document paths.

Each request sends only an existing citation target through the signed-in workspace's guarded POST route. Reject unexpected fields. Resolve the saved reference, destination, selected edition, source grant and exact quotation again. For a lesson, check each passage independently, revisit the sources after reading other works and verify the lesson again. Keep the original passage numbers. Count edited, removed and unavailable passages as omissions. With no verified originals, stop and show the recheck action. Opening an individual original after a slide edit is still possible and carries the change notice. Model permission and access to read a source remain separate.

Construct the printable document in a temporary frame using text nodes. The only copied fields are the checked quotation, locator, edition, Camus reference, applicable warnings and passage number. Skip hidden views and abort when the action is unmounted. Remove the frame after printing or on a timeout if the host omits the print event. A saved PDF or physical copy keeps its text after access ends. Opening the reference checks current access again. No provider, system printer or desktop control is required for the automated proof. The test captures the frame at the print boundary and asks headless Chromium to produce a PDF with the same markup.

## Preserve timing as supplied

Use the authorized unit's media fragment. Accept valid starts and strictly increasing ranges with up to six decimal places. Distinguish transcribed speech, captions, subtitles, markers without speech and other media. Do not invent a duration when the native importer stores only a start. Display elapsed time in the reader, and use hours, minutes and seconds for portable locators. Local playback still starts at the original seek point. Never send a supplied URL to the browser. Confirm cue information against native verification before emitting evidence.

Keep the reference and edition in the existing export paths. Include the cue in text, notebook notes, printable evidence and the existing Classroom export locators, including presentation notes and the offline source footer. Restrict timing in the native clients to the fixed labels and numeric grammar. A missing timestamp remains unknown. Preserve the native editor, quizzes, original media, existing save formats and earlier citations.

## Keep cell and diagram labels together

Digital PDF line order can interleave neighboring multiline labels. For new indexing, use unrotated word centers, stroked horizontal and vertical borders, and closed rectangular outlines to group text. Combine adjoining strokes. A word must fit a complete cell. Order rows by top edge, group wrapped text inside its own box and keep tab positions for observed column starts. Anchor a merged label once. Keep prose and captions outside each isolated band. Reuse the column reader for surrounding text.

Reject ambiguous bands with side text, overlapping cells, partial geometry, right-to-left script, excessive complexity, token loss or duplication. Retain the previous native text and column fallback. Bound path items, word and edge comparisons, cells, bands, columns and final text bytes. Preserve existing indexes. A rebuilt page with new offsets must still pass the original citation checks.

This recovers boxed labels and their visual order. It does not infer a process direction, chart data, arrow meaning, merged header hierarchy or image content. Scanned grids, unboxed figures, mixed scripts, complex nesting and unrelated margin notes still need separate evaluation. The tests use synthetic publications, a local recording and isolated browser downloads. Physical print devices, OS-specific dialogs, external transcription and installed acceptance remain separate.
