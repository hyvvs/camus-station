# Camus Atelier

Camus Atelier is the replacement identity delegated by the owner on 2026-11-30 (ADR 0011), inspired by Albert Camus. “Atelier” suggests a place to study, practise and make things. The everyday interface uses the shorter Camus wordmark; the full name identifies the app in browser titles and official account consent.

## Identity

- Full name: **Camus Atelier**; compact wordmark: **Camus**, title case.
- Mark: an open C with two book-page strokes. Original vector geometry authored for this project.
- Type: the existing Inter / Segoe UI / Arial UI stack, semibold. Keep the wordmark restrained and readable.
- UI mark: monochrome, inheriting the current theme's text colour. Favicons/application icons use pale ink on the graphite backplate for legibility at small sizes.
- Descriptor: **Your learning workspace**. Do not add slogans to product screens.

The canonical definition is apps/shell/lib/brand.json. The shared BrandMark/BrandSignature components, metadata and asset generator consume it. Small native metadata adapters use the same name and asset paths; production acceptance checks them against the canonical definition. Native engine names remain attribution and technical identifiers.

## Assets

Editable SVG exports under apps/shell/public/brand:

- logo.svg / logo-light.svg — transparent dark/light mark.
- wordmark.svg / wordmark-light.svg — mark and wordmark.
- icon.svg — application icon; icon-192.png / icon-512.png and apple-touch-icon.png are raster exports.
- favicon.ico — 16/32/48 pixel PNG-backed Windows/browser icon.

npm run build/dev regenerates these assets and the same files under /desktop/brand for all three integrated origins. The exact already-installed Sharp 0.35.5 version is promoted to a pinned development dependency for SVG rasterization; it is covered by the existing unmodified dynamic-library local-use approval. No new package version or font asset was introduced. See THIRD_PARTY_LICENSES.md; preserve the existing release review.

## Applied surfaces

Shared desktop header/footer, compact mobile identity, sign-in heading, shell metadata/application name, both opt-in native browser titles/icons, a shared classroom footer signature, and consistent guided-tutor labels. Native credits are explicitly labelled as the classroom engine. Caddy serves the shared favicon/Apple icon on integrated native file-based icon routes after the existing authentication checks. Stock native builds retain their own titles/icons and attribution.

Existing service names, origins, volume names, session/data keys and provider registrations retain their compatible identifiers. Official application registration uses Camus Atelier. Existing host/service/data identifiers stay compatible; historical Herbart evidence remains historical.
