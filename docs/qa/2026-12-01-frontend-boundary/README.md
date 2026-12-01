# Shared frontend boundary experiment

S2-02 / ADR 0015 remains active. No experimental host is installed. Installed application implementation remains 3d765b0 with native seam aa74833. This experiment uses original installed, pinned dependencies and original native UI sources; it adds no dependency, engine patch, data migration, model call or permission change.

## Results and limits

- The original Tutor Chat page/workspace providers and Classroom ClassicHomePage/providers compile and statically prerender together in Next 16.4.5, React 19.2.3. The earlier compile log/config are in [the navigation checkpoint](../2026-12-01-native-navigation/frontend-probe/README.md).
- A separate TypeScript 5.9.3 compiler-host probe checks 6,486 source/declaration files in this entry graph: **zero diagnostics, exit 0**. Initial naive shared dependency identities produced 23 diagnostics after fixing the probe's working directory/type root. The final resolver retains each engine's aliases/dependency identity, shares React types and selects Node 20 types; it preserves the distinct editor-model versions. It does not filter diagnostics, cast away errors or change native source. Native skipLibCheck remains as originally configured. The ordinary Next build still skips its built-in semantic check: this separate probe is the type evidence, not a claim that unmodified tsc can resolve both @/ namespaces.
- An isolated production server and fresh headless Chrome context switch the two entry components and return to Tutor with **one initial document request and zero browser page errors**. API/external requests are deliberately blocked, without fabricated responses or owner cookies. The Classroom launcher mounts, while Tutor retains its unavailable-auth/capability boundary and does **not** expose a usable composer. Root initializers such as agent/model initialization, guards, theme/motion/return trackers and storage notices are not yet all hosted. This is component-mount evidence only. No chat, LLM, generation, editor/player/Workbench, persistence or authenticated workflow is accepted.
- Native assets/global CSS remain unwired: the server reports missing original brand images. The simple tab experiment unmounts inactive providers and therefore does not prove retained native state. Styling, API/WS/SSE/files, route adapters, guarded Back/Forward/direct entry, canonical identity/context and lifecycle behavior remain required before choosing/installing the shared host.

## Reproduction

Use a disposable ignored `.phase0-artifacts/frame-build-spike` directory, with its node_modules linked to the already installed pinned Tutor frontend dependencies. Restore the captured `*.txt` inputs to their original filenames (page/layout under app/), replacing `<repo>` in config paths with the actual checkout. Do not copy owner configuration, env files or credentials. Next build runs with `NEXT_TELEMETRY_DISABLED=1`; the mount script allowlists its server environment, binds only 127.0.0.1:18123, blocks API/external browser requests, uses a fresh browser context and stops its own server. It never authenticates or connects to the owner deployment.

```powershell
node node_modules/next/dist/bin/next build --webpack
node type-probe.cjs
node mount-probe.cjs
```

The independent [lexical transport inventory](../../execution/frontend-transports.json) is reproducible with:

```powershell
node deploy/inventory_frontend_transports.cjs .phase0-artifacts/frontend-transports.json
```

It parses 1,047 Tutor and 1,699 Classroom tracked application files with zero syntax diagnostics; 987 and 134 lexical URL/transport candidates respectively. Counts include server code, helpers and dynamic expressions, not a client call graph or executed coverage. All 134 Classroom candidates are direct fetch calls; Tutor predominantly uses its original helpers and also has EventSource/WebSocket paths. Literal-only path overlap is insufficient to decide routing: dynamic paths, methods, handlers, permissions and external/asset URLs require explicit mapping. No global fetch/history monkeypatch or referrer-based API routing has been introduced.

## Next acceptance

Prove the full native root bootstrap and routing/transport/style adapters in isolation, retaining native auth, resource/workspace scope, editor dependency graphs and leaving guards. Then exercise actual native Chat/tool/drafts and Classroom generation/player/editor/Workbench plus Settings apply/reload in the same persistent frame. Use explicit authenticated route contracts; preserve standalone builds and roll back to the installed frontends if any original capability cannot be retained. S2-02/S2-03 and all 118 full parity rows remain open.
