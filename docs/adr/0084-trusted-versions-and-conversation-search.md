# 0084 · Trusted versions, command inputs and conversation search

22 December 2026 · Private candidate · Work 4 · S5-01 with partial S5-02 and S5-03 coverage. Extends [0083](0083-package-actions-and-output-origins.md).

## Use an approved GitHub version in General

Open **Skills → Add skill → Trusted GitHub versions**. The list reads the existing General approvals locally. Each entry shows the repository, full commit and numeric publisher and repository IDs. Only an explicit preview starts the download. Local archives, starter labels, approvals missing numeric IDs and broad trust settings cannot populate this list.

The gateway associates the selection with the current owner, session, exact receipt and withdrawal counter. Resolve the specific commit and check the returned repository and publisher identity. Recheck after the archive arrives, at review and under the registry and permission locks before install. Revoking and restoring an approval invalidates outstanding previews. Refresh the list to start again. Existing links, archive import and update review remain available. Package comparison shows the origin for each remote version.

Source approval selects what to inspect. The user still reviews the package contents and applicable licenses, installs the disabled package and decides separately whether to enable it and grant access. No automatic updates or new persistent records.

## Command inputs in both engines

Use the same reviewed command description in Chat and Classroom. In the Hub invitation, type a slash and part of the name in Plain question to see actions from that skill. Choose the form or type a full command. Check the draft before adding it. The launcher never submits a turn or runs package code.

Accept a bounded subset of the [documented argument conventions](https://code.claude.com/docs/en/skills) for static text. The existing one-based positional convention stays in effect for bare `$1` through `$6`. A `$0`, an indexed `$ARGUMENTS[N]` or a simple `arguments` declaration selects zero-based positions. Declared names also work as placeholders or flags. Quote multi-word arguments with matching single or double quotes.

```text
---
arguments: [topic, source_book]
argument-hint: '[topic] [book]'
---
Study $topic.
Connect $source_book with $0.
```

For this fixture, `/connect 'a first idea' 'Example book'` produces the same two-line draft as entering the fields. Show the original template and hint. Substitute once. Retain the whole-question `$ARGUMENTS` form separately. Reject gaps, mixed whole-question and positional inputs, unrecognized metadata, unsupported directives and executable syntax. The limits are eight actions, 8 KiB total command files, six input positions, twelve substitutions, 24 lines and 800 characters per template. A draft can contain up to 1,500 characters. This adapter does not implement a general plugin interpreter.

## Shared output history

**Skills → Session and output history → Search across chats** opts into reading a page of transcripts. General and named workspaces use the current native catalogue. Read eight positions and one lookahead row. Fetch each distinct eligible transcript once per refresh, with at most three requests in flight. Preserve catalogue order, conversation links, original answer numbers and the existing per-answer attachment limit. Local filters match reply text and filenames on that page. Continue with Earlier chats and Newer chats while keeping the filters.

Apply the same visibility and workspace checks used when opening one conversation. Named workspaces follow branch selection and verify original publications again when previewed. Filtering needs no file download. A denied or moved conversation contributes no title or reply even if it is still listed in the catalogue. Drop the page on failed refresh, timeout, hidden tab or offline notification. Refresh on return and every minute while visible. Ignore superseded results. Closing the history panel stops the reader. A private copy action is only available in General. No shared write path, persistent search index or owner migration.

Continue with independently edited copies across installations, more command and package layouts, and access changes during longer histories. Keep live connected accounts, physical devices, clean desktop installation and G2 as separate acceptance work.
