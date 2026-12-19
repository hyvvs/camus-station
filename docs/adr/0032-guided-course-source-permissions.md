# 0032 · Guided courses, comparison and passage permissions

19 December 2026 · Private Step 3A candidate. Extends [0031](0031-source-bound-chat-and-lessons.md). S3-01 remains open.

## Decision

Use the native Classroom generation runner for an explicit guided course. Keep the existing one-off exercise, simple lesson and ordinary course creation paths. Add optional persistence to a Chat passage. Let the learner ask a question about two verified passages without changing the saved selection.

## Native host

- Assemble only with `prepare_classroom_identity_context.py --source-course` in a fresh private build. Check the original bootstrap fingerprint and replace the runner launch in the build context with registration of the native host hooks and injection of the scoped services. The checked-in Classroom and Tutor trees stay unchanged. Never mix stock and guided workers on one store.
- A readiness check precedes the reviewed model request. The authenticated course endpoint accepts an opaque, single-use ticket, creates a fixed run through the native start service and redeems the ticket at admission against the gateway. Native host attributes carry only that temporary ticket. No model secret, user prompt or source text goes into the run input. The gateway holds the plan only during the request. An expired or orphaned ticket cannot restart a run.
- Restrict execution by native owner, run ID and async context. Recheck the approved provider, target, original and citation at service boundaries. Use the original outline normalization, generation state machine, checkpoints, leases, scene validation and owner document store. Execute the native spotlight tool with one authorized passage element. Suppress research, media, narration and fallback for this mode. Unrecognized services fail closed. No ordinary worker defaults are changed.
- Retain the native draft on cancellation, interruption or refusal. Check the generated scenes, actions and roster before saving a permission. This is a bounded passage course with automatic outline approval. Advanced outline editing, regeneration, resuming a paused course under renewed consent and protecting other clients still require separate work.

## Discussion and tools

The continuous client routes generated Guide and Reader questions through a separate authenticated endpoint. It forwards only the current text, stage identity and selected roles. The saved source, stage and model must match. A single checked model response supplies the cloze and the exact passage. Emit native Classroom events with separate role messages and a cue for the next turn. No arbitrary tool arguments, partner histories, outside references, Memory or network search. The standard Pi director and open-ended plugins remain available to ordinary courses. These two bounded roles do not establish parity for the unrestricted agent runtime.

## Evidence and permissions

The pair operation validates two independent references in the same Library workspace, including native grants, version IDs, hashes, ranges and original text. The one-use review binds their order, target, question and model. The provider may propose a relationship and two excerpts with focus wording. Each side must match its own source. Distinguish the model interpretation from the quotations. Do not treat valid links as proof of entailment.

Remembering a Chat passage is opt-in. The guided course creation review includes continuing discussion access. Use the existing owner-encrypted vault for source pointers, identity and model fingerprints, bounds, offsets and quote hashes. Keep no extra quotation, prompt, credential or transcript in the permission. Reopen the original page and verify the citation with current native credentials before restoring access. A changed marker, course content, provider, edition or missing permission stops use. Disconnect or revoke with a matching revision. Keep the saved work.

## Restored installation checks

Use a synthetic workspace on isolated networks. Hold the original temporary filesystems open, stop writers, then restore and verify independent copies before starting ten replacement services. Do not copy data out of an owner installation for this check. Record the three candidate hashes separately when running on immutable base images. Only remove the uniquely labelled temporary volumes after the check.

The permission fingerprint also includes the planner run reference, outline entries, assigned agents and generated roles. A changed assignment, different outline or regenerated scene requires fresh review. Renames and document timestamps are independent. Treat a missing or incompatible legacy fingerprint as unverified. Keep saved work intact. Render answers as plain text in the native Classroom roundtable and history. Keep escaping specific to the renderer that needs it.

## Acceptance boundary

Tests use synthetic owners and providers, pinned native sources and isolated PostgreSQL. They do not prove a rebuilt desktop release, actual provider limits, old-client protection, every cancellation or multi-worker takeover. Build paired private candidates only with adequate disk reserve. On a disposable restored store exercise native API admission, workers, navigation, discussion, permission recovery, revocation during generation, alternative clients and original native features before installation.
