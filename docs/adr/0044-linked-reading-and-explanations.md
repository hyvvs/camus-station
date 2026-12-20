# 0044 · Linked reading and explanations

20 December 2026 · Private Work 3B candidate. Extends [0043](0043-chapter-retrieval-and-cross-book-evidence.md), [0042](0042-indexed-sources-and-outline-links.md) and [0026](0026-verified-study-passages.md).

## Keep the highlighted passage stable

A saved quotation can omit the sentence that explains it. Expanding the underlying saved excerpt would change the learner’s citation and could include more text in a copy than they intended.

Open the original using the existing citation identity. After verification, offer up to two ready, immediately adjacent units inside the nearest indexed heading and the original selection. A PDF without a usable outline uses the page grant. Keep unstructured, independent non-PDF units separate. An explicit reference may cross a heading within the grant only when the outline resolves it uniquely. Offer up to four of those destinations. A page’s position or an identical title in a second edition never establishes a link.

The default preview keeps up to 180 characters on each side. The reader can request 960 on each side and a single other unit’s leading or trailing 960 characters. Reopen the original on every request. Derive offered targets on the server and verify the edition, grant, destination and route again after reading another unit. The return action also rechecks access. A revoked, moved or stale destination cannot fall back to another source. Keep surrounding text transient. Copy, print, notebook and export actions keep their previous citation boundaries.

## Find the second piece of evidence

Use an unquoted explanatory question to request a section sample. Literal lookup stays separate. Each edition receives the learner’s query independently. A supporting sentence can lack the search term entirely, so inspect the immediate neighbor of a matching passage or the opening of a directly referenced section. Allow one hop from at most four original hits, within the chapter query and grant. Bound each direction to 2,400 characters. Require a textual cue and shared concept for nearby explanations, with a limited exception for direct continuations such as “This happens because”. Require a shared concept at a referenced heading. Reopen original text and compute a separate citation for each selected sentence. Count distinct inspected units, including those that yielded no supporting text.

Keep the existing eight passages per selection, sixteen overall for Chat and five short passages for Classroom. Keep the leading hit from each requested interval and preserve correction candidates during expansion. Each link points to an anchor in the same selection. Do not send file paths, passage identifiers or text from a different book as a retrieval hint. The model sees index hints and the same bounded passage payload. No additional inference call is needed.

## Distinguish references from interpretations

A verified pointer establishes where an author directs the reader. A neighboring qualification, reason or example is a reading suggestion. A shared word or the order of the passages cannot establish entailment. Chat rechecks both originals, including the direction or intervening whitespace, either side of generation. Keep the linked counterpart when the model selects an endpoint. Show the original sentences and their separate locators. Continue to show revision candidates, disagreements and coverage gaps. Reject arbitrary explanatory prose in strict mode. Outside knowledge retains the separate opt-in path.

Classroom repeats selection against the reviewed sample and permission state. Use an earlier passage’s number to ask about a verified connection when the model marks the interpretation uncertain. Preserve the existing tasks for other relationships, the editable slides, quizzes and original passage keys. A link whose endpoint does not fit the final sample cannot support a relationship.

## Limits

This design does not add a persistence format, inferred graph, model provider or upstream patch. Existing drafts and evidence remain readable. The rules target English directions and causal or example cues, with outline resolution at indexed unit granularity. Missing or ambiguous references, tacit conceptual links, unsupported heading conventions, page-internal headings and disagreements that require domain reasoning can leave evidence unlinked. Keep wider retrieval quality, real connectors, live provider evaluation and physical devices on their separate acceptance tracks.
