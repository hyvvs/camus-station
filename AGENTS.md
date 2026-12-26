# AGENTS.md: Rules for the DeepTutor + OpenMAIC merge program

Read this first, every session. Then `docs/STATUS.md`, `docs/EXECUTION-PLAN.md`, `docs/MERGE-PROGRAM.md`, then your task.

## 0. Mission
Build ONE product, in one place, that does everything both upstream projects do:
- **DeepTutor** (HKUDS/DeepTutor, Apache-2.0): agent-native tutoring workspace. Python 3.11+ / FastAPI backend, Next.js frontend.
- **OpenMAIC** (THU-MAIC/OpenMAIC, MIT root): multi-agent interactive classroom generator. TypeScript / Next.js, PostgreSQL 16.

"Does everything they do" is defined by `docs/PARITY-MATRIX.md`: every row must be fully implemented and verified working in the merged build, with evidence. No stubs, dropped rows or scope deferrals without an explicit written owner decision. Phases order work, not scope.

## 1. Strategy (decided; change only through an ADR)
**Thin integration layer, thick upstream.**
- Both upstreams live unmodified-as-possible in `upstream/deeptutor` and `upstream/openmaic` (git subtree or submodule pinned to release tags). Never reformat, reorganize, or mass-edit upstream code.
- New code lives in our own directories: `apps/shell` (unified entry/navigation), `services/gateway` (auth, routing, settings sync), `packages/contracts` (shared types/OpenAPI), `deploy/` (compose, proxy), `docs/`.
- Any change inside `upstream/*` is a **patch**: smallest possible, one logical change per commit, commit message `patch(deeptutor|openmaic): ...`, recorded in `patches/<upstream>/NNNN-name.md` with why it is needed, and whether it can be offered upstream. Prefer configuration, adapters, and proxies over patches.
- UI-skin patches have a separate budget of about 150 changed lines per upstream, recorded in patches/ui/. Behavior patches remain about 50 lines. Prefer upstream config/themes, then proxy CSS, then recorded minimal patches. Ask before exceeding either budget.
- Do not port Python to TypeScript or the reverse. Run both runtimes as services.
- Keep upstream remotes (`upstream-deeptutor`, `upstream-openmaic`) and follow `docs/MERGE-PROGRAM.md` section 7 to pull upstream releases and security fixes.

## 2. Hard rules
1. **Licenses.** Preserve every LICENSE, NOTICE, and copyright header. Maintain `THIRD_PARTY_LICENSES.md`. Apache-2.0 and MIT are compatible; OpenMAIC's `packages/mathml2omml` is **LGPL-3.0-or-later**: keep it as an unmodified separate package and do not statically merge it into proprietary code. **Ask first** before adding or enabling any dependency or integration with GPL, AGPL, LGPL, SSPL, or unknown license (for example some optional document parsers). Do not use upstream project names or logos as our product name or branding. Not legal advice; a human reviews before any public release.
2. **No feature loss.** Do not remove or disable an upstream feature without a human decision recorded in an ADR.
3. **Single source of truth** for each shared concern (provider/model settings, identity, knowledge bases, learner memory, i18n, theme). Until consolidated, a sync layer generates the other system's config from ours. Never hand-edit generated config.
4. **Security.** Both upstreams have shipped security advisories (SSRF, DNS rebinding, XSS, framework RCE patches). Track advisories for both and for Next.js. Never log secrets or learner content. Keep upstream's sandboxing and SSRF protections intact. No secrets in the repo.
5. **Account-based model access.** Owner authorized the official Sign in with ChatGPT flow only (2026-11-30, ADR 0007; docs/CHATGPT-LOGIN.md). Verify current official sources before implementation. No passwords/cookies, scraping, undocumented endpoints, imported credentials, shared plan usage or general-purpose token bridge. Encrypted credential persistence is local under the user's control; never expose it to skills. Audit the upstream experimental provider before reuse. New access outside this scope still needs owner approval.
6. **Untrusted content stays untrusted**: uploaded materials, web pages, model output, generated classroom HTML. Generated interactive content runs sandboxed. Never weaken upstream sandboxing or CSP.
7. **Windows is a first-class dev environment.** Scripts must work in PowerShell and in Docker; no bash-only tooling without an alternative.
8. **Pin everything**: upstream release tags, Docker image digests where practical, lockfiles. Reproducible from a clean clone.
9. **Tests are the safety net.** Run each upstream's own test suite as a baseline before any change and after every upstream sync. No change merges with a regression in either.
10. **Evidence over claims.** Report real command output, real screenshots, real test results. Never mark a parity row done without evidence recorded in the matrix.
11. **Skills are untrusted content.** Skill scripts, commands and enabled plugin hooks execute only in a contained non-root runner with container memory/time/process limits, not a Node-breaking virtual address-space cap. Network and approved workspace reads/writes are allowed: ask once per skill (Allow / Always allow / Not now), not per action; trusted sources and starter pack are pre-approved and Settings provides Trust all skills. No provider credentials, account data, other users' files, host or app data. Install scans are informational, with severe warnings and Install anyway; licensing gates still apply. Pin versions. Render HTML in an opaque sandboxed frame with narrow Reply/Copy bridge and per-page network choice. No host installers or weakened SSRF/sandbox/CSP protections. See `docs/SKILLS-HUB.md` §4.
12. **Universal skill compatibility.** Never refuse a skill solely because it was written for another agent (Claude Code, Codex, Cursor or others). Translate agent-specific features through the compatibility layer in `docs/SKILLS-HUB.md` §2b, degrading unmappable parts to clearly labeled Instructions only and offering Run anyway for the safe parts. Compatibility never bypasses licensing, user permissions or sandbox/security rules.
13. **Native usage parity and continuous skill chats.** Each skill must support its own documented modes (§2d), including typed commands/flags/help, natural language, config, workspace/subject rules, plain-chat prompts, CLI/API, other agents, scheduling, questions, nested calls, files and progressive loading. The Hub, forms and resumable skill chats (§3b) are additional equivalent paths, not substitutes; preserve active/paused state and up to three ordered skills across restart, context compaction and model switch. Commit the usage-test list and report: every documented usage executed, >=90% overall and 100% for all three starters. Do not promote incomplete rows.
14. **Owner decisions 2026-11-29.** Local development/builds approved for Sharp/libvips (unmodified, dynamically linked), mathml2omml (separate unmodified package), book-study and HTML bundled dependencies; PyMuPDF development/personal only, optional/off by default in Compose and never distributed. See docs/LICENSES.md; mandatory license review before public release. FastAPI gateway, Caddy reverse proxy, gateway-level skill invocation interception (ordinary messages with skill loaded; no dispatcher patches unless unavoidable, under 50 lines and documented). Order updated by ADR 0008: Home and theming spike; refine and carry shared chrome/appearance into both native apps with visual approval; unified settings/provider access including the official ChatGPT bridge; live Socratic; Hub; runner/compatibility/native dispatch; all remaining rows. FastAPI/Caddy verification already exists. Production 1440×900 home and skill-chat screenshots; no dead controls or scaffolding language. Follow docs/20-ui-fidelity-brief.md when available.

