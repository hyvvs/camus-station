# 0083 · Package actions, personal copies and output origins

22 December 2026 · Private candidate · Work 4 · S5-01 with partial S5-02 and S5-03 coverage. Extends [0082](0082-channel-identity-and-skill-discovery.md).

## Package actions

A change to the launch form can change the resulting question even when the instructions are identical. In the existing import and installed-file review, display each supported action, flag, choice and requirement. For update and rollback, verify both installed packages under the registry lock and compare their parsed forms as well as instruction text. Distinguish missing forms from unsupported definitions. Keep version selection, enablement and permission review separate. A comparison creates no grant.

Use the current approved inventory to search by action and flag and choose an action before entering either engine. The choice lives only in this tab's draft invitation. The user can change it, type the command in Plain question, inspect the preview or dismiss. Draft insertion still requires a current engine selection matching the offered ID and activation version. No automatic message, tool invocation, shell interpretation or new network permissions.

Double quotes delimit whole topics and flag values. Literal flag-like text inside them stays in one value. Within quotes, escape a quote or backslash with a backslash. Reject duplicate flags, unknown options, missing values, invalid choices and multiline input. Use the same field order and output limit for both entry paths. Example for the test package:

```text
/review "Heat -- transfer" --chapter 4 --focus Practice
```

## Plain command files

A reviewed package with its own supported `SKILL.md` may also supply `commands/<name>.md` actions. Each action is a single line of printable draft text with an optional description header. The package preview and version comparison expose this text. There are at most eight unique actions across forms and command files, with an 8 KiB total command file allowance and 800 characters per template. A package that includes a command file uses a distinct activation grant. Installation alone cannot make it available in either engine.

The draft prompt can substitute the entire topic for `$ARGUMENTS` or use ordered inputs `$1` through `$6` without gaps. Repeated references reuse the original argument. Substitution runs once. For example, the file `commands/contrast.md` containing `Contrast $1 with $2.` accepts two form inputs or `/contrast "an idea" "another idea"`. The invitation shows the rendered text. The worker receives its original approved skill instructions. The command file is never run as a program.

Duplicate actions, mixed placeholders, directives, extra metadata, unsupported files and multiline bodies stay outside this mapping. Other command formats, plugin adaptation, ordinary composer completion, channel and CLI parity have separate checks.

## Personal copies

Offer comparison in General only for one available personal Chat copy and one available personal Classroom copy with an exact common handle. Ignore title similarity, search filters, built-ins and workspace overrides. The existing per-engine review reads each current body independently and also returns its verified title. Show the two versions and the fields that differ. There is no atomic snapshot spanning two engines.

Keeping a copy submits only its own review proof. The gateway re-reads the selected native identity and version and checks the session and preference revision. Stale and cross-engine proofs fail. The other copy is never overwritten or approved by this operation. Existing single-engine review and create-only sharing remain available under their original rules.

## Shared output history

Index the visible answers in the opened conversation in memory. Search answer text and file names and filter by answers with files or pages. Keep the original answer number after filtering. Reuse the preview recognizer and its 64-item limit per answer. No extra download, persistent index, grant, label or write to another workspace. Named workspaces still exclude legacy paths and hidden messages.

Bind a named preview to the original native message ID when available. Resolve its active conversation branch again on preview, periodic access checks and export. A matching file moved to a different message cannot satisfy that reference. A verified publication shows its byte count and SHA-256 after the content check. Inline pages have separate labeling. Older records without numeric message IDs retain the previous scope, conversation and artifact checks. Changes on another client are observed on refresh, foreground events or the existing polling interval.

Further work includes approved source pins, additional package formats, longer output histories across conversations, collaboration policy and physical-device verification. Keep the existing restricted trial approval local.
