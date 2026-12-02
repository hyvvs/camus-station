# Browser preservation before continuous navigation

2026-12-02, bounded S2-02/S2-03/S8 preparation. Actual owner browser state
is now preserved privately and copied unchanged to the shared Shell origin,
with independent downloaded readback. The continuous UI is not installed yet.
No whole parity row or stage is accepted by this checkpoint.

## Behavior and safety

The temporary operator page reads existing origin-local raw preferences, tab
storage and every enumerated IndexedDB database through normal browser APIs.
Each database is one read-only transaction. It neither guesses database names
nor loads original React startup code, so collection cannot trigger upstream
legacy imports or version upgrades. Structured graph encoding preserves binary
File/Blob data, IDs/keys, cycles, aliases, dates, typed buffers, unknown fields
and raw invalid/duplicate-looking preference JSON.

The local file-picker preview merges only identical overlaps. Different source
or target preferences/databases block copying. Application rechecks the preview,
creates only absent databases with original schemas/indexes/keys/records, and
compares readback. Existing different data is never overwritten. Original origins
and exact private exports stay available. No Home-plan-to-native-card conversion
or other native format/schema change is performed; ADR 0020's field-mapping and
migration approval gate stays open. This is a one-time operator utility, not a
new product settings/library or parallel writable data authority.

The four exact maintenance files are explicitly opt-in on the three fixed local
hosts. GET/HEAD only, no cookies/Authorization forwarded, no-store, no-referrer,
no-sniff and CSP connection/framing denial. Native pages/APIs still require auth;
private issuers and unknown hosts remain blocked. No user payload is sent to any
server: selected files are decoded and copied inside the browser only.

## Actual validation

- `node --test apps/shell/tests/*.test.mjs`: **66 pass, zero failures**,
  including ten preservation/conflict/origin tests; native sources unchanged.
- `node deploy/tests/check_browser_backup.cjs`: fresh synthetic Chromium actual
  download plus UI copy/readback/idempotence/concurrent-edit refusal pass. Original
  v1/v40 schemas are not upgraded; File/Blob/typed/date/bigint values and all 150
  raw plan rows/unknown/malformed preferences survive. Wide/narrow layout and
  CSP no-network checks pass. [Receipt](synthetic-browser-receipt.json).
- Edge disabled/enabled and original HTTP/SSE/WS/secret-boundary checks pass.
  The actual installed Shell image **93fd1a68** serves byte-identical maintenance
  files through Caddy **4c6e91c6** on all three hosts, including HEAD. [Actual
  Shell edge check](real-shell-edge.log), [native proxy guards](proxy-guards.log).
- The first maintenance attempt correctly rolled back when real Next.js replaced
  cache/referrer headers. The final proxy overrides the upstream response using
  Caddy's [header_down](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)
  directive. The actual-image test now covers the failure the synthetic proxy
  alone did not catch. Disposable containers/network were removed.
- Actual Brave exports are hash-verified outside Git. Reviewed unchanged-schema
  copy succeeds; a separate export from the shared origin independently matches
  every source preference, schema/index/key/record. No original origin was deleted.
  No owner content or private inventory/hashes is included in this evidence.
- Temporary maintenance exposure uses the existing Shell/Caddy image bytes.
  Native/Gateway container IDs, every volume and the existing ChatGPT learning
  reference/default stay unchanged. [Sanitized receipt](owner-preservation-receipt.json).

## Limits and next step

IndexedDB does not expose a store's next auto-increment counter without a write;
that hidden counter cannot be transferred by this browser-only tool. All existing
keys and auto-increment schema flags are preserved. Different databases are not
one atomic snapshot. In-memory edits and other tabs' sessionStorage are not
exported; original tabs are retained. The source and target stores remain intact
on failure; a partial target copy must be reviewed before retrying. This utility
is not a general full-app backup/restore or approved native plan migration.

Next: fresh clean-shutdown server backup, exact-image continuous frontend/Gateway/
Classroom installation and rollback validation, then real installed navigation,
state/session/restart checks. Optional 25-module owner activation and all configured
capabilities, canonical Settings/context/Skills/materials, three equal journeys,
polish and all 118 requirements remain mandatory.
