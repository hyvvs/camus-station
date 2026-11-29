# ADR 0004: Versioned gateway settings with generated upstream projections

- **Status:** Proposed — **G1 human acceptance required**
- **Date:** 2026-11-29
- **Decision scope:** Shared provider/model configuration and preference control plane, without deleting upstream options
- **Depends on:** [ADRs 0001](0001-architecture.md) and [0003](0003-identity.md)

## Context and evidence

DeepTutor's authoritative process settings are JSON under **`data/user/settings/*.json`**, with settings management in [runtime_settings.py](../../upstream/deeptutor/deeptutor/services/config/runtime_settings.py), [model_catalog.py](../../upstream/deeptutor/deeptutor/services/config/model_catalog.py), and a [settings API](../../upstream/deeptutor/deeptutor/api/routers/settings.py). Its [Next config](../../upstream/deeptutor/web/next.config.js) also reads system/auth JSON at build/startup and exposes selected browser environment values. Root `.env` is not the canonical application settings store.

OpenMAIC's [configuration guide](../../upstream/openmaic/packages/docs/content/docs/configuration.mdx) distinguishes **operator `openmaic.yml`**, environment-provided secrets, and **per-owner live model settings in PostgreSQL**. The YAML is read at startup (restart required); it can set provider defaults, capability slots, fallbacks, `lock` and `allowUserKeys`, while valid per-owner overrides apply to unlocked slots. [`/api/model-config`](../../upstream/openmaic/app/api/model-config/route.ts) uses GET/PUT with conflict handling (including HTTP 409) for workspace settings. Missing/invalid referenced variables or slots can fail process startup; [instance-secret storage](../../upstream/openmaic/packages/docs/content/docs/configuration.mdx) affects encrypted workspace provider keys. OpenMAIC's local/model services and DeepTutor model tasks are **not one-to-one schemas** ([inventory](../INVENTORY.md)).

No current shared settings schema or successful cross-app sync exists. The pending [config spike](../SPIKES.md) must verify both mapping and effective behavior; this ADR cites it **prospectively**.

## Proposed decision

Create **one versioned canonical settings record** owned by `services/gateway`, exposed through the shell as unified provider/model settings, with explicit deployment defaults, per-user overrides, capability/slot mapping, account ownership, locale/theme and revision provenance. Use a centralized **secret store or environment injection**, storing references rather than secret values in generated YAML and never putting access keys into logs, browser payloads, git, or source templates.

- Maintain declarative adapters for DeepTutor's provider/model catalog, role/task models and `data/user/settings` JSON; prefer **supported API/CLI writes** over direct file writes wherever available. If using a file projection, generate it atomically with backups and known schema versions; never hand-edit generated config. Honor the actual DeepTutor settings directory and startup reload semantics.
- Generate OpenMAIC operator **`openmaic.yml`** (or the path designated by `OPENMAIC_CONFIG`) plus explicit environment-secret references. Do **not** replace its locked slots or erase `allowUserKeys` semantics. Keep owner-specific workspace choices in OpenMAIC via documented **GET/PUT model-config APIs** with revision/409 retry flows; **do not directly edit its PostgreSQL rows**. Treat restart-required operator changes as a separate, explicit apply/restart step.
- Model **provider identity, endpoint, model ID, capabilities, authorization list, task/slot assignment, fallback, per-owner scope, local endpoint settings and feature readiness** explicitly. Map the supported intersection exactly; preserve upstream-only settings in namespaced fields or pass-through views rather than silently collapsing them. Null/disabled slots and admin locks must remain meaningful.
- Import existing settings **once with preview and backup** after G1, resolve conflicts with per-field ownership rules and an audit trail. After canonical takeover, block independent writes to managed fields or detect and reconcile drift through a reviewed conflict workflow. A generation hash/revision allows deterministic idempotent projections and rollback.
- Keep shared theme/language preference as a gateway concern only where both frontends can apply it safely. Phase 1 aims for C3/C7 controls; later integration may add capability-specific settings without replacing the feature.

## Options considered

1. **Canonical versioned gateway schema plus two projections (recommended).** Single control plane with lossless extensions; adapter, conflict and restart complexity.
2. **Edit each app's settings independently from the shell.** Fast UI but leaves two truths, drift and ambiguous auth.
3. **Make one upstream config file the universal schema.** Cannot represent the other app's task slots, admin locks, per-owner settings and startup semantics without data loss.
4. **Write generated files and OpenMAIC database directly.** Bypasses upstream validation, encryption/owner scopes and concurrency guarantees.
5. **Copy shared API keys into all generated outputs.** Avoids secret reference work but creates accidental disclosure and poor rotation.

## Consequences and verification

Implement schema/versioned contract tests per provider, model capability, locale and slot, plus round-trip tests preserving vendor-only settings. Validate idempotent generation, secret redaction, atomic writes, restart readiness, invalid template handling, per-owner authorization, 409 conflict handling, null/locked slots, local model endpoints, update/rollback and concurrent changes. Verify effective settings from each upstream's own API/runtime, not merely the rendered config. Preserve upstream credential sealing keys and backup procedures.

Provider/model settings may expose **restricted integrations**: an available toggle is not legal clearance to install an AGPL/LGPL/GPL/unknown parser/model stack. [License decisions](../LICENSES.md) for PyMuPDF (DeepTutor full profile) and `mathml2omml` (OpenMAIC default build) are blockers to full/production release regardless of settings sync readiness. Account-based model OAuth (Codex) remains independently feature-gated.

**G1 decision:** accept the canonical/projection model with validated adapter scope; settle ambiguous admin versus owner ownership with explicit sample mappings from [SPIKES.md](../SPIKES.md). **Recommendation:** canonical gateway + generated projections, using supported APIs and secret references. **Default without approval:** keep separate upstream settings, do not overwrite/import user settings or deploy a merged full stack.

## Revisit when

- Config spike finds a setting that cannot be represented without loss or unsupported direct writes.
- Either upstream changes its schema, encryption, per-owner overrides or startup reload behavior.
- Multi-tenant deployments require a different hierarchy of operator/owner/learner settings or key custody.
- The source-of-truth decision for knowledge, memory, i18n or theme needs a separate migration ADR.
