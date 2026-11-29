---
name: lyceum-session-start
description: Start a merge-kit work session by reading repository truth, checking the current upstream pins and worktree, and identifying the active phase and gate.
---

# Merge-kit session start

1. Read `AGENTS.md`, `docs/STATUS.md`, `docs/MERGE-PROGRAM.md`, `docs/PARITY-MATRIX.md` and the relevant `docs/adr/` records. Read all nested `AGENTS.md` files in directories that might be edited.
2. Run `git status --short --branch`, `git log -5 --oneline`, `git remote -v` and `git tag --list`. Verify both pinned subtree source trees against their release-tag trees.
3. Compare any conversation handoff with repository evidence. Treat mismatches, missing baselines, or absent approvals as open issues; the repo and user instructions decide the current phase.
4. Report a brief plan describing the phase, scoped files, tests, risk and gate. Do not start Phase 1 until G1 has explicit human approval. Never claim an upstream feature verified on source inspection alone.
5. Before modifying a file under `upstream/`, follow the patch and approval rules in `AGENTS.md`; for this program prefer keeping upstream release sources unchanged.