15. **Owner dependency approval 2026-12-01.** The owner explicitly approved local development/personal use of ReportLab 5.1.3's unmodified DarkGarden GPL font and NumPy 2.4.6 / FAISS CPU 1.16.0's unmodified shared GCC runtimes (GPL with GCC Runtime Library Exception; libquadmath LGPL). Retain notices and replaceability. This resolves the exact pending dependency question; do not ask again for this scope. Public distribution and other unknown/restricted dependencies remain separately gated. Existing PyMuPDF personal/development/default-off/non-distribution restrictions remain. See docs/execution/NATIVE-KNOWLEDGE-DEPENDENCIES.md.

16. **Owner additional dependency approval 2026-12-01.** python-telegram-bot 22.8 (LGPL-3.0-only) and edge-tts 7.4.2 (LGPL-3.0-only AND MIT) are explicitly approved for local development/personal use, unmodified with notices and replaceability retained. Do not re-request this scope. Public distribution and actual service/account access retain their existing gates. Exact candidate: docs/execution/NATIVE-SERVICE-DEPENDENCIES.md.

17. **Owner complete service profile approval 2026-12-01.** All 32 exact wheels in docs/execution/native-services-candidate.json, HTTPX 0.29.0 to 0.28.1 and existing Node 22.23.4 reuse are explicitly approved for local development/personal build and isolated testing. The owner acknowledged the WeCom MIT publisher notice gap; preserve declarations/notices and keep public distribution gated. Do not ask again for this exact profile. Owner installation/data/credentials/account connections and release permissions are not changed. See docs/execution/NATIVE-SERVICE-DEPENDENCIES.md.

18. **Owner test utility approval 2026-12-01.** procps and libproc2-0, both Debian 2:4.0.4-9 (original GPL-2.0+/LGPL-2.0+/LGPL-2.1+ notices), are explicitly approved unmodified for isolated local development/personal test-image use with notices retained. Do not ask again for this scope. No owner/app runtime or release change. Exact signed-package hashes and decision: docs/execution/NATIVE-TEST-SYSTEM-DEPENDENCIES.md.

19. **Owner LiteParse approval 2026-12-01.** The exact LiteParse 2.14.2 wheel/original parser-liteparse local development/personal profile in docs/execution/native-liteparse-candidate.json is explicitly approved unmodified with retained notices, including disclosed publisher/binary-source notice gaps and unmodified MPL components. Do not ask again for this scope. No owner installation/default/connection change or public distribution is granted. See docs/execution/NATIVE-LITEPARSE-DEPENDENCIES.md.

