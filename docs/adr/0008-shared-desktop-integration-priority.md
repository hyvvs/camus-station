# ADR 0008: Prioritize a cohesive desktop across native applications

Status: Accepted from the owner's 2026-11-30 request. Visual acceptance pending.

The owner asks for refinement at every size, adjustable chrome/panel blur, UI changes carried into both upstream interfaces, and one coherent project. This supersedes ADR 0007's ordering only: finish this shared desktop integration and obtain visual review before the official ChatGPT access implementation. All parity, licensing, identity and release gates remain.

One canonical desktop implementation lives in `apps/shell/components/desktop.jsx`, with shared actions, validated appearance schema and design tokens in that app. A reproducible build bundles this same component for the two native roots. Native React trees, providers, APIs, generated-content sandboxes and data ownership stay intact. Small opt-in root layout hooks load same-origin assets served by the shell through Caddy. No HTML/RSC rewriting, iframe-only wrapper, or copy of the desktop component in upstream code.

The gateway owns revisioned, authenticated, owner-scoped appearance records in an additive separate SQLite store. Existing native data/configuration formats do not change. Host-bound sessions, Origin and CSRF protect writes; revision conflicts require explicit reload/retry. Anonymous preferences remain device-local. The shared JSON schema is the authority for validation and defaults. Public theme values never contain credentials or arbitrary network destinations.

Default panel and navigation blur are 3 px; dialog blur is independently adjustable. Separate controls cover opacity, blur, background lighting/tint, border and highlight intensity. Existing explicit choices are retained. Native settings and feature sidebars remain reachable while category-by-category settings consolidation proceeds; a common header alone does not establish full settings/model/i18n parity.

The product remains generically labeled Learning workspace until the owner selects its final name. Upstream names remain in attribution and technical records, not the shared product identity. The owner clarified that both engines must live inside this one cohesive project. Shared UI, navigation and settings ownership belong to the integration project; the pinned engines remain internal capability services.

After visual review, consolidate native settings/provider access, including the official ChatGPT integration, through lossless adapters. Native theme/background selectors and editor preferences still need full mapping into the shared appearance experience; their existing stores are not migrated or overwritten by this checkpoint.
