# ADR 0003: Gateway identity with separate verified upstream session adapters

- **Status:** Proposed — **G1 human acceptance required**
- **Date:** 2026-11-29
- **Decision scope:** Unified account and SSO contract; no migration or authentication bypass authorized
- **Depends on:** [ADRs 0001](0001-architecture.md) and [0002](0002-routing.md)

## Context and evidence

DeepTutor's backend supports optional local and multi-user auth, roles, learner/guardian access, and token handoff. Its [auth router](../../upstream/deeptutor/deeptutor/api/routers/auth.py) issues/checks its own `dt_token` cookie or Bearer header; the [Next proxy](../../upstream/deeptutor/web/proxy.ts) checks token shape/expiry for page gating, but backend verification is authoritative ([proxy policy](../../upstream/deeptutor/web/lib/proxy-policy.ts)). The [inventory](../INVENTORY.md) finds **no confirmed generic external JWT verifier** in DeepTutor v1.7.4. Directly copying or forging `dt_token` would be unsafe.

OpenMAIC identifies a request's owner via [`lib/server/identity/`](../../upstream/openmaic/lib/server/identity), with a **host registration seam** `configureOwnerAuthentication()` invoked once before request resolution; the pinned [hosting guide](../../upstream/openmaic/packages/docs/content/docs/hosting.mdx) specifies ordered auth methods, per-request principal/roles, invalid-credential failure, and a **host-owned signed JWT verification recipe**. The recipe is an example, not an integrated gateway implementation. Default anonymous, Compose single-user and shared-team modes are unsuitable as multi-user SSO. Owner IDs partition data, runs and assets; anonymous claims can irreversibly reassign data. The current [middleware](../../upstream/openmaic/middleware.ts) also gates access codes and creates anonymous owner cookies.

The gateway must not broaden an upstream user's access, conflate learners/guardians, turn invalid credentials into anonymous access, or bypass OpenMAIC's publication roles. **Phase 0 has not shown a working combined sign-in.** Its results belong in the forthcoming [SPIKES.md](../SPIKES.md).

## Proposed decision

Use **`services/gateway` as the source of truth for signed-in account identity and session lifecycle**. Expose one shell login/logout and short-lived, audience-scoped signed assertions for adapters. Define versioned, opaque stable subject mappings in `packages/contracts`, with a migration plan for existing users; never assume DeepTutor user IDs and OpenMAIC owner IDs already match.

- **OpenMAIC adapter:** register a host-owned method at process boot through the documented `configureOwnerAuthentication()` seam, verifying signature, issuer, audience, expiry and subject. Strip client-supplied identity/forwarding assertions at the trusted edge and issue a gateway-signed token only after gateway session verification. Explicitly return **invalid** on a present invalid credential and **not-applicable** only on an absent one. Preserve owner scopes and map only approved roles (including `course:publish`). For authenticated multi-user mode, investigate `anonymousFallback: false`, `OWNER_ANONYMOUS_PREMINT=false` and Compose's `OWNER_SINGLE_USER=false`, subject to source tests. Registration may need a minimal documented upstream host file patch or supported build-time overlay; avoid editing unrelated upstream code.
- **DeepTutor adapter:** independently prove a supported, secure path for the gateway to establish a valid **DeepTutor-issued** session and bind it to the same account (using existing auth APIs/handoff if feasible). If no supported identity bridge exists, propose the **smallest** server-side external-identity verifier/session-exchange patch with strict issuer/audience verification, account mapping and rollback; record it in `patches/deeptutor/` and obtain human approval before implementing. Preserve `dt_token` semantics and existing admin, learner/guardian grants, account lifecycle and CLI/native auth.
- **Browser and API:** one gateway HttpOnly Secure/SameSite session with CSRF protection, narrow cookie domain/path, session rotation/revocation and proper logout across both apps. Keep upstream session cookies separate. Ensure HTTP, WebSocket, SSE and background operations are individually authorized; never trust an unverified `x-user`/owner header or a proxy's mere presence.
- **Migration:** account binding is explicit, auditable and reversible where supported. **Do not automatically call OpenMAIC owner claim**, merge anonymous libraries, change owner IDs, or rewrite DeepTutor user records without a separate migration decision and rollback evidence.

This ADR concerns **product SSO only**. Experimental DeepTutor **Codex OAuth/account-based model access** remains off by default/feature flagged and requires its **own** vendor-terms decision under [AGENTS.md](../../AGENTS.md). It is not an identity bridge or a right to scrape provider sessions.

## Options considered

1. **Canonical gateway + native upstream session adapters (recommended).** Preserves authorization enforcement in each product but requires a proven DeepTutor exchange and OpenMAIC host registration.
2. **Use DeepTutor as the only identity provider.** Could reuse accounts but couples shell/other services to DeepTutor roles and lacks a verified external-token route for OpenMAIC without an adapter.
3. **Use OpenMAIC anonymous/single/shared owner for every gateway user.** Simple setup but risks cross-account data exposure or loss of isolation; unacceptable for account-based multi-user parity.
4. **Forward unsigned headers or mint `dt_token` directly.** Cannot be trusted, skips upstream verification and violates auth boundaries.
5. **Make users sign in twice.** Operational fallback for a spike only; does not meet unified sign-in C2.

## Consequences and verification

The gateway must run a secure session store/signing-key lifecycle and handle account provisioning and revocation. Integrations need contract tests for valid/expired/forged/no token; disabled, wrong issuer/audience, owner collision, roles, learner/guardian access, explicit logout, session refresh, WebSockets, requests from direct upstream ports, cross-owner reads/writes and the OpenMAIC claim boundary. Match OpenMAIC middleware and Server Action behavior; direct service access must be isolated at the network layer. Set and inspect cookie attributes under the chosen routing arrangement.

Identity acceptance also would **not** permit full/production release before [the separate LGPL and AGPL/commercial license gates](../LICENSES.md) are resolved.

**G1 decision:** approve the gateway identity architecture **subject to the DeepTutor auth spike** and any patch/license gate; do not promise working SSO before runtime evidence. **Recommendation:** gateway + native-session adapters. **Default without approval:** remain Proposed, retain upstream auth intact, no automatic owner claims or account mapping, no Phase 1 SSO deployment.

## Revisit when

- The DeepTutor spike proves an existing supported bridge or demonstrates that a patch is unavoidable/too large.
- OpenMAIC changes the owner hook, request handling, or authorization model.
- The routing domain topology changes, or the gateway session threat model changes.
- Existing data needs an irreversible owner migration or DeepTutor learner/guardian semantics require a richer identity contract.
