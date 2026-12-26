# 0054 · Transfer across books and teaching by subject

20 December 2026 · Work 3C decision for the private integration branch. Extends [0051](0051-subject-path-review.md), [0052](0052-linked-objectives-and-quiz-revisions.md) and [0053](0053-method-feedback-and-later-work.md).

## Decision

Compare existing assessments only on request under **Review attempts**. Keep the two opt-ins, personal owner check, current native permissions, pauses and time boundaries. A result is a prompt for the learner to reflect. It never writes a learning outcome, infers a trait, ranks teachers, changes a skill or adjusts a subject setting.

### Across objectives and books

- **Check linked objectives** uses direct prerequisite edges. Compare an independent success with distinct later checks on the linked objective. Include contrary results, hints and mixed outcomes. A shared session, including another objective outside the pair, cannot establish transfer. Treat visual hints and missing proof of independence conservatively.
- Only identify different assigned books when explicit objective references point to available sources in the same resolved workspace and the two sets of ready book IDs are disjoint. Use the original grant-filtered Books catalogue. Default-workspace metadata cannot silently bind a named workspace. A shared title proves nothing. An assignment alone does not establish which pages the learner read.
- A method label requires an eligible learner report on the chosen prerequisite whose observation period includes that independent check. Preserve exclusions at the original path. Never backfill the label from another objective or from the learner's preferred method.

### From path to Classroom

1. **Compare with a path** starts in a saved, reviewed quiz. Check the original lesson citation record, saved lesson and scene fingerprints, current quiz definition, workspace, book editions and each passage via the existing source reader. Mixed workspaces, edited slides, changed questions, missing originals or revoked grants cannot supply evidence.
2. Offer active paths in that workspace and hide paused paths. Read an objective list only for the path the owner chooses. Require explicit overlap with cited book IDs. Distinguish shared books and other sources in a multi-book lesson. A shared source is weaker than a proven question-to-objective link.
3. Intersect consent periods. Start at the most recent eligible independent path success. A later miss, assisted check or ambiguous joint session prevents falling back to an old success. The gateway returns the cutoff, matched book titles and optional method code. Quiz answers and attempt records stay in the native client.
4. Check current learner, stage, scene, revision and complete ordered quiz histories locally. Require a matching saved grade and attempt before and after the read. Count attempts starting strictly after the path check, including setbacks. Show when another attempt was at least a day later. The Classroom record does not verify help use. Never count that result as independent mastery.

### Across subjects

**Compare methods → Compare subjects** requires two paths explicitly assigned to different subjects. Request an objective from the other path. Align normalized method codes, then show feedback and later sessions per objective. Distinguish variation within a subject, opposing reports across subjects, and disagreement between feedback and checks. No aggregate preference is inferred from frequency, difficulty, time or one success. Excluded reports and temporary local edits cannot be copied to the second subject. Correct either record in its original path and reopen to compare.

### Privacy and rollback

Use the existing session-bound owner endpoint and an uncached, read-only comparison. Bind the second selection to both current windows. Recheck permissions, choice revisions, native versions, and cited material before returning a comparison. Hide results when disconnected, close the snapshot on tab hide or profile broadcasts, and expire the second selection after two minutes. Do not copy observation text, evidence quotes, original session IDs, answers or write tokens to the second view. Keep the existing grade, retry, print and personal correction controls.

Reverting the paired shell and gateway adapters restores the prior review. There is no new learner store, migration, model request, dependency or upstream patch. Real services, installed desktop acceptance, ordinary-chat policy and wider device checks remain separate.
