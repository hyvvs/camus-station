# 0081 · Delegated tools, linked messages and workspace originals

22 December 2026 · Private candidate · Work 4, S5-01 with partial S5-02 and S5-03 evidence. Extends [0080](0080-local-skill-trials.md).

## Who may run a tool

The local Chat adapter installs the dispatch check once for native and turn-scoped registries. It acts only inside an active Camus lease. The native registry still resolves aliases and arguments, applies its own allowlist and runs the tool. A tool argument called `name` stays an argument. An optional tool, command, connected server or CLI app must already be permitted. No network, command or application capability is added. Existing Classroom worker admission, cancellation, model and tool checks remain in place.

Before handing off and before returning a result, check the current lease, original selection, parent contexts, live grants, schedule and tool identity. For shared MCP tools check the tool name and deployment server. For account MCP tools confirm the owner and selected account server. Keep native CLI app and exec decisions separate. A registry replacement invalidates the old result even when the displayed name stays the same. A denial before launch prevents the call. Withdrawal while a tool runs suppresses its result at the next check. It cannot undo completed effects or force a remote service to cancel.

Private Partners have a separate content identity. Intersect the actual owner's access with the Partner's current optional tools, configurable built-ins and shared MCP selection. An empty list denies access. The native unrestricted choice still requires the other checks. A private content identity has no human grant of its own. A delegated child cannot gain tools by changing its selection. Partner CLI apps and account-owned MCP tools stay unavailable through this path.

Capture the normalized Partner selection and owner at the queue boundary. Bind the route to the original delivery receipt, including the link revision for linked direct messages. Use the existing turn-state field in the recurring job decision for the Partner tool selection. Set order is immaterial. A changed owner, changed permissions, different linked sender or retired approval cannot validate the previous selection. Receipts stay opaque and fixed length. Existing jobs, answers and receipts are never silently rewritten. A previously recorded delivery without the new evidence requires a fresh message. A previously bound Partner reminder may need to be reviewed and scheduled again before use. Brand-new messages and unbound schedules retain the native path.

## Channel decisions

In Skills or Settings, allow Socratic tutor for a specific linked direct channel. Saving a private answer and making a review card each require their own explicit approval under that channel. Select one operation for one message. The global pause for saving applies to all sixteen writers, including the private web Partner. Restoration keeps a pause in effect. Resuming replaces the old writer decisions. Existing questions, notes and cards stay in place.

| Destination | Required evidence beyond the current account link and matching route |
| --- | --- |
| Telegram | Private numeric sender and chat, message ID, no forum |
| Slack | Matching user, conversation and direct event, message timestamp, no bot or subtype |
| Mattermost | Direct channel type and native post ID |
| Feishu | Person-to-person text event, open ID matching the reply target and message ID |
| NapCat | Numeric sender, explicit private destination and integer message ID |
| WhatsApp | Non-group event and a direct LID or phone address matching the linked sender, with message ID. A separate unverified phone alias is insufficient. |
| Zulip | Private message to exactly two distinct user IDs including the linked sender, correct reply target and message ID |

No contact with external services is needed for the adapter fixtures. Reject mixed event identifiers, mismatched channels, changed submissions and dropped or replaced links. A successful answer is saved only after native persistence. Platform credentials, signal delivery and real group membership were outside this test.

Other native channel functions stay available. Unreviewed destinations cannot use these private writers. For example, a Discord event without a guild or a Matrix room name alone does not establish a private conversation. Teams and WeCom can supply default conversation types, and DingTalk's current envelope lacks a durable submission ID. QQ and Weixin do not carry a distinct private-event flag here. Mochat may buffer entries. Email needs a verified direct sender and recipient decision. Keep private actions closed on these paths pending positive evidence from their original adapters.

## Access from another session

Named workspace history keeps the current filter and reads its original Chat and notebook pages again on focus, page restore, reconnection, workspace notification and once per minute while open and visible. Later checks cancel older ones. A failed or timed-out check clears the affected rows, replies or preview. Going offline clears visible named history. Closing history stops the checks. The General catalog and private copies retain their own behavior.

An open preview checks the current visible transcript and issues a native HEAD request for its verified publication. Copy and download still require the original bytes, digest and a final transcript check. A denial cancels an outstanding transfer. Refresh can only withdraw what is still in the app. It cannot recall an earlier download or clipboard copy. No new sharing rights, account migration, synchronization service or background upload.

## Evidence and limits

- `deploy/tests/check_skill_execution.py` exercises both native registries with harmless tool doubles, native Partner queues and channel adapters, changed permissions, account isolation and the real file handler. The storage and service fixtures are disposable.
- `deploy/tests/check_skill_output_access.cjs` covers independent contexts, a publication disappearing during transfer or idle display, hidden replies, offline recovery and the original filter. Clipboard capture stays in memory.
- `deploy/tests/check_chat_controls.cjs` opens two independent sessions against a temporary service. One renames the seeded chat and restores the name. A simulated file denial clears a preview in one session while the other can still read it.
- `deploy/desktop/check_skill_packages.py` exercises saved approvals, pausing, cold restore, retired writer grants and original content. This is separate from physical-device acceptance, live transports, third-party program deployment, installer qualification and public release.
