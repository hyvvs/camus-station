# ADR 0012: Camus Station and direct personal workspace

Status: Accepted from the owner's 2026-11-30 instructions. Implementation security review and acceptance are tracked in STATUS.

The owner explicitly chose "Open directly; connect AI in Settings" when asked whether removing local accounts meant direct personal access or mandatory ChatGPT sign-in. Remove local username/password prompts from this private desktop deployment. ChatGPT is an optional provider connection, not a requirement to open local learning data. Retain native owner IDs and data; no account or learning records are deleted.

The name is Camus Station throughout the desktop, titles and consent; the mark is two offset oblique planes, with no letter/book imagery. Technical IDs and the existing encrypted-vault derivation context stay compatible.

Identity boundary: only the loopback owner overlay enables direct access. The actual owner stack was inspected: Caddy alone publishes 127.0.0.1:8081; gateway, native API/web, classroom, database, runner and Redis publish no host ports. Configuration must reject every non-HTTP/non-loopback origin in this mode. Origin/CSRF and trusted Caddy credentials remain mandatory. Remote/general deployments retain their existing account gate.

Native auth stays enabled and native source/auth code is unchanged. A first-party deployment wrapper may expose one private endpoint on the existing unpublished native API, requiring the private service secret, fixed owner lookup and no caller-selected identity. It uses the native token issuer for the existing owner ID. Caddy denies every /internal/* route. The gateway verifies the resulting native session before issuing opaque host-only browser cookies. No native/provider secrets go to JavaScript, logs, URLs or skills. There is no new listener, public port, role expansion, password bypass in the native implementation, or data-format migration.

Tests must cover wrong/absent service secret, forbidden/remote modes, Origin/CSRF, fixed native owner/role, token issuance/readback, direct opening and reload, host SSO, existing data, ChatGPT-independent operation, all internal-route denials and preservation of other deployments. The original 118 requirements remain; this owner decision replaces only the local password-account UX.
