# 0055 · Corrections during active study

21 December 2026 · Work 3C decision for the private integration branch. Extends [0053](0053-method-feedback-and-later-work.md) and [0054](0054-learning-transfer-and-subjects.md).

## Decision

A change takes effect at the next check on the server. An open browser can be asleep, offline or looking at a previous session. Every protected operation still has to verify its own inputs. The learner can continue to use original materials, assessment history, explicit controls and approved skills independently of personalization.

### Queued and resumed work

The gateway reads the existing access, choices and recommendation revisions in one SQLite snapshot. A session-specific digest of those counters lets a client detect change without fetching the underlying records. Counters survive an off/on cycle, so an old operation cannot become current simply because the switches look the same. Keep model work tied to its effective access and guidance. A job that received no guidance can continue without it.

- **Classroom** binds the one-use draft review to the session, teaching revision, saved plan, run and current scenes. A changed review requires a fresh inspection. Recheck the binding around every awaited verification in the renewed worker grant, including after waiting for the job lock. Release the grant and lease on failure. Preserve the existing draft and the learner's ability to dismiss it. Reviewing a draft does not ask a model to rewrite existing lessons.
- **Chat** rechecks guidance after reopening the exact citation and resolving the model route, before releasing the text or recording its citation. A source permission does not grant ongoing teaching consent.
- **Agents** share the existing checked generation for source-bound Guide and Reader. Expose only the closed guidance needed for that operation. Drop stale results before the discussion is returned. A request already delivered to a provider cannot be recalled.
- **Skills** retain their own choice and permissions. Reopening an existing conversation after a wait must use the latest binding. For direct Socratic sends, confirm session, conversation revision, skill version and enablement revision after setup and immediately before the native send. Neither an ordinary chat nor a skill command reads the learner profile through this adapter. A saved skill can remain usable when teaching is off.

### Independent sessions

A teaching view can request `watchChanges` on a read. Return a change signal only for a consistent result. Check the same revision even for older clients that omit the signal. The separate authenticated `POST /gateway/study-context/teaching/changes` accepts an empty object, checks the session and returns only a non-cacheable signal. It cannot change preferences. Never compare signals across sessions or use a signal to authorize a write. Continue to require the original write versions and review proofs.

Keep same-browser messages. Share one additional check per visible document with an open teaching surface every 12 seconds and on return. Stop the check when the last subscriber closes. Ignore late responses for replaced views. A remote correction invalidates a preview or comparison. A dirty editor retains local input and its original write versions, reports the conflict and shows the latest switches. Reconnect requires verification. A failed check hides unverified material and never retries a write. A screen can lag until its next successful check. This interval is not a permission grace period.

### Data and rollback

Revert the paired shell and gateway changes together. There is no new learner store, schema, dependency, persistent observation, migration or upstream patch. Existing profile choices, original evidence and completed work retain their formats. New ordinary-chat participation, real provider tests, physical devices, release and installed acceptance remain separate decisions.
