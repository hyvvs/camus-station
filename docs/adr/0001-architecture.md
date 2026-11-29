# ADR 0001: Keep two upstream runtime stacks behind a thin unified product layer

- **Status:** Proposed — **G1 human acceptance required**
- **Date:** 2026-11-29
- **Decision scope:** Phase 0 architecture proposal; no implementation authorization, license clearance, or parity claim
- **2026-11-29 owner direction:** proceed with reversible Phase 1 work after the native-usage documentation commit. This authorizes implementation increments, not blanket acceptance of ADRs, license dispositions, upstream patches, migration, or release. Skills Hub, persistent skill chats and native usage are mandatory Phase 1 workstreams under [SKILLS-HUB.md](../SKILLS-HUB.md); remaining G1 evidence and G2 acceptance remain open.
- **Related proposals:** [0002 routing](0002-routing.md), [0003 identity](0003-identity.md), [0004 configuration](0004-config-sync.md), [0005 upgrades](0005-upstream-upgrades.md)

## Context and evidence

The product must retain every upstream capability in [the parity matrix](../PARITY-MATRIX.md). The pinned imports are **DeepTutor v1.7.4** (source commit `341af371bf8143b2da3569084edf8e6cb46d7404`) and **OpenMAIC v1.5.0** (`98a57ebedc3e311e669de17366adb1c20129b7cc`), both imported as **squashed, currently unmodified subtrees**, with upstream remotes configured. See [inventory](../INVENTORY.md) and [merge program](../MERGE-PROGRAM.md).

DeepTutor has a Python/FastAPI app with durable turn engine, a separate Next.js frontend and file/SQLite-backed data, optionally Redis/PocketBase ([API](../../upstream/deeptutor/deeptutor/api/main.py), [frontend](../../upstream/deeptutor/web), [compose](../../upstream/deeptutor/docker-compose.yml)). OpenMAIC is a Next.js app with server API routes and **PostgreSQL** persistence, plus optional render service ([app manifest](../../upstream/openmaic/package.json), [storage](../../upstream/openmaic/packages/@openmaic/storage), [compose](../../upstream/openmaic/docker-compose.yml)). These are distinct server stacks and data models. An in-place rewrite would disrupt upstream parity and make security updates difficult.

**License gate:** [the Phase 0 license inventory](../LICENSES.md) identifies OpenMAIC's **LGPL-3.0-or-later** `mathml2omml` in the normal build and **AGPLv3-or-commercial** PyMuPDF in DeepTutor's full parsing profile, alongside unresolved optional/parser/model assets. A complete distributable/production stack cannot be approved until these are resolved. The pending [Phase 0 spike report](../SPIKES.md) will contain independent runtime, footprint, route, auth, settings and sync evidence; its results are **not assumed here**.

## Proposed decision

Adopt the [merge program's](../MERGE-PROGRAM.md) **thin integration layer, thick upstream** architecture after G1 acceptance:

- Keep both upstream subtrees independently buildable and as close to the pinned versions as possible; no language conversion. DeepTutor remains Python/FastAPI plus its Next frontend; OpenMAIC remains its Node/Next server and PostgreSQL.
- Add **`apps/shell`** for unified home, navigation, account and settings; **`services/gateway`** for identity adapters, settings projection, health and later event mediation; **`packages/contracts`** for versioned shared interfaces; and **`deploy/`** for proxy, compose profiles, volumes and backup coordination.
- Use one public product entry and independent upstream apps reached through a routing decision in [ADR 0002](0002-routing.md). Keep all upstream routes/features addressable, including streaming and export. Shared identity/settings contracts follow [ADRs 0003](0003-identity.md) and [0004](0004-config-sync.md).
- In Phase 1 provide navigation/SSO/settings and launch orchestration only; introduce **cross-product material, artifact and learner-event bridges in Phase 2** through supported APIs and versioned contracts, with explicit owner consent and scoped authorization. Do not merge raw knowledge databases or change upstream data formats by implication.
- Maintain opt-in profiles for resource-intensive runtime capabilities, without falsely marking those capabilities as integrated or deleting their source. Preserve upstream sandbox, CSP, SSRF, privacy and auth boundaries. Windows PowerShell and Docker Compose are first-class workflows.

## Options considered

1. **Separate upstream services + shell/gateway (recommended).** Small adapters and isolated failure domains; more processes, operational orchestration and consistency work.
2. **Port one upstream into the other's language/framework.** Fewer languages, but large parity/security/sync regression surface and permanent divergence.
3. **Absorb both apps into one Next.js route tree.** Single frontend runtime in principle, but conflicting route, state, middleware and build conventions; needs substantial upstream edits.
4. **Iframe-only shell.** Fast proof of concept but insufficient as the sole production architecture for navigation, deep links, session context and accessibility. An iframe may remain a supported *feature-specific* embeddable surface where isolation requires it.

## Consequences and verification

The merged product carries multiple Next processes, a Python API, PostgreSQL and DeepTutor state stores, and optionally sidecars. Deployment needs health/readiness, logs without secrets/learner content, start order, volumes, backup/restore, scoped network access, resource measurements and clear restart behavior. Integration contract tests and full upstream regression suites are required before G2; [the parity matrix](../PARITY-MATRIX.md) must record test/screenshot evidence for every claimed row.

**G1 acceptance checks:** review [SPIKES.md](../SPIKES.md), baseline results, licensing decisions, and architecture ownership. The owner has since authorized reversible Phase 1 increments; leave unresolved ADR decisions **Proposed**, do not activate gated integrations or distribute a full/production build. License choices (LGPL/AGPL/unknown) and separately gated upstream patches remain independent human approval gates.

## Revisit when

- The route, auth or configuration spikes fail without an acceptable adapter.
- A pinned upstream adds a stable public integration hook that removes a planned patch, or major version upgrades change component boundaries.
- Resource measurements show the dev/compose stack cannot meet supported environments.
- Data ownership, backup scope, license obligations, security isolation or parity requirements need a materially different topology.
