# 0076 · Scoped answer saving, direct messages and saved work

22 December 2026 · Work 4, S5-01 and partial S5-02. Extends [worker consent](0075-worker-consent-and-skill-trials.md). Private development candidate.

## Decision

An approval to teach with a skill gives no implied permission to file a result or use the skill through a messaging channel. Keep the existing private Partner and Classroom approvals. Add two independently revocable choices in Skills and Settings for the verified Socratic starter in General. The same gateway checks every activation, including after a restart. No script, plugin, new network client for a provider, filesystem grant or new dependency is involved.

### Saving a Partner answer

1. Require the current approved private Partner assignment. The gateway defines a separate worker with exactly `workspace-write`, restricted to appending the requested final text. Its authorization includes the current parent selection, the package and activation, the worker, the capability and the withdrawal state. Trust all and a prior Partner decision cannot replace explicit approval.
2. Keep the ordinary question as the default. Checking **Save answer in Skills** prepares the separate selection for a single question. Copying a question sends nothing. Group conversations, other channels, background work and nested requests cannot use that selection. As with other instructions, a user can intentionally reuse the selection on another private question while permission remains current.
3. Recheck throughout generation and before native persistence. Only a completed, error-free turn qualifies. The first-party writer runs after the original conversation write. It sends the final text, a worker ID, local owner identity and an opaque delivery receipt to the private gateway. It cannot specify a file, inspect other results or replace a stored copy. The gateway recomputes the grant while holding both the package and policy locks through the append.
4. Redelivering the same submission with the same result is idempotent. Reject a changed result under the same receipt. An older client without a stable submission ID has only turn-level deduplication. Retain an empty receipt after removal so replay cannot restore deleted answer text. A failure to confirm the copy leaves the original reply alone. Withdrawal stops future use. It cannot recall text already shown or undo a committed write.

### Linked Telegram questions

- Require a separate teaching-only decision. A selection made for a direct Telegram question cannot authorize the private writer, a group or the web composer. Preserve ordinary messages, native commands and the existing account-link workflow.
- Check the native private-message flag, numeric sender, chat identity, adapter event ID, Partner-specific account link and live account. Re-resolve the account and link time through the delivery boundary. Bind the receipt to that link instance so a queued request cannot resume after unlinking and relinking the same sender. Check the gateway's installation owner before returning instructions.
- The permission covers the owner's linked direct Telegram accounts for the activation. It does not activate the channel, contact Telegram or grant unrelated channel or tool access. Unverified routes keep their normal native behavior without a Camus teaching selection. External delivery verification remains separate.

### Personal versions and outputs

- Store only deliberate saves in a separate collection of the existing encrypted, owner-bound local records. The SQLite schema, vault keys, package format and original stores stay unchanged. No backfill. Reuse normal session, origin and CSRF checks. Restrict the UI to General. List at most 20 labels at once and open private content on demand. A saved version includes the handle, description and plain instructions. It carries no authorization, model selection or destinations.
- **Save version** appends an immutable copy. **Use as draft** requires confirmation over an existing draft. Publishing still follows the create-only review. Local checkpoints and trials remain temporary unless explicitly saved. Chat and Classroom trial saves include the answer alone. Selected Chat replies exclude learner turns. Plain text copies accept up to 128 KiB. Existing larger download support stays available. A saved text copy is independent of its original.
- **Link original** stores just a catalog type and opaque ID with the save time. Resolve the label and destination through the current General list of lessons, notebooks or skill conversations. On reopening a link, check again. Missing sources offer refresh and removal without exposing a stored title or falling back to an old URL. No native object is ever removed when deleting a copy or link.
- The saved list is a personal selection. It makes no claim to automatically capture every skill run, executable artifact, file or historical native edit. Keep script and HTML execution, arbitrary attachments, broader workers, additional channel identities, real external tests and owner installation separate. See [status](../STATUS.md) for reproduction and remaining work.
