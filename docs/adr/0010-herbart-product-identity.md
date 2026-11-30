# ADR 0010: Herbart product identity

Status: Accepted from the owner's request to choose and apply a philosopher-inspired educational name and a simple logo, 2026-11-30.

Choose **Herbart**, after Johann Friedrich Herbart. His philosophical work and role in educational theory fit the learning workspace; see docs/BRAND.md for the source and usage. An original geometric H/open-book-fold mark supplies a simple monochrome identity across existing dark/light/custom themes.

One brand definition in apps/shell/lib/brand.json drives first-party components, generated vectors and browser/application icons. Both native metadata adapters use the same name and shared icon paths in integrated mode. A minimal empty footer slot receives a first-party brand signature without replacing native React-owned content; engine attribution is preserved. Native file-based icon paths are handled by Caddy after the existing host authentication. Standalone native metadata/branding stays native.

This supersedes the temporary Learning workspace product label. It does not rename persistent storage/service identifiers, change a data format, alter provider settings, register OAuth clients, replace attribution or authorize publication. All other project requirements and gates remain. The owner explicitly delegated the naming/application decision; another naming permission request is unnecessary.

Verify actual document titles, header/logo identity, signed-out sign-in branding, decoded and byte-identical shared icons across all three origins, compact layouts and light-mode rendering. Record production evidence and the installed image IDs in STATUS.md.
