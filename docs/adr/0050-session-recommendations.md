# 0050 · Compare current learning records privately

20 December 2026 · Local Work 3C decision. Extends [0049](0049-explicit-learner-decisions.md).

## Decision

Use the existing native reports and the browser’s local quiz runtime. Compare results on demand in **Review attempts**. Require both the master personalization switch and an independent recommendation switch, off by default. A paused lesson stays paused. The editor explains when comparison becomes available. The feature has no enrollment path from ordinary chats, skills or background collection.

A result belongs to one objective within its current workspace and path or to one learner’s current stage and quiz scene. Distinct question IDs alone cannot prove distinct sessions. Classroom retries can demonstrate a pattern in these attempts, with no assertion about separate days, unassisted performance or a stable misconception. Quiz item identity depends on retained question IDs and current points. The runtime cannot prove that the wording behind a reused ID never changed.

## Data boundary

Keep the original assessments and explicit teaching decisions in place. Store the independent switch, cutoffs and opaque dismissal or snooze decisions as a separate owner setting in the existing encrypted vault. A change to access and its related cutoff revision share one transaction. The cutoff is a lower bound for eligible results, reset on enable or resume. The browser excludes pre-cutoff sessions, incomplete windows and future dates. Incorrect device clocks can prevent a comparison. The gateway authorizes the scope and access revisions. It cannot certify browser-local grades. The request fingerprint provides stale-result and repeat-decision checks, never a credential or a mastery assertion.

The user must request each comparison. Only closed effective teaching choices may shape the exercise. A correction invalidates a prior preview. Responses use no-store. Never put the learner’s scratch work, sessions, grades, question text or profile into an inferred observation store, generated lesson, shared artifact or model request for recommendations. The Home action adds only the displayed task title and regular task metadata to the current owner’s browser plan. A task already added stays under the learner’s control.

For personalized grounded generation, carry a callable revision check beyond the model call through the later evidence checks, guarded writes and Classroom worker claims. Keep only the owner, vault reference and expected revisions in the teaching check. Recheck before and after the asynchronous source check. Do not copy preferences into the draft. A saved course can still be explicitly reviewed and resumed from verified source spans. Previously delivered requests and already committed native records remain intact.

## Consequences

No silent backfill, durable mastery inference, new migration, native patch, extra service or live provider requirement. A comparison can be unavailable for an older or incomplete record. Unchanged evidence remains suppressed after a dismissal. A changed set of grades calls for a new comparison. The broader subject and path reconciliation, other agent handoffs, inferred observation mapping and ordinary-chat participation decisions remain separate.
