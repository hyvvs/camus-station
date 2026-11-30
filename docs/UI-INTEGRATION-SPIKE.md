# Shared chrome and theming spike

2026-11-30, pinned DeepTutor v1.7.4 / OpenMAIC v1.5.0. The initial source inspection below preceded the implemented adapter described at the end. Current production evidence is in qa/2026-11-30-desktop/REVIEW.md; whole-product visual parity remains unverified.

## DeepTutor

`web/components/ThemeScript.tsx` reads `deeptutor-theme` before paint and supports `dark` plus `theme-glass`. `web/app/globals.css:210` defines card/popover/foreground/primary/border/input/ring and semantic status tokens; body uses a radial backdrop and surface cards already support blur. These are useful projection hooks, but enabling native Glass alone does not reproduce the shared material or navigation. Theme storage is origin-specific.

`web/components/layout/AppShell.tsx` accepts sidebar and pageBar React nodes, renders its own mobile header and providers. Workspace and utility layouts supply native navigation; Settings has an independent layout. No general documented chromeless query switch was found in the inspected layout/context entry points. Pure CSS hiding navigation would lose tools unless every route/action is preserved in shared chrome. Recommended: inject the shared chrome through one small opt-in adapter at layout seams; suppress only duplicated navigation, retain providers/page actions and expose all tools. Audit selectors/route groups and count exact patch lines before the implementation. Target <=150 skin lines; ask before exceeding it.

## OpenMAIC

`app/layout.tsx` mounts ThemeProvider, identity guard, locale initialization and WorkbenchShellExtensionsProvider. `lib/hooks/use-theme.tsx` toggles the dark class and stores `theme`; shared semantic variables can be projected into `app/globals.css`. `lib/workbench/shell-extensions.tsx` provides nav, account identity/actions and home slots without replacing runtime functionality. `components/workbench/workspace/WorkspaceShell.tsx` describes a full-viewport workbench; `app/workspace/page.tsx` documents suppression of a global header on that route. These comments do not establish a universal embed switch or active workbench availability. Its flags are off by default; preserve classic home, classroom Learn/Edit, mobile, dialogs and every route. Inspect their actual chrome seams before the skin patch, use the host slots where possible, and stay within the separate 150-line skin budget.

The existing 49-line owner authentication patch uses configureOwnerAuthentication at the host seam. Environment configuration selects the opt-in hook; configuration alone cannot implement the missing signed assertion verification. It is a behavior patch, not a visual patch. Its exact record remains in patches/openmaic/0001-gateway-owner-auth.md.

## Proxy CSS injection

Caddy currently performs forward authentication, identity-header stripping, streaming and reverse proxying on three separate loopback origins. It does not transform HTML responses. Stock `reverse_proxy` header controls cannot inject a stylesheet or shared React chrome into an HTML body. Avoid adding an unreviewed Caddy module or rewriting streamed/RSC responses. First use native themes and a static stylesheet link through a minimal, recorded layout adapter; serve shared versioned assets through gateway-owned routes on each origin. A CSS-only injection cannot supply functional unified commands/settings.

## Preferences and navigation

Home now establishes first-party CSS tokens, Motion presets, Lucide icons, implemented action metadata and per-device appearance controls. Origin-local storage is not cross-origin synchronization. Later work must make gateway preferences canonical and project validated public theme values to each origin; never place credentials in theme payloads or use broad postMessage access. No iframe-only integration is planned, and sandboxed generated HTML keeps its opaque origin.

All current native destinations remain reachable through SSO links and the All learning tools control. Native Chat/Settings/Library/classroom still display their existing chrome until the separately reviewed integration step. Full navigation inventory and all-module settings/theme/shortcut propagation remain acceptance work, as do custom theme/background management and shortcut editing. C39-C54 are not promoted by this spike.

## Validation gates

After Home approval: audit every route group's layout hooks; verify theme variables with real native pages; implement minimal opt-in adapters with patch records; run upstream suites and SSO/streaming contracts; collect side-by-side production 1440x900 captures and scores for Home, Chat and classroom; stop for owner approval. Every less-used screen must retain functionality under shared chrome.

## Implemented adapter (2026-11-30)

ADR 0008 moves shared desktop integration ahead of official account login at the owner's request. `apps/shell` is the canonical component/token/action source and also produces the native bundle with pinned build tools. Native CSS resets are scoped to the separate desktop React root using @scope; a separate opt-in token projection skins native UI. Native React-owned content is never reparented. Root layout hooks preserve providers and add only the host assets/content boundary. Tutor history/workspace tools use the existing drawer, with a host toggle event and state markers, rather than a competing rail. The native mobile header is suppressed only in the integrated projection, replaced by that functional shared control. Settings categories remain contextual; their functions/configuration are not rewritten.

Canonical appearance now lives in authenticated gateway owner records, with one schema, strict validation, CSRF/Origin and revision conflicts. All origins refresh on focus and before initial use; three separate stores are not maintained. Anonymous device-local preference fallback remains. Model settings, i18n, custom themes/background management and editable shortcuts are still separate acceptance work. Native theme controls and settings category integration require complete propagation/behavior acceptance before C49/C54 can be promoted.

Exact production builds, baseline failures, responsive checks, sampled contrast and side-by-side review are recorded in STATUS and docs/qa/2026-11-30-desktop/. The adapter is an integration checkpoint, not a claim that every native feature screen is visually accepted.
