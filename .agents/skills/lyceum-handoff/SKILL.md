---
name: lyceum-handoff
description: Finish or pause a merge-kit phase by recording real results, committing a checkpoint and leaving a reproducible handoff in docs/STATUS.md.
---

# Merge-kit handoff

1. Run the checks relevant to the active phase. Record commands, exit codes, counts, and blockers in `docs/STATUS.md`; distinguish skipped, failed, pending and passed checks.
2. Update `docs/PARITY-MATRIX.md` only for rows with direct evidence. Put architectural decisions in proposed/accepted ADRs; do not silently resolve G1 or license questions.
3. Commit only this task's intended work on the active branch. Preserve unrelated modifications and do not merge or publish without approval.
4. Prepend a handoff block in `docs/STATUS.md`:

```text
## <date> · <phase/task> · HANDOFF
Branch / last commit: <branch> @ <hash>
State: <done | in progress | blocked>, with evidence paths
Verified: <real test/build/smoke results>
Decisions: <ADR links and approval state>
Next steps: <up to three concrete actions>
Risks and blockers: <open license, security and runtime questions>
Human gate: <question, options, recommendation, no-response default>
```

5. Do not copy secrets, model credentials, learner data, or raw private messages into the handoff. Ensure the next session can reproduce all check results from the committed docs.
