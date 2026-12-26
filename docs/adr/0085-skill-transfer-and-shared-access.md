# 0085 · Skill transfers, local archives and shared access

22 December 2026 · Private candidate · Work 4 · S5-01 with partial S5-02 and S5-03 coverage. Extends [0084](0084-trusted-versions-and-conversation-search.md).

## Keep independently edited copies

In **Skills → Add skill → Import personal Markdown**, open a reviewed personal export from another installation. When its handle already exists in the current inventory, the builder offers **Compare local copies**. The same action works for an existing draft with that handle.

Only the handle goes to the local comparison endpoint. The draft stays in the browser until an explicit review or save. For each engine independently, read the current personal identity, workspace restrictions and native detail. Require a unique available personal row. Recheck the session and preference revision. Missing and unavailable copies have separate labels. A restricted, ambiguous or unavailable copy supplies no instructions. No comparison token can authorize a write.

Compare title, description and instruction text side by side. **Keep both** proposes the next available versioned handle and clears the destination choices. The user can edit the proposal, then choose where to install it. The original create-only review and confirmation checks run again. A new collision cannot silently replace the other version. A matching original can still be reused under its existing handle. Only the reviewed name, description and instructions travel with the plain text export. Conversations, permissions and assignments stay local.

This is a user-directed transfer between installations. No shared account, background sync, permission migration or last-writer-wins behavior. A later change on the exporting device requires a new export.

## Local package formats

**Skills → Add skill → Install a skill package** accepts the existing ZIP and folder inputs, ZIP-based `.skill` files and local `.tar`, `.tar.gz` and `.tgz` files. TAR is converted to the existing ZIP representation in memory. The review labels the conversion. The installed local ZIP receipt identifies the reviewed representation. The original file stays on the user's device. No change to the registry schema, GitHub receipts or update format.

Accept regular files and directories, including common leading `./` paths and bounded POSIX extended path, time and descriptive metadata. Preserve file bytes, names, executable classification and license ancestry. Reject unsupported metadata, links, special files, incomplete or concatenated TAR archives, path aliases and over-limit contents. Apply the existing ZIP review to the entire converted archive. Both the input and normalized ZIP must fit 16 MiB. The existing 64 MiB expanded content and 4,096 entry ceilings apply. No disk extraction, implicit approval or command execution.

## Shared output access during refresh

Each cross-chat page first removes old rows missing from the new catalogue. As soon as one transcript reports a denial, a branch change or a moved original, update its own results. Slow siblings no longer delay the removal. A session expiry invalidates the page. Unchanged results keep their preview when another conversation refreshes. The existing workspace scope, request cancellation, visibility checks, timeout, answer numbering and paging remain in force.

A named workspace may withdraw the publication while the underlying chat remains readable. After fetching and checking the bytes, recheck the selected reply and make a final HEAD request to the publication before showing, copying or downloading it. The additional check reads no file body. Searching, filtering and expanding an answer still make no file request. A later withdrawal cannot retract a completed user download.

Keep native external-client and channel coverage, additional command layouts, multi-device collaboration and physical desktop verification separate. No distribution or runner approval changes.
