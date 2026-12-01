# ADR 0015: Preserve native routing while settling the persistent frontend boundary

2026-12-01. Same-engine increment authorized by the owner's instruction to execute the complete integration plan; it retains the existing thin integration strategy. Persistent cross-engine architecture remains S2-02 work, not an accepted implementation by assertion.

## Observed problem and immediate decision

Shared chrome uses ordinary anchors to gateway SSO endpoints, even when the browser is already inside the destination engine. Verified target-session reuse removes the repeated auth exchange but still unloads the document. Most Tutor pages other than Chat/Settings/Learning are mislabeled Chat. An independent native React root must not replace or reparent the original React-owned content.

Expose one opt-in cancelable navigation event in Tutor's existing client WorkspaceNavigation, using its original Next router and scopedUrl. Project known same-engine chrome links to native paths only when that hook is ready. Carry the currently selected workspace in the real href before the original capture-phase guards or new-tab behavior sees it. Native explicit workspace destinations retain priority. A bubble-phase first-party listener runs after native workspace/draft guards and canonical appearance-save replay. Unknown URLs, actions/downloads, modified clicks, other engines and missing hooks retain ordinary links and existing auth checks. Do not patch history, intercept all native links, mint a session or change a native data format.

The global Settings landing maps to the native General page inside Tutor. Same-engine Settings therefore keeps its original provider/draft state. Shared command dialogs close after an accepted route change; the chrome root remains mounted. Truthful path-boundary metadata covers the 63 native Tutor pages (including dynamic families); unknown routes display Workspace. Native permissions and optional module errors remain real. Route reachability is not optional feature acceptance.

Classroom Settings already uses the original section event/guards. Do not add a generic Classroom router bypass without auditing player/editor/autosave and optional Workbench leaving behavior. Other cross-engine navigation remains a full document transition. No persistent cross-engine claim is made by this increment.

## Measured frontend boundary

[Static boundary inventory](../execution/frontend-boundaries.json): shell 7 pages / 2 handlers, Tutor 63 / 2, Classroom 9 / 111. Installed Next versions are shell/Classroom 16.3.3 and Tutor 16.4.5; package declarations/locks remain unchanged. Exact page/handler collisions include /, /settings and /api/health; dynamic overlap and client API/asset paths require additional examination. Both native apps have root-relative assets/API routes and independent providers, styles, runtime state and build conventions. Shared-origin proxy prefixes alone cannot create a persistent React/document lifecycle. The two native runtime stacks and standalone builds must remain supported.

## Next spike and acceptance

The candidate to prove is one first-party frontend route host reusing native UI components/providers, while retaining both original API/runtime engines and their data. This is a feasibility target, not permission to replace advanced chat, editors, player or workbench with simplified implementations. Use a disposable build/prototype; do not install it over the owner deployment until parity-preservation and rollback evidence exist.

1. Inventory route groups/providers and exact client API, WebSocket, SSE, upload/download/export and server-action dependencies. Evaluate existing Tutor API base configuration and whether Classroom can retain its API namespace behind a typed authenticated adapter. Do not rewrite generated HTML/RSC or use request-referrer guesses to dispatch APIs.
2. Prove native component resolution, React/framework compatibility, per-engine aliases, CSS/i18n/provider isolation and original guarded navigation in a real production build. Preserve locks/unknown settings and every original route; do not add dependencies or grow upstream patches by assumption.
3. Exercise Chat with a real persisted draft/turn/tool event; Classroom generation/player/editor and native Settings drafts/apply; original workspaces/resource grants; background jobs and scoped APIs. Demonstrate a persistent Camus frame across these screens, with Back/Forward, direct entry, reload and expiry. A successful empty component import is not enough.
4. Review the resulting build, native source delta, licenses, test/image evidence and reversibility before selecting the cross-engine frontend strategy. Keep ADR 0001's rejection of an iframe-only product. If the candidate cannot preserve a feature, resolve the adapter design rather than removing the feature.

The current native-router fix is independently useful and reversible while this spike continues. Shared ownership contracts and other independent foundation work can proceed; later stages and all 118 parity requirements remain mandatory.
