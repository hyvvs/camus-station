# 0087 · Native commands, skill packs and workspace history

23 December 2026 · Private candidate · Work 4 · S5-01 with partial S5-02 and S5-03 coverage. Extends [0086](0086-command-groups-and-portable-skills.md).

## Start from a native composer

In General, open the Chat skill picker or Classroom slash menu. Open **Skill commands** and select a package by its title and commands. The list is limited to enabled, approved packages that the current engine can actually select. In Chat, deselect an already selected package to use this shortcut for it again. The native selection and dismissal options remain available.

Search the Chat skill list for an action name or label. In Classroom, type the beginning of a name in the slash menu. For example, typing `/check` can surface `/book:check_notes` without knowing its containing group. Matching actions show their parent skill. Identical names from two skills remain separate choices. Choosing an action opens its fields. Use **Plain question** for typed arguments and help.

The picker and Skills invitations render the same command form. The topic field accepts plain questions, commands and help. For a package that declares the grouped action in 0086, try `/book:check_notes --help` or `/book/check_notes "a first idea" --source_book Example book`. Check the preview and choose **Add to draft**. This action never submits the turn. Only the current picker form holds the unconfirmed text. Closing it discards that form and leaves the existing composer intact.

The engine-specific guidance request can include the reviewed launcher. The original metadata request and internal worker instructions retain their existing fields. The launcher is parsed from the same verified bytes used for selection. The gateway checks the activation again before adding the prompt. Chat appends to the primary draft and records the version for the selected skill. Classroom uses its native slash handle and caret logic for the launch and follow-up composers. It inserts the prompt beside the handle. Native execution still checks the remembered choice. An unavailable package, a conflicting native handle or an old version cannot authorize a different selection.

Only the command field interprets the typed action. Ordinary chat prose, channel messages and terminal text retain their existing meaning. No shell is invoked by these forms.

## Share a choice of installed packages

**Skills → Export a skill pack** appears in General when at least two installed imports have exportable origins. Select two to eight packages. Choose **Review selected packages** to inspect the registered files, applicable notices and inactive scripts for each one. Check the right to share the contents before choosing **Download pack**. The resulting `camus-skills.zip` uses the existing collection importer. Nothing is uploaded or published.

Every selection requires an installed package review from the requesting session. An enablement change, edit, replacement or removal invalidates that review. The gateway checks every receipt again under the registry lock after compression. Any failure cancels the entire download. Single-package downloads retain their original format.

Each skill gets its own directory so that a parent license from one package cannot cover another package. Reuse an existing wrapper when it already contains the entire leaf. Audit the final ZIP against the expected leaf paths, notices and executable classifications. Keep the existing combined limits of 16 MiB archived, 64 MiB expanded and 4,096 files. Byte-for-byte transfer of files does not confer source trust or local permissions. Moving inherited notices under their own wrapper can change the local content version. Review the destination version before use.

At the destination choose **Add skill → Install a skill package**. Review each leaf independently, including licenses. Each new install starts off. If a name already exists, normal conflict and update review applies. Re-exporting the same unchanged selection is deterministic. When two different pack edits target the same installed version, staging the first makes the second review stale. Reopen that package before staging another update. Installed files, current enablement and unselected siblings stay in place. Revocation does not recall a downloaded file.

## Keep open history tied to the verified viewer

Named workspace inventory reads verify the native actor both before and after the workspace lookup. A change during the read makes this engine's results unavailable. The other engine remains independent. A successful response includes an opaque history context specific to the session, verified gateway subject, native actor and workspace. It cannot grant access. No user ID or session credential is supplied by the UI.

A changed context remounts history in a closed state even when the new viewer has the same workspace and conversation identifiers. The previous answer, search, preview and selected branch are discarded. Focus, visibility, disconnect and 15-second visible refresh rules from 0086 continue to apply. File access is checked independently. The local deployment retains its single-owner model.

## Remaining boundaries

The private checks use isolated data, separate simulated owners for archive transfer, and browser contexts for workspace changes. They do not establish a shared multi-user backend or physical-device acceptance. Real collaborator identities, live channel submissions, native macOS, installed upgrades and public distribution remain separate gates. No account creation, storage migration or additional script authority is part of this change.
