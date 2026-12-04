# Committed-source rollback

Run from a clean checkout, with a new destination outside the repository:

```powershell
python -B deploy/backup_source.py A:/merge-kit-backups/new-source-checkpoint
```

The helper creates a Git bundle, preserves original shallow-history boundaries, imports it into a separate bare repository, restores all refs and HEAD, and runs offline `git fsck`. It verifies that the source refs/HEAD/boundaries/worktree did not change during the operation and records a bundle hash. It never edits the source repository or removes an existing backup. Failed verification leaves the new backup for diagnosis, without declaring success.

This repository includes two original native shallow roots. A successful `git bundle verify` alone does not establish a restorable clone: Git's connectivity walk also needs the original `.git/shallow` boundary metadata. Preserve the generated `source-shallow` beside the bundle. The helper's verified `source-restore.git` already contains it. Scope is all **locally available** objects and refs; absent upstream ancestors are not part of this backup. The original pre-change source bundle at 1a8549e and the later 8957309 checkpoint were both separately restored offline with their two boundaries on 2026-12-01.

Committed source is one part of rollback. This helper deliberately excludes uncommitted changes, private/untracked deployment configuration, native databases/files/volumes and browser-local state. Preserve those through the existing private backup/restore procedure before a deployment or data migration. GitHub source publication does not back up learner data or credentials. Public receipts contain only verification metadata, never backup bytes or private configuration.
