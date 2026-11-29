# ADR 0006: FastAPI, Caddy and a real skill-chat vertical slice

- Status: Accepted by owner, 2026-11-29. Implementation and verification remain in progress.
- Supersedes framework/proxy selection in ADRs 0001–0003; their security, identity mapping and migration constraints remain.

## Decision

Use FastAPI for the Python gateway, preserving the existing tested domain logic. Use Caddy for HTTP reverse proxy, WebSocket upgrades and streaming; no handwritten generic proxy. Prefer separate local origins until path-prefix compatibility is proven. Edge must strip spoofable identity assertions, restrict direct service access and use verified gateway/native identity exchanges. Never forge upstream tokens or use anonymous/shared-owner mode as multi-user SSO.

Skill commands are intercepted at the gateway: resolve enabled/pinned skill and permission, then send an ordinary message with the skill loaded via each upstream's supported interface. Do not patch dispatchers; any unavoidable upstream patch must be under 50 changed lines, separately committed and documented. Preserve native commands, streaming, session ownership and cancellation. Keep runtime authority upstream.

Order: reverse proxy and single sign-in; real Socratic DeepTutor streamed conversation with model configured in Settings and durable state across restart; Hub install/search; runner; compatibility; native dispatch; remaining parity rows. Produce production browser screenshots at 1440×900, not mockups. UI brief path is currently missing in the checkout; no compliance claim until it is supplied or located in the approved root.

## License and verification

Local development/builds have specific owner license approvals in LICENSES.md. PyMuPDF is optional, off by default and personal/development only, never distributed. Human license review remains a release gate. No data migration, provider-account OAuth expansion or public release is authorized.

Verify Caddy with actual WebSocket and incremental HTTP events, verify both native sessions and logout/negative auth, then real model stream and restart on Windows and Compose. Existing component tests are necessary but not sufficient. Record exact results and do not promote full rows prematurely.
