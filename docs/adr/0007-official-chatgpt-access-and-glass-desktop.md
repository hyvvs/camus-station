# ADR 0007: Official ChatGPT access and unified glass desktop

Status: Accepted by owner, 2026-11-30. Implementation acceptance pending.

## Decision

The owner's current briefs supersede AGENTS rule 5, the account-access gate and the order in ADR 0006 only as described here. Build the official Sign in with ChatGPT flow and a session-scoped internal provider bridge according to CHATGPT-LOGIN.md. Never collect passwords/cookies, use undocumented endpoints or import another application's credentials. Retain API-key, OpenRouter and local-model paths. A user may consume only their own authorized plan. Credentials remain encrypted and local under that user's control; no runner receives them. Public/paid/multi-user hosting is not authorized. No upstream account flow is asserted compliant until inspected.

Build one shared material, appearance engine, navigation, command and settings infrastructure according to UI-STANDARD.md and DESKTOP-EXPERIENCE.md. All upstream features remain accessible. Use configuration and proxy styling before minimal recorded skin patches; behavior budget 50 changed lines, separate skin budget 150 per upstream. Larger changes still require approval. Hub folder storage is canonical; OpenMAIC receives instructions, and executable resources use the separate skill runner.

## Order and gates

Requirements and reference assets; shell Home plus theming spike and production screenshot/rubric; owner visual approval; verify FastAPI+Caddy already done; official ChatGPT login and bridge with mock tests and owner real login; shared chrome/skinning with side-by-side evidence and owner approval; live Socratic acceptance including Ollama 7-8B; Hub; runner/compatibility/native usage; all remaining parity. The addendum's appearance, shortcuts, palette and centralized settings remain mandatory, not implied complete by a Home skin. Every new screen stops for screenshot approval. G1 is approved; G2 is not reached. No merge/release/public hosting.

## Evidence

2026-11-30 clean checkout phase1/unified-foundation at 76b3e66. DeepTutor tree matches v1.7.4; OpenMAIC has the documented 49-line owner-verifier delta from v1.5.0. Gateway baseline: 88 run, 87 passed, one Windows symlink skip; contracts 29 passed; shell 10 passed. Nine owner containers run on loopback 8081. The 8080 preview and all persistent volumes are preserved. These are component/startup checks, not whole-product parity.
