# 0029 · Bind evidence reads to an explicit native destination

**19 December 2026 · Accepted for private Work 3A candidates**

## Context

A learner can open an entire book in the Library but restrict one conversation to two pages. A second chat or a lesson can have different rules. A valid citation proves neither current permission nor the destination of a later request. The Library needs to keep its normal full-document controls.

## Decision

- Keep the existing authenticated selection and revision as the authority. Allow a read-only evidence operation for one exact source in that selection. Require an explicit existing conversation and workspace, Classroom session or saved lesson. Resolve the destination through the original engine. A conversation selection stays in that conversation. A session-specific Classroom material stays in its own session. An explicit workspace selection can supply a lesson or conversation.
- Open a short-lived scope for an inclusive unit range, source identity, edition, indexed digest, mode and destination. Keep a maximum of 256 opaque handles, each with a fingerprint and a 15-minute monotonic deadline. The fingerprint includes the authenticated session, ordered source proof and resolved destination. No text goes into this map. Eviction, service restart or a different worker requires recapture. Store no additional fields in the vault or either native database.
- Require fresh native authorization on both sides of each request and during long transfers. Allow only status at open, bounded keyword search and verification. Check the original digest on verification. Return only source excerpts, exact locators and in-range coverage. Drop neighboring page text, headings and whole-document diagnostics. Reject mismatched or out-of-range results together. A range can have complete coverage before the entire book is indexed.
- Both modes use the same source reader. Outside knowledge requires a separately identified path with its own permission checks. The reader cannot fetch outside material, authorize tools or issue a model request. Do not equate exact quotation checks with factual entailment. Do not route a restricted turn to an adapter until it can enforce all operations. Existing unrestricted features remain unchanged.
- For mixed scans, consider the covered area of up to 64 image rectangles, counting overlaps once. Preserve all original words in order before accepting richer OCR. Normalize rotation only in the worker's temporary view and restore it even on failure. Use a distinct PDF parser cache identity. Old derivatives and originals remain untouched. Existing caches from an earlier parser can require reindexing.

## Verification and limits

The connected test runs the pinned generation engine against its temporary Classroom database with deterministic service responses. The PG client uses the standard input and output of a temporary Node process in the verified test Classroom container. This leaves both engine networks internal and requires no published database port. The production deployment is unchanged. No generated stage is copied into another database for this check.

See [connected checks and open work](../execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#connected-sources-and-scoped-evidence--19-december-2026). This decision covers source evidence reads. Per-turn enforcement still requires integration at native tool, memory, agent, generation and output boundaries. A client-supplied mode or ordinary Library search is insufficient there.
