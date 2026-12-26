# 0047 · Separate reading clues, verified attempts and teaching preferences

20 December 2026 · Accepted for the local candidate in Works 3B and 3C. The persistent profile proposal below remains open.

## Decision

Reading a passage, completing a lesson and answering a question provide different kinds of evidence. A link can help someone read two passages together without establishing a fact. Likewise, a single attempt can help a learner choose what to revisit without establishing a lasting preference or weakness.

### Source check

Continue [ADR 0046](0046-multilingual-retrieval-and-distant-notes.md). Use edition-wide readiness and printed-label metadata to check uniqueness, then require the selected range before opening any target. A narrow selection cannot turn duplicate numbers into unique anchors. Physical page fallback requires a fully ready edition without printed labels. Conflicting chapter scopes, repeated chapter note blocks and missing targets leave the reference unresolved. Keep the original passage, citation and existing manual navigation.

In Chat and Classroom, label possible reasons, consequences, examples and qualifications as reading aids. A rejected cause can qualify the claim. Questions and speculation need caution. An adjacent passage or a reference without an independently comparable claim cannot justify a proposed agreement or disagreement. Apply the same rule with the excerpts reversed. Keep both pieces available. These checks are conservative and operate on supported forms. The original remains necessary for interpretation.

### Attempt review

Offer **Review attempts** inside existing Mastery objective results and Classroom quiz review. Keep it closed until requested. Compute the breakdown in memory on the current render using records the learner already opened. Discard it when closed. No new fetch, transcript analysis, background collection, account, profile write, score change, export or route. Native history, corrections, retry and task controls stay in place. Apply the adapter at build time with placement checks against both pinned renderers. An incompatible renderer fails the build.

- Mastery reports carry a bounded evidence window. A void can leave an attempt in history after its evidence disappears. Match only a unique question and current objective with compatible grade and evidence. Hints count as assistance. Missing assistance stays unknown. A correction supersedes the old result. A later independently correct answer after a miss can be described as a sequence within this window. It cannot prove a lasting improvement or a teaching method's effect.
- A submitted Classroom quiz supplies question-level outcomes for its current review. Separate missing answers, partial credit, failed grading and questions to revisit. A failed short-answer judge can produce provisional points with a null verdict. Keep that out of the learner's errors. This record cannot attest to independent success.
- Source-bound quiz fields render plain text and math. Preserve ordinary punctuation in new questions, choices and analyses. Keep protective escapes for markup and links, as well as HTML escaping on slides. Do not edit saved quizzes.
- A report with ambiguous or missing matches must not acquire invented evidence. Show the limitation or an ungraded outcome. A count of completed tasks, page turns, quiz attempts or time on screen is insufficient evidence of learning.

## Next decision for Work 3C

Inventory the native authorities before extending anything.

| Record | Reliable scope | Limit |
|---|---|---|
| Mastery objective report, events and path revision | One path, objective and revision. Use the original question and evidence identity for corrections. | The report can return only the last 20 evidence rows. A retained attempt alone does not establish a current grade. |
| Path learner profile and teaching guidance | Intake, explicit preferences and objective observations for one goal. Keep their basis, evidence, session and turn private. | Six preferences and twelve observations per path. Intake updates alone lack the same stale-write protection as teaching updates and explicit clearing. |
| Practice events and Reading locations | Versioned practice events with request identity. Reading locators can reopen a source. | Self-reports and navigation are separate from assessed performance. |
| Classroom runtime and quiz state | Stage, scene, learner and attempt. Use session and sequence for event order. | Drafts and retries must remain separate. Assistance is unknown. |
| Memory documents | Existing private sections and entry references. | Whole-document updates lack a conditional revision check. The proposal path excludes L3 preferences. Do not repurpose this as a grade log. |

For the next checkpoint, test general and subject-specific guidance with independent revision checks and the learner's corrections taking precedence. Require deliberate scope, actor and consent checks at collection, use and commit. Reject stale updates across workers. Keep direct preferences distinct from tentative observations and measured outcomes. Rejection or forgetting must suppress reconstruction from unchanged evidence. Preserve native histories. Re-enabling personalization cannot authorize backfill. Ordinary chat participation remains undecided. Give teaching agents only the applicable guidance. Exclude private evidence from tools, shared artifacts and exports.

If native records cannot express these guarantees, present a reversible mapping and rollback for review under AGENTS.md §5 before changing a format. This decision authorizes no migration. Rollback of the current review consists of rebuilding without its two renderer placements. No stored learner data requires conversion.

## Verification

See the [learning plan](../execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#reviewing-attempts--20-december-2026) and [handoff](../STATUS.md). Check source links with `check_long_document.py`, grading with `learning_review_fixture.py`, synthetic stores with `check_learner_profiles.py`, the result views with `check_learning_review.cjs` and a restored generated lesson with `check_guided_restore.cjs`. These cover part of L6 and L7. Full profile control, opt-out and privacy across both engines remain open.
