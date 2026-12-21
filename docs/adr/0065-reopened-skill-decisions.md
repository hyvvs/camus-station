# 0065 · Skill decisions after reopening and redelivery

21 December 2026 · Work 4, S5-01. Extends [the native turn and worker checks](0064-native-skill-decisions.md). Private candidate for the existing Skills page, Chat, Classroom and Partners.

## Reopening a conversation

A saved selection should keep the same instructions when the learner comes back. Ordinary Chat stores one digest per selected name in `preferences.camus_skill_versions`. The native `skills` list stays intact. The digest covers the resolved actor and workspace, native layer, root and skill file. No instruction text or path is added to preferences. A legacy conversation has no reliable prior version. Its next ordinary send records what is available then. Opening history alone writes nothing.

Check all saved choices on admission, including name-only continuation. A new pick can replace only that name. Recheck the latest selections and pins under the existing turn lease before saving. Keep unrelated preferences. Removing a selection drops its pin. A changed file, lost grant or newly shadowing layer stops the affected request and leaves earlier messages intact. Source-restricted turns and requests that preserve session preferences keep their existing behavior. The worker continues to recheck at use. The digest is a consistency check. It never grants access.

## Copies and original files

In General, use **Review Chat copy** or **Review Classroom copy** for an eligible personal `my-` skill. The list omits the body. An explicit request loads the selected version as plain text with its handle and short version. Cancel leaves it untouched. **Keep in** records this version for the selected destination. **Keep and add to** appears only for compatible instructions and an available, missing destination. An existing version at the other destination stays there, even when it differs.

The gateway rechecks the owner session, revision, original identity, effective access, content and target availability. It uses native create operations and reads back both versions before saving the decision. There is no cross-service transaction. If a service disappears after a create, refresh and review what was saved. No compensating deletion runs. Only matching reviewed versions with their own correct destination identities collapse into one entry. Different titles or bodies stay visible separately. Nothing copies a script, a grant, an account or a package dependency.

A starter projection left behind after package removal, or separated from its verified bytes, is an independent Chat copy. A direct native choice requires confirmation. The removed package's grants do not follow the copy. The package path still requires its own live authorization. A changed linked version and an unlinked copy have distinct picker prompts. A second edit invalidates the displayed confirmation.

## Disconnected work

For local Partners, snapshot the resolved skill catalog under the Partner's private or shared workspace at inbound queue admission. Capture the sender separately from the content owner. Check again before the native model and tool path, including fallback. A queue delay must not switch the instructions. Non-model commands retain their existing handling.

With a stable message, event or client submission ID, store an opaque receipt under the native system data directory in `camus-skill-deliveries`. The key hashes Partner, transport, room, sender, identifier type and identifier. The value binds scope, actor, thread and available instruction versions. Only digests persist. An incomplete receipt or a mismatch stops the retry and preserves the original. A new message may use current choices. An unrelated catalog edit can invalidate a pending request because the Partner has access to that catalog. Receipts follow native backups and currently have no automatic expiry.

This check preserves the decision on redelivery. It provides neither a new transport queue nor exactly-once delivery. Without a stable identifier, coverage ends when the queued object is lost. No guessing by message text. Classroom retains its separate per-message worker checks from ADR 0064.

## Agent-created skills

The original Classroom creation tool saves the skill for the current owner. It cannot activate the new instructions in the same run. A later selection can use them, subject to normal checks. Use the same review path for a compatible personal copy. The original title, native management and independent Chat version survive. Skills outside this personal format remain in their native workflow.

## Evidence and remaining work

- `deploy/tests/check_skill_execution.py` exercises the native SQLite store and reopened turn manager, removal, partial reselection, concurrent work, queue changes, stable redelivery, torn receipts, owner scope and fallback.
- `deploy/tests/check_classroom_skill_lease.py` exercises the real runner and creation tool with controlled persistence and model responses. The private connected browser rehearsal separately exercises the native upload route, review, cancel, creation of a missing copy and cold restore.
- Gateway tests cover revoked access, stale decisions, independently retained starter files, title preservation and destination conflicts. See [the handoff](../STATUS.md) for reproduction and recorded runs.
- Keep S5-01 active. Carry the specific Classroom picker decision through the interval before the first worker read. Check simultaneous clients, alternate clients and outstanding permissions for personal and agent-created copies. Check disconnected transports individually. Live channel delivery and installed-device acceptance remain separate.
