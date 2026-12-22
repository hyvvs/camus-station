# 0086 · Command groups, portable skill packages and live workspace access

23 December 2026 · Private candidate · Work 4 · S5-01 with partial S5-02 and S5-03 coverage. Extends [0085](0085-skill-transfer-and-shared-access.md).

## Use grouped commands

The Hub action picker and the Chat and Classroom invitations use the same reviewed command names. A Markdown file under `commands/book/check_notes.md` appears as `/book:check_notes`. The typed form also accepts `/book/check_notes`. A group is part of the name, so two groups can both have a command called `review`. Use up to two groups and one leaf. Each segment starts with a lowercase ASCII letter and allows up to 23 more lowercase letters, digits, underscores or hyphens. The declarative form accepts the same colon-separated names. Conflicting definitions stay inactive.

For a command with `arguments: [topic, source_book]`, compare these in the invitation's Plain question field.

```text
/book:check_notes "a first idea" "Example book"
/book/check_notes "a first idea" --source_book "Example book"
/book:check_notes --topic "a first idea" --source_book "Example book"
/book:check_notes --help
```

The first three produce the same draft as the form. Positional inputs precede any flags. Enter `-h` or `--help` alone after a command to see its example and inputs. **Use this action** opens its form. Help cannot be added to the draft. The original form, plain question and single-pass substitution limits remain. No command file executes and no turn is sent. This describes the Hub invitations, with other chat, CLI and channel entry points tracked separately.

## Choose several skills from one archive

A folder containing a nested skill is marked as a collection in a multi-entry preview. Review leaf packages separately. A parent cannot implicitly claim child files or their permissions. A direct link to an ambiguous parent explains how to select a child. Parent notices remain applicable as before.

**Install and review another** and **Stage and review another** consume the first review and rotate its token. Only the remaining leaf paths are available under the new token. The original session, expiry, archive bytes, GitHub identity and source approval checks still apply. The next selection requires a new file review and license confirmation. The standard single-install action still closes the review. Installing one selection never triggers another.

## Take a reviewed version to another installation

In General, open the package, choose **Package contents and origin → Review installed files → Download .skill**. The download is a ZIP of the active version's registered files with their applicable notices. The exporter checks the stored content hashes and inspects the final ZIP. It preserves inherited notice paths and executable classification, uses stable entry order and omits siblings and unregistered files. A nameless root gets a folder matching its existing identifier. The original Markdown stays intact. The same 16 MiB archive limit applies. A file flagged as a script by name alone does not gain execute permissions.

The export review is specific to the session, installation, active version and registry revision. Recheck the live record after compression. Each session can review the current package independently. No archive is written to the server by the exporter. The user may save the file locally. It contains the actual package files, including inactive scripts if present. Examine them and the notices before sharing.

At the destination choose **Add skill → Install a skill package**. This creates a local ZIP review. A new installation starts disabled. Account grants, publisher trust, GitHub update authority, chat content, saved output history and workspace assignments stay on the original installation. Existing name conflicts and staged updates still use normal review. One export contains one selected version. A multi-package pack, automatic synchronization and redistribution are outside this operation.

## Respond to changes from another session

Named workspace Skills, open original lists, selected transcripts, cross-chat results and open publications check again 15 seconds after each completed read while visible. Existing focus, return, reconnect and explicit refresh paths remain. Each read has a 20-second deadline. A newer check supersedes an older one. A hidden or disconnected view drops its shared content and stops polling. Inventory denial closes the affected workspace history. An online event reloads the current list. General retains its existing refresh policy.

Matching replies retain open previews. Changed replies, removed branches and withdrawn access drop affected results. Background publication checks inspect the current message and publication headers without downloading the file. Copy and download still require fresh byte and access checks. The refresh interval is not instantaneous revocation. Completed downloads and clipboard contents cannot be recalled.

Two independent browser sessions on the private Windows-hosted stack exercise authenticated native title and branch changes. Browser fixtures separately simulate denial, loss of connectivity, restoration and interrupted file access. This establishes local client behavior. Physical devices, separate live collaborator identities, clean-host upgrades, public release and installed acceptance remain separate checks.