20. **Owner Office/OCR approval 2026-12-02.** The exact 135 Debian packages/headless LibreOffice 4:26.8.3.1-0+deb13u1 profile and pinned English tessdata_best asset in docs/execution/native-office-candidate.json are explicitly approved unmodified for isolated local development/personal use, with original notices retained and public distribution gated. This includes runtime procps/libproc2 scope. Do not re-request this exact profile. No owner installation/data/default/account connection change is inferred. See docs/execution/NATIVE-OFFICE-DEPENDENCIES.md.


21. **Owner remaining-engine profile approval 2026-12-02.** The owner explicitly answered "Approve this exact local engine profile" for the complete docs/execution/native-final-engines-candidate.json: 87 runtime wheels, Pycairo/ManimPango source builds, four build-tool wheels, 298 exact Debian archives, original 41-package Video Lesson runtime and 14 parser assets, plus PyMuPDF 1.26.7 to 1.28.2 and Typer 0.29.3 to 0.27.3. Approved only for isolated local development/personal build/tests, retaining notices and acknowledging the disclosed PyMuPDF/Pycairo/GPL media/Remotion/custom/publisher/binary-source gaps. Do not request this exact scope again. Public distribution stays gated; no owner installation/data/accounts/defaults/telemetry permission is inferred. See docs/execution/NATIVE-FINAL-ENGINES-DEPENDENCIES.md.


22. **Owner native desktop distribution approval 2026-12-10.** The owner explicitly approved the exact 241-package native desktop distribution profile in docs/execution/desktop-client-candidate.json, including original publisher notices, all five unmodified MPL-2.0 source archives and the disclosed objc2 Apple-SDK-derived-work notice caveat. This resolves that exact public native-client profile review; do not ask again. Preserve notices/sources and honest unsigned/not-notarized scope. Personal-only engine image profiles remain private under their existing approvals. The owner reaffirmed: finish automatic first-time setup, publish verified Windows/Mac installers, then resume UI coherence, preserving all functionality/data and C: reserve.

23. **Owner registry comparison approval 2026-12-18.** The owner approved both exact [registry manifests](THIRD_PARTY_LICENSES.md#pinned-registry-inventory-18-december-2026) for isolated local testing only. Scope is Linux amd64 `58511db0cda0` and arm64 `1d406f005583` under the recorded 1.7.4 index. Retain all notices. This does not authorize changing the installed runtime, using personal data, contacting live providers or redistributing either image.

## 3. Upstream instruction files
Each upstream ships its own `AGENTS.md`. Inside `upstream/*`, follow it for code conventions (it applies to files in that directory), but this root file wins on strategy, licensing, and workflow.

## 4. Workflow (the repo is the memory; chats restart with summaries)

- **Owner clarification 2026-12-02:** every increment must be functionally connected and visibly/behaviorally Camus, including advanced native panels, dialogs, popovers, errors and conditional states. Audit control redundancy/correctness, responsive geometry, contrast and shared state during integration. Replace system-owned upstream branding with Camus Station while preserving legal attribution, technical IDs and learner content. Follow the consolidated `docs/EXECUTION-PLAN.md` and `docs/execution/quality-gates.json`; UI coherence is not deferred to final polish.
- Start every session with the `lyceum-session-start` skill (copied into `.agents/skills/` from the Lyceum repo, with its project names changed), end with `lyceum-handoff`. Decisions go in ADRs (`docs/adr/`), progress in `docs/STATUS.md`, requirements in `docs/MERGE-PROGRAM.md` and the parity matrix.
- Run `python deploy/check_execution_plan.py` before a handoff to check requirement/task coverage.
- Follow `docs/EXECUTION-PLAN.md`: resume the next ready active task, preserve all 118 parity requirements, update task/evidence status at green checkpoints, and add enhancements only when they solve an observed user problem without bloat.
- One phase task per chat where possible. Commit at every green checkpoint on a short-lived branch; open PRs; do not merge without human approval.
- Keep this file under about 25 KB.

## 5. Approval gates (stop and wait for the human)
- **G1:** approved by the owner in the current briefing. Historical incomplete baselines remain recorded; G2 remains open.
- **Visual screens:** production 1440x900 screenshot, rubric and owner approval after each new screen (UI-STANDARD.md).
- **G2:** after Phase 1 (unified shell running both products).
- Anytime: license questions not covered by recorded owner approvals, third-party skill bundling, skill network/exec outside the sandbox, enabling auto-update or telemetry, shipping HTML skill video export, upstream skill-storage patches, removing a feature, adding a patch larger than about 50 changed lines in upstream code, changing a data format, account-based provider access beyond the official flow explicitly authorized in ADR 0007, any public release.
When asking: state the question, options, your recommendation, and the default you will take if no answer arrives.

## 6. Definition of Done for any task
- [ ] Works on Windows (PowerShell + Docker) and in compose.
- [ ] Upstream test suites still pass (baseline numbers recorded).
- [ ] New code has tests; integration points have contract tests.
- [ ] Patches (if any) recorded in `patches/` with rationale.
- [ ] Parity matrix rows updated with evidence.
- [ ] Docs, ADRs, and `docs/STATUS.md` updated.
- [ ] No secrets, no new license risks, no unexplained dependencies.
