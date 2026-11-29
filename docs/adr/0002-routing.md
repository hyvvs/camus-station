# ADR 0002: Route the two Next applications without losing deep links or streaming

- **Status:** Proposed — **G1 human acceptance required**
- **Date:** 2026-11-29
- **Decision scope:** Origin, reverse proxy, paths, cookies and transport; conditional on routing spike evidence
- **Depends on:** [ADR 0001](0001-architecture.md); identity follows [ADR 0003](0003-identity.md)

## Context and evidence

The pinned [DeepTutor Next config](../../upstream/deeptutor/web/next.config.js) and [OpenMAIC Next config](../../upstream/openmaic/next.config.ts) each use **root-relative routing and standalone output**, with **no `basePath` configured**. DeepTutor [`web/proxy.ts`](../../upstream/deeptutor/web/proxy.ts) forwards `/api/*`, `/ws/*` and `/files/*` to FastAPI, with special upload streaming paths and a login redirect; its [proxy policy](../../upstream/deeptutor/web/lib/proxy-policy.ts) also handles `/auth/callback` and `dt_token`. OpenMAIC [middleware](../../upstream/openmaic/middleware.ts) handles root app paths, access-code and owner-cookie flows, while its app emits root `/api/*`, `/_next/*` and SSE/event requests ([inventory](../INVENTORY.md)).

A gateway that merely strips `/tutor` or `/classroom` from incoming URLs cannot necessarily fix root asset, API, redirect, WebSocket/HMR, server-action, streaming-upload or cookie paths emitted by either app. Both apps use `/_next` and `/api` and would collide on a shared host without validated prefix support. [The Phase 0 routing spike](../SPIKES.md) is forthcoming; **no successful basePath or shared-origin test is claimed**.

## Proposed decision

Use an edge proxy (Caddy or Traefik, selected at implementation) to expose a single TLS entry and shell. **Prefer one origin with `/tutor/*` and `/classroom/*` only if the spike demonstrates that both full Next apps support prefixes without hidden breakage.** When that is not proven, **adopt dedicated first-party subdomains** for the two upstream apps, with the shell as the single entry point and central gateway login. Preserve their root-relative paths behind those subdomains.

Proposed path-prefix behavior, **conditional** on passing tests: shell at `/`, DeepTutor at `/tutor/`, OpenMAIC at `/classroom/`; proxy bridges APIs and WebSockets to their correct upstreams, forwards the original host/proto deliberately, and rewrites only known safe headers/locations. Never route one app's `/api` calls to the other. Browser-visible environment/base URLs, Next build settings, redirects and static asset references must all agree with the externally served prefix. No runtime rewriting of generated HTML/JS as the primary strategy.

For the fallback, use separate origins such as `tutor.<deployment-domain>` and `classroom.<deployment-domain>`, chosen from the actual deployment domain; both upstream apps retain `/`, `/_next`, `/api` and callbacks independently. The shell remains the navigation/account entry. Gateway SSO relies on a separately verified cross-origin trust design (server-mediated token exchange or narrowly scoped parent-domain session where appropriate); origin separation is **not** evidence SSO works.

## Options considered

1. **One-origin path prefixes after measured compatibility (preferred conditional target).** Clean browser entry and potential shared cookie context; requires prefix-capable Next builds, origin/callback handling and full transport validation.
2. **Separate upstream subdomains (recommended fallback and default while unverified).** Preserves upstream root paths and makes route collisions unlikely, but introduces cross-origin cookie, CSRF/CORS and navigation concerns.
3. **Catch-all reverse proxy that simply strips prefixes.** Inadequate for root-relative links, shared `/api` paths, `/_next` assets and browser-initiated connections.
4. **Iframe-only embedding or direct upstream ports.** Fails the cohesive entry/deep-link requirement or exposes inconsistent identity and TLS.
5. **Large patches to upstream routers and links.** Possible only with documented minimal scope and required patch approval; higher maintenance cost.

## Consequences and validation

Before choosing an origin topology, the spike must cover direct page loads, deep-link refresh, auth/login/redirect/logout/callback, static assets and Next chunk/HMR paths, backend `/ws` upgrade, OpenMAIC SSE/generation and agent sessions, streaming upload, downloads/export, long-polling/cancellation, Server Actions, cookies/Path/Domain/SameSite/Secure, CSP/frame ancestors, forwarded host, and 404 behavior. Verify these on **Windows and Docker** with browser+network evidence, then record exact commands/results in [SPIKES.md](../SPIKES.md) and subsequent parity/contract tests; do not mark any route working from static presence.

The proxy must maintain HTTPS, avoid trusting caller-supplied forwarding/auth headers, preserve sandbox and URL fetch policy, and keep internal services off public ports. Both app-specific cookie namespaces must be isolated from the shell's canonical session. A path-prefix build may need configuration or a small documented patch; no modification is authorized by this proposal.

Passing the routing tests would **not** clear a full/production release: [LICENSES.md](../LICENSES.md) still requires human resolution of LGPL `mathml2omml` in OpenMAIC and AGPL-or-commercial PyMuPDF in DeepTutor's full profile.

**G1 choice:** accept conditional path-prefix experiment with subdomain fallback, or select subdomains immediately. **Recommendation:** conditional path prefixes, subdomains until the spike proves they work. **Default without approval or conclusive spike:** ADR remains Proposed; no routing integration or production endpoint.

## Revisit when

- The routing spike finds a reliable prefix implementation or a break in uploads, WebSocket, SSE, callbacks, CSP or static assets.
- An upstream releases official `basePath` / reverse-proxy support.
- Shared-session security, custom domain policy, desktop deep links or load-balancer behavior requires origin separation.
- New application routes collide with the chosen shell or proxy namespace.
