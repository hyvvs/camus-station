# 0082 · Channel identity, workspace history and Skills discovery

22 December 2026 · Private candidate · Work 4, S5-01 with partial S5-02 and S5-03 evidence. Extends [0081](0081-delegated-tools-and-workspace-access.md).

## Direct messages

Some adapters supply a private conversation type when the original event omitted it. Others leave the channel type or the original event ID out of the bus message. Use evidence from the original callback and compare it with the normalized delivery. Keep all existing native account links, allowlists, version checks, separate permission decisions, cancellation and publication checks.

In a local workspace, the original Partner manager attaches observers at channel construction and reload. The package builder checks the manager source and hook anchor. Only the matching bus, destination, sender and channel can consume the pending evidence. A task inherits a single-use envelope. Recheck that evidence on the resulting delivery without adding fields to public metadata. No separate event transcript or credential store. A replay without its original evidence must start again from the transport.

| Channel | Required evidence in addition to the current account link |
| --- | --- |
| Teams | Successful native inbound validation, enabled on receipt, explicit personal conversation, user and bot, tenant and activity IDs, no group or team. A single-use record bridges separate validation and delivery tasks for up to 30 seconds. At most 256 records per adapter. |
| WeCom | Explicit single text message, the original message ID and a direct reply to its sender. A generated timestamp ID cannot authorize a save. |
| QQ | Explicit direct callback, no group target and a real author and message ID. The callback's default argument is insufficient. |
| DingTalk | A direct text callback carrying the original sender, conversation ID and message ID through the SDK's child task. |

These four join the seven channels in 0081. Each requires a separate channel decision and separate authorization for each kind of private output. The global pause now covers 24 writers across those eleven channels and the private web Partner. The restore check follows the saved library's twenty-item cursor through every page and compares every channel and output kind.

Keep ordinary messaging available on all sixteen native channel routes. Discord without a guild, Matrix room member count, a group-less Mochat entry, Weixin's generated ID and an email From header cannot establish the complete private audience and event identity. Those five retain ordinary messaging with private skill actions withheld. Revisit only with positive native evidence. The offline checks do not log in or send messages.

## Workspace originals

Named workspace history respects explicit branch selections returned by Chat. Check parent and child membership, then omit unselected subtrees from the history and its file lookup. This is an iterative walk, including for long threads. Unselected forks without a recorded choice, legacy flat transcripts and General retain their history. Choose another branch in Chat to return to its outputs. The original conversation, publications and personal copies remain in place.

While hidden, a named history drops its rendered data and stops outstanding checks. Returning to the tab, reconnecting or refreshing requests the current originals. Changing an edit choice from a second session clears a superseded preview and its download action. A preview may need reopening after returning. An existing user download or clipboard copy cannot be recalled.

Native Partner publication grants continue to determine who can read a published file in General. Test the owner alongside two concurrent views from another principal before assignment, after assignment, after withdrawal and after restoration. Named workspace access stays separate. These checks do not create a new collaboration service or expose private conversations to collaborators.

## Skills Hub

Combine text, purpose, source and destination. Use lightweight keyword matching for purpose across names, handles and descriptions. A skill can appear under several purposes. Search includes known version and license identifiers. These labels help discovery only. They neither grant permissions nor establish program safety. Do not invent a publisher, license, author or compatibility claim.

The General package view gets its source label from the active installation receipt. Only the existing handle is sent back for review and update. Linked starter packages remain discoverable as installed and through their native destination. Workspace-disabled entries remain visible for management. Imported launch controls require current engine availability. Installing a skill and reopening the starter reset all filters.

## Evidence boundaries

- `deploy/tests/check_skill_execution.py` uses real native message routing with synthetic events. Tests cover manager rebuild, concurrent direct messages, missing and changed fields, replaced links and private writer refusal. Teams validation and DingTalk SDK parsing are doubles. Matrix text routing uses type and renderer substitutes when the optional SDK is missing. No live service or encryption test is implied.
- `deploy/tests/check_skill_output_access.cjs` uses isolated browser contexts, including a background tab and simulated withdrawal. `deploy/tests/check_chat_controls.cjs` additionally changes the branch and title through the original service in a disposable workspace. It exercises combined filters, reset, drafts, trials, output recovery and native pickers.
- `deploy/desktop/check_skill_packages.py` verifies the paused writers, reapproval, retained output contents and pagination after cold restoration. See [the handoff](../STATUS.md) for the exact configurations.
- Physical devices, real provider and channel accounts, source approval for third-party releases, clean upgrades and installation on the owner's machine are independent evidence. Existing local-only approvals remain unchanged.
