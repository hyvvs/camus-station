# 0079 · Pausing worker operations and reviewing workspace outputs

22 December 2026 · Private candidate · S5-01 with partial S5-02 and S5-03 evidence. Extends [0078](0078-review-cards-and-interactive-pages.md).

## Worker operations

Skills and Settings share the **Worker operations** controls under existing permissions. A personal workspace owner can pause any of the five declared operations in General. Pausing checks delegated skills, including nested and scheduled jobs. It covers the actual private Partner and linked Telegram, Slack and Mattermost answer and card writers. A pause applies at the next permission check. Previously delivered text and files remain intact.

Each operation has a distinct veto key and withdrawal marker. Rotate the marker before changing the veto in either direction. A pause only writes a refusal. A resume removes just that refusal. Keep the existing per-agent approval key independent of the marker. Include the marker when binding an approved request to its job or worker selection. A resume leaves individual refusals intact and cannot validate a pre-pause receipt. A stale Settings review has to be refreshed. The parent and child must each pass the current policy and the declared permission ceiling.

This covers operations declared by Camus delegated skills. Ordinary chat, the original tool settings and unrelated workers retain their prior behavior. Network, command, file and connected-tool controls confer no new ability to perform those operations. Live channel identities beyond current adapters and wider native tool dispatch remain open.

## Original results by workspace

Open **Skills → Session and output history** in the selected workspace. General keeps the existing personal catalogs. A named workspace requests only its current Chat and notebook catalogs. It never requests personal skill chats or account-wide lesson catalogs as substitutes. Named workspace history is read-only. Keep existing private copies, labels and linked originals in General. No automatic transfer or change in sharing rights.

Use the native data workspace on every catalog, conversation, file request and link. Require the exact scope on the chat list and matching scope on the native detail, including the native preferences representation. Drop previous results when switching workspace. Read only visible successful replies. Fetch the first twelve visible rows from the current result set and reveal more on request. Older chat pages remain available in batches of 32.

A published attachment needs generated status, canonical workspace and item identifiers, a matching publication URL, a known output extension and the native SHA-256. Derive a local path from identifiers. The data workspace in the query and the physical publication workspace in the path have separate roles. Reopen the original transcript, match the reference and consult the authenticated file service for each preview. Verify the bytes before displaying or downloading. Fail closed on missing or changed content. The existing 8 MiB preview limit, safe source downloads, General links and inert text fallback remain in force. Named workspaces do not route interactive replies to General. Older unscoped output paths remain General-only. Content already viewed stays visible until closed, refreshed or replaced. A later access check can deny reopening.

## Inactive package review

Archive review and installed-file review show each flagged file's relative name, estimated type, byte count and individual SHA-256 from the selected package. This inventory provides provenance only. It never loads an interpreter or includes program bodies in the file report. Existing approval of instructions, starter skills, sources, tools, channels and releases cannot enable an imported script.

## Proposed execution boundary awaiting explicit approval

Historical decision point. Automatic approval review declined the original implementation. The owner then explicitly approved implementing and testing this narrower local proposal. [ADR 0080](0080-local-skill-trials.md) records the current boundaries and opt-in test adapter.

- Local opt-in for one verified, license-reviewed, immutable package version with a single Python or JavaScript module entry file. Require an explicit run per request, starting disabled. No install hooks, extra dependencies, shell commands, background dispatch, arbitrary entry selection or automatic execution.
- A separate pinned disposable container for each run. Non-root, read-only filesystem, no host or workspace mounts, no credentials or provider settings, no network, no added privileges and no Linux capabilities. Bound execution to 10 seconds, 128 MiB memory, 32 processes and 128 KiB of output. Fail closed if containment is unavailable.
- The program receives only typed text and optionally a single saved text result the owner explicitly selects. Treat output as inert text. Show it for review and offer an explicit save as a new private result. No edits to existing items or direct worker access to storage.
- Verify the pinned version, permission, caller, input revision, current access and cancellation before dispatch and again before publishing. Exercise cancellation, expiry, revocation, retries, input changes and cleanup with isolated fixtures before considering owner use.

Even within those limits, third-party code would process whatever text the owner chooses and could echo it in its reply. Keep use on real content, owner deployment, new dependencies and distribution review separate.
