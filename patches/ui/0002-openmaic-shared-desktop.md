# OpenMAIC opt-in shared desktop adapter

Pinned v1.5.0 plus separate owner-verifier behavior patch. Root-only skin adapter: same-origin stylesheet/script, content boundary, generic integrated title and native module marker, enabled only with runtime MERGE_DESKTOP=1. All theme/i18n/device/model/owner providers, classic home options, classroom Learn/Edit/export, workspace extension slots and sandboxing remain. No workbench flags are enabled.

Host nav slots alone do not cover the default classic home and full-screen classroom. The opt-in root seam avoids duplicated desktop components or streamed HTML/RSC rewriting. The shared bundle/material lives first-party under apps/shell and Caddy serves it on /desktop. Skin diff stays below 150 changed lines; the 49-line behavior patch is counted separately.

Pre-patch Windows vitest baseline: 16346 passed, 40 failed, 922 skipped; 17 failed files, 1248 passed, 46 skipped. Existing timing/platform/fixture failures are not treated as successes. Full log ignored under .phase0-artifacts/desktop-baseline-classroom.log. Production/native browser evidence and post-patch results recorded in STATUS. Eligible for upstream offering as an optional host hook; no contribution published.


Appearance follow-up (ADR 0009): prepaint uses the host's public palette in integrated mode. The native theme provider follows canonical resolved mode and forwards explicit light/dark/system choices to the host rather than writing a competing preference. Standalone behavior remains. The follow-up skin delta is 21 changed lines, in addition to the original 11-line seam; below the 150-line budget. The independent owner-verifier behavior patch remains 49 lines and is unchanged.
