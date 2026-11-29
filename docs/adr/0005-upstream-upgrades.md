# ADR 0005: Upgrade squashed upstream subtrees through pinned release checkpoints

- **Status:** Proposed — **G1 human acceptance required**
- **Date:** 2026-11-29
- **Decision scope:** Upstream version intake, local patch policy, regression evidence and rollback
- **Depends on:** [ADR 0001](0001-architecture.md)

## Context and evidence

The two imported trees are **squashed Git subtrees** under `upstream/deeptutor` and `upstream/openmaic`; their sources at Phase 0 are DeepTutor **v1.7.4** (`341af371bf8143b2da3569084edf8e6cb46d7404`) and OpenMAIC **v1.5.0** (`98a57ebedc3e311e669de17366adb1c20129b7cc`). Configured remotes are **`upstream-deeptutor`** → `https://github.com/HKUDS/DeepTutor.git` and **`upstream-openmaic`** → `https://github.com/THU-MAIC/OpenMAIC.git` ([inventory](../INVENTORY.md), observed `git remote -v` and history in Phase 0). Both projects evolve independently and their Next.js, auth, owner/model config, parsing and export contracts can change between tags.

The root [AGENTS.md](../../AGENTS.md) requires minimal upstream divergence, one logical upstream patch per commit with matching `patches/<upstream>/NNNN-name.md` rationale, retained licenses and full upstream test baselines around every sync. [MERGE-PROGRAM section 7](../MERGE-PROGRAM.md) describes release/security intake. [LICENSES.md](../LICENSES.md) identifies already-present LGPL mathml2omml and AGPL-or-commercial PyMuPDF concerns plus version-sensitive optional licenses. Phase 0 [SPIKES.md](../SPIKES.md) will eventually record an upstream-sync dry run; **a successful dry run is not claimed** by this proposed ADR.

## Proposed decision

Use **release-tag-pinned, one-upstream-at-a-time `git subtree pull --squash` syncs** on a short-lived `sync/<upstream>-<tag>` branch (prime/human workflow). Verify tag authenticity/source commit, then fetch the exact tag through the appropriate existing remote and update only the matching `upstream/<name>` prefix. Preserve the subtree metadata/history required for future squashed pulls. Keep the upstream source as close as possible to its original tagged version; configuration, external adapters and proxy layers are the preferred integration mechanisms.

For every planned update or urgent security advisory:

1. Record current pins, lockfiles, release notes and affected advisories. Check G1/G2 scope and whether a new license approval is needed **before** installing/running added GPL/AGPL/LGPL/SSPL/unknown integrations.
2. Fetch the pinned tag and inspect upstream changelog and file diff. Run the subtree update **one repository at a time**; review conflicts rather than mass-reformatting/restructuring upstream.
3. Reapply only tracked minimum patches, each with a dedicated `patch(<upstream>): ...` commit and `patches/<upstream>/NNNN-name.md` recording why, size, upstream offerability and tests. Prefer dropping patches replaced by native APIs; obtain human approval before any upstream patch over roughly 50 changed lines.
4. Run each upstream's own applicable test suites at baseline and after sync, then shell/gateway contract tests, routing/auth/config checks and end-to-end parity scenarios on Windows/PowerShell and Docker Compose. Record real command output, skipped tests and environment constraints; **do not declare a green update from only static inspection**.
5. Regenerate/review dependency notice inventory, SPDX/SBOM, updated advisories and [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md); review new fonts, parsers, models, binary dependencies and `mathml2omml` bundling. Update [inventory](../INVENTORY.md), [license analysis](../LICENSES.md), [parity matrix](../PARITY-MATRIX.md), `docs/STATUS.md` when created, and relevant ADRs.
6. At an approved green checkpoint, submit a reviewable PR with exact old/new tags/commits, patch list, regression outputs, license diffs and rollback instruction. **Do not merge without human approval**. Rollback via reviewed Git revert of the subtree update plus corresponding integration lock/config changes, with data migrations assessed separately.

Security fixes may require a faster review but must still be pinned, tested and compliant; pin Docker base images/digests where practical and lock package managers. Do not silently remove a feature to make an update pass: any deliberate feature loss requires a new human ADR decision.

## Options considered

1. **Sequential, tagged squashed subtree sync (recommended).** Reproducible release intake with existing remotes/prefixes, minimizes drift; preserves update discipline and reapplication cost.
2. **Track upstream main or auto-merge every release.** Earlier fixes but unreviewed contract/license changes and unpredictable baselines.
3. **Fork and freely edit upstream code as merged product source.** Easy local fixes; persistent rebase burden, divergence and licensing/notice risk.
4. **Replace imported subtrees with fresh file copies on each update.** Loses subtree ancestry, makes provenance and conflicts difficult to audit.
5. **Convert to submodules or vendor published images exclusively.** Changes decided topology and complicates workspace reproducibility and parity checks; only revisit through a new ADR.

## Consequences and verification

Upgrades may stall on failing upstream suites, unavailable platform dependencies, larger required patches, incompatible auth/config APIs, data migrations or license findings. Preserve working-tree modifications and independent worker files; never reset/clean/reformat unrelated changes as part of the sync. Maintain upstream security advisories (including Next.js), backend sandbox/SSRF/CSP controls and event/data contract versions. Document known blocked rows instead of marking them verified.

**G1 decision:** accept the sequential pinned subtree process after reviewing the [upstream-sync spike](../SPIKES.md) and current baseline evidence. **Recommendation:** keep remotes and squashed subtrees, with one upstream per reviewable PR and documented patch reapplication. **Default without approval:** do not change pinned versions or upstream trees, do not merge an upgrade, and do not distribute a full/production artifact until the known AGPL/LGPL decisions are resolved.

## Revisit when

- A real dry run shows squashed subtree metadata cannot support a reliable tag sync.
- Upstream releases change security/runtime support or introduce urgent incompatibilities.
- Patch count or conflict rate rises enough to justify another integration strategy.
- License, data migration or parity evidence makes a tagged update unacceptable without redesign.
