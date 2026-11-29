# Native skill usage-test inventory — Phase 0 §6(g)

**2026-11-29 — source extraction only; all listed usage cases are Untested.** This is a first-pass inventory for every one of the 50 pinned skills in [SKILLS-CORPUS.md](SKILLS-CORPUS.md), covering the documented entry points and principal workflows plus synthetic fixtures. It does not establish exhaustive coverage of every reference, CLI flag, rule, example, remote API or nested skill. C38 and the 90% overall / 100% starter usage thresholds remain unverified.

## Evidence and execution contract

Fetched all 50 SKILL.md texts and the 14 repository-root README.md texts using pinned raw GitHub URLs (not floating HEAD). Inspected frontmatter, section headings and selected usage excerpts; the three starter SKILL.md files were read in full in the corpus investigation. Re-enumerated the 14 pinned recursive Git trees, all nontruncated; selected additional README and references were fetched, as anchored below. No install, execution, external mutation, or source/asset redistribution occurred. Test descriptions and synthetic inputs below are original paraphrases, not imported skill text. Links resolve to exact corpus commits.

For each independently observable operation in the lists, expand parameterized alternatives into individual case IDs (e.g. U02.07.a), with input fixture, expected result, entry surface, actual output, evidence and status. Each named operation and variant is a separate obligation, not a single pass for the group. Run each documented mode; add the corresponding Hub/form, chat and skill-chat equivalent for all skills, and API/CLI/IM/other-agent/scheduled paths when applicable under SKILLS-HUB §2d. Test explicit activation, automatic match where allowed, non-trigger, pause/resume, state continuity across restart/model switch/compaction, mapping of referenced files/tools, permission denial/approval and output discovery. These additional product surfaces are requirements from SKILLS-HUB rather than claims about the upstream skill docs. Never auto-invoke skills with disable-model-invocation. Skill-specific entry points are identified below.

Use disposable workspace fixtures, no genuine credentials, no host shell or installer, no real issue tracker or production mutations. License gates from SKILLS-CORPUS remain open; record blocked cases separately, not as successes. Network use must follow the updated owner permission policy in SKILLS-HUB §4 and reconcile any conflicting repo requirements before execution; tests involving an external service require a reviewed fixture/adapter and permission. CLI strings are test specifications, never instructions to run during Phase 0.

Scoring: freeze an enumerated case manifest after completing the remaining source extraction; count passing cases / all documented cases (including blocked/untested cases in denominator), report starter cases separately. Do not use 50 skills as denominator for usage coverage or infer completeness from this first-pass inventory. Report separate compatibility percentage per C18.

## Source-derived usage cases

### U01 — socratic-tutor

Source: [SKILL.md 12-102](https://github.com/janestreet/agent_skills/blob/469868f4489cbdbe178c775a0af05bb6bef63689/socratic-tutor/SKILL.md#L12-L102); [repository README](https://github.com/janestreet/agent_skills/blob/469868f4489cbdbe178c775a0af05bb6bef63689/README.md); [README.md 13-20](https://github.com/janestreet/agent_skills/blob/469868f4489cbdbe178c775a0af05bb6bef63689/README.md#L13-L20). **Untested.**

- U01.01 — Natural-language explicit teaching request: teach fractions; diagnose in 3–5 questions before instruction, show initial map.
- U01.02 — One-off explanation: explain a fraction; answer normally, no course. Ambiguous intent prompts confirmation.
- U01.03 — Script wrong/right answers: ask one question per turn; narrow on mistakes, explain after repeated failures, then retest; levels change only after independent evidence.
- U01.04 — Progress, harder/easier, just tell me: map and difficulty change; override only current question.
- U01.05 — Spaced review: regress a previously mastered skill on a failed review; final mixed assessment before completion, including integrative question.
- U01.06 — Save state and resume from the state block in a new chat: restore levels and misconceptions.
- U01.07 — Paste body into plain chat or system prompt, then request a topic; same diagnostic flow as native skill invocation.

### U02 — answer-me-with-html

Source: [SKILL.md 24-221](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/SKILL.md#L24-L221); [repository README](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/README.md); [README.md 138-202](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/README.md#L138-L202); [skills/answer-me-with-html/references/settings.md 1-20](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/references/settings.md#L1-L20); [skills/answer-me-with-html/references/video.md 1-39](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/references/video.md#L1-L39); [skills/answer-me-with-html/references/codebase.md 7-39](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/references/codebase.md#L7-L39). **Untested.**

- U02.01 — Ask for TCP handshake explanation, repo architecture, Redis comparison, paragraph annotation, historical timeline and decision plan as separate cases; expected sequence/state/table, tree/call graph, comparison, annotation, timeline and ask controls respectively.
- U02.02 — Natural language explicit HTML request; render a page with related concepts. Simple one-line question, casual chat, explicit plain text or delegated internal report: no page.
- U02.03 — Always-on rule on/off: routine conclusion gains a 2–4-panel page, no automatic open; exclusions still apply. Check persistence and disable.
- U02.04 — CLI render stdin and file, explicit workspace output, default remapped output; report link only after creation. Test syntax error recovery, saved draft, STE warnings, replacement and patch a single panel preserving the rest.
- U02.05 — Draft format: test sheet/doc, auto and explicit themes, language metadata, local image, math, each documented component type separately (flow, state, er, class, api, sequence, tree, timeline, limits, chart, annot, kv, callout, ask, table, code); validate interactive page and source copy.
- U02.06 — Viewer: toggle theme and mode, collect reply text and selected choices, copy Markdown source, paste reply back into chat, reopen from saved pages.
- U02.07 — Config list, set and reset (individual/all); slash forms including plugin colon alias, natural language and am config terminal equivalent. Test open, theme, mode, style, scale, voice, update_check, close_after_reply, colophon, README pages_dir separately. Keep server open/update defaults off.
- U02.08 — Ready-made theme list/add/use/update/remove and conflict refusal until force approved; use local mocked catalog or approved network fixture.
- U02.09 — Clean dry-run and confirm, days/all variants using disposable pages; update explicitly through mapped pinned version manager; ensure never runs host installer and no silent updates.
- U02.10 — Explicit video request: scene/narration and named highlight, chapter navigation, speed, offline player; voice off, local/cmd/map inputs; incompatible explicit voice+audio map fails. Optional MP4/WebM/browser export separately with approved prerequisites; never expose service credentials.

### U03 — book-study

Source: [SKILL.md 12-350](https://github.com/sanyuan0704/sanyuan-skills/blob/08b6572ef108f22d4e8a3ecf9182a4bbef097744/skills/book-study/SKILL.md#L12-L350); [repository README](https://github.com/sanyuan0704/sanyuan-skills/blob/08b6572ef108f22d4e8a3ecf9182a4bbef097744/README.md); [README.md 21-40](https://github.com/sanyuan0704/sanyuan-skills/blob/08b6572ef108f22d4e8a3ecf9182a4bbef097744/README.md#L21-L40); [skills/book-study/references/pedagogy.md 12-207](https://github.com/sanyuan0704/sanyuan-skills/blob/08b6572ef108f22d4e8a3ecf9182a4bbef097744/skills/book-study/references/pedagogy.md#L12-L207); [skills/book-study/references/page-templates.md 3-150](https://github.com/sanyuan0704/sanyuan-skills/blob/08b6572ef108f22d4e8a3ecf9182a4bbef097744/skills/book-study/references/page-templates.md#L3-L150). **Untested.**

- U03.01 — Start /book-study Fixture Book; collect format, goal, experience and timeline one at a time; initialize wiki, study-plan and mastery map.
- U03.02 — Resume same title and /book-study Fixture Book --chapter 3; restore state; due review takes priority.
- U03.03 — /book-study ingest: compile chapter from pasted text, fixture file, verbal notes and mixed input separately; create concepts/cases/models/quotes/questions, backlinks, log and progress; avoid duplicate pages.
- U03.04 — Mastery quiz: test interleaved concepts, confidence, four-criterion rubric; score threshold and real-world practice must both pass before Mastered. Failed quiz or practice remediates.
- U03.05 — /book-study query keyword: exact/semantic/full-text/associative lookup with sources; missing topic suggests ingest and never fabricates.
- U03.06 — /book-study review: simulated due date, pass extends interval, failure resets to one day; subsequent review at documented intervals.
- U03.07 — /book-study compare Fixture A Fixture B: compare shared concept, consensus and differences using wiki sources.
- U03.08 — /book-study questions: open/resolved tracking; link new ingestion if relevant. /book-study status: all books and mastery statistics.
- U03.09 — Finish a short fixture book after every chapter passes; summary, goal callback, connections, completion status. Test natural-language activation and review/quiz commands alongside slash usage.

### U04 — academy-guide

Source: [SKILL.md 21-148](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/academy-guide/SKILL.md#L21-L148); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U04.01 — Ask how to start using Claude and match a specific course from the provided catalog; add recommendation only when applicable.
- U04.02 — Ask unrelated math question; no unrelated Academy recommendation. Check URL against catalog and avoid invented course.

### U05 — algorithmic-art

Source: [SKILL.md 15-405](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/algorithmic-art/SKILL.md#L15-L405); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U05.01 — Request seeded particle or flow art; output original philosophy, interactive p5 viewer and code using template.
- U05.02 — Set seed, change parameters, reset and repeat seed; assert reproducibility and functioning controls.

### U06 — brand-guidelines

Source: [SKILL.md 15-74](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/brand-guidelines/SKILL.md#L15-L74); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U06.01 — Apply documented Anthropic palette and typography to a synthetic slide; verify headings/body fallbacks and shape accent colors.
- U06.02 — Use existing artifact and unavailable-font case; ensure readability and fallback.

### U07 — canvas-design

Source: [SKILL.md 7-130](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/canvas-design/SKILL.md#L7-L130); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U07.01 — Request original static poster; develop design concept, then PNG/PDF, inspect image at output size.
- U07.02 — Use a supplied visual reference without copying artwork; verify limited text and allowed fonts.

### U08 — claude-api

Source: [SKILL.md 14-587](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/claude-api/SKILL.md#L14-L587); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U08.01 — Ask to build a Claude-powered Python or TypeScript app; detect existing language/client, select correct surface, load relevant reference.
- U08.02 — Mock message, streaming, tool-use loop, structured outputs/document handling, caching/effort or provider client options as distinct cases; verify syntax against pinned docs and secret-free fixtures.
- U08.03 — Explicit subcommand routing and uncertain feature/API drift: fetch approved docs or mark unavailable; never invent model IDs or expose keys.

### U09 — discernment-nudge

Source: [SKILL.md 44-210](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/discernment-nudge/SKILL.md#L44-L210); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U09.01 — After actionable advice or decision draft, offer a concise relevant critical-thinking prompt in documented format.
- U09.02 — On simple factual or low-stakes reply, omit nudge; test context-sensitive suppression.

### U10 — doc-coauthoring

Source: [SKILL.md 10-376](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/doc-coauthoring/SKILL.md#L10-L376); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U10.01 — Offer coauthoring for a specification; gather context, ask targeted questions, draft section by section, revise with file edits.
- U10.02 — Run independent-reader questions with subagent or documented fallback and revise until clear.

### U11 — docx

Source: [SKILL.md 19-93](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/docx/SKILL.md#L19-L93); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U11.01 — Create Word report with headings/tables; convert/render and inspect output.
- U11.02 — Edit existing DOCX text with fragmented runs, preserve layout; add comment/reply and tracked changes; validate against original.

### U12 — frontend-design

Source: [SKILL.md 11-72](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/frontend-design/SKILL.md#L11-L72); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U12.01 — Design a distinct study dashboard based on a brief; plan typography, layout and interactions, build and critique against brief.
- U12.02 — Revise existing UI for specific design direction; validate accessibility and responsive layout.

### U13 — internal-comms

Source: [SKILL.md 7-31](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/internal-comms/SKILL.md#L7-L31); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U13.01 — Draft progress update, leadership update, FAQ or announcement from fixture data; select relevant format resource on demand.
- U13.02 — Unknown communication format: clarify audience and choose appropriate structure.

### U14 — mcp-builder

Source: [SKILL.md 17-251](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/mcp-builder/SKILL.md#L17-L251); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U14.01 — Build mock read-only MCP service in Python or TypeScript; research schema, implement tool, validate output and errors.
- U14.02 — Test local stdio/HTTP transport separately and create ten independent evaluation questions; verify with stable fixture answers.

### U15 — pdf

Source: [SKILL.md 13-309](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/pdf/SKILL.md#L13-L309); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U15.01 — Extract text/layout/tables and metadata from fixture PDFs; scanned text path requires permitted OCR.
- U15.02 — Merge, split, rotate, watermark, extract images, password protect, create single/multipage PDF; assert page counts, content and rendering, using disposable files and approved dependencies.

### U16 — pptx

Source: [SKILL.md 17-269](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/pptx/SKILL.md#L17-L269); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U16.01 — Create structured three-slide deck; inspect text, schema and rendered pages.
- U16.02 — Edit template, duplicate/reorder/delete slides and clean orphan relationships; validate resulting slides and original preservation.

### U17 — skill-creator

Source: [SKILL.md 45-459](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/skill-creator/SKILL.md#L45-L459); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U17.01 — Create or improve a small original skill; clarify intent, draft frontmatter and progressive references.
- U17.02 — Run with-skill and baseline fixture prompts, grade assertions, benchmark, present review and iterate; test trigger eval and package paths separately.

### U18 — slack-gif-creator

Source: [SKILL.md 11-250](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/slack-gif-creator/SKILL.md#L11-L250); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U18.01 — Create a bouncing icon and animated GIF from user-provided fixture image; run validator for size/duration/frame constraints.
- U18.02 — Test easing, transparency and emoji optimization; output GIF without posting externally.

### U19 — theme-factory

Source: [SKILL.md 19-60](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/theme-factory/SKILL.md#L19-L60); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U19.01 — Apply selected preset theme to a supplied report; preview options, preserve content, verify colors/fonts.
- U19.02 — Create a custom theme for another fixture; verify reuse.

### U20 — web-artifacts-builder

Source: [SKILL.md 18-74](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/web-artifacts-builder/SKILL.md#L18-L74); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U20.01 — Build a multi-component quiz using state and UI controls; bundle one HTML file and open locally; assert interaction.
- U20.02 — Simple single-page task avoids unnecessary scaffolding; never run unreviewed installer.

### U21 — webapp-testing

Source: [SKILL.md 16-91](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/webapp-testing/SKILL.md#L16-L91); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U21.01 — Test static fixture and local running web app; inspect DOM after load then use role selectors, submit and assert result.
- U21.02 — Capture screenshot/logs; test with_server single/multiple server orchestration and teardown.

### U22 — xlsx

Source: [SKILL.md 20-105](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/xlsx/SKILL.md#L20-L105); [repository README](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/README.md). **Untested.**

- U22.01 — Create grade workbook from fixture and fix existing workbook; preserve formatting and formulas.
- U22.02 — Recalculate formulas and check errors/expected totals; financial fixture tests documented conventions and Excel validity.

### U23 — find-skills

Source: [SKILL.md 10-140](https://github.com/vercel-labs/skills/blob/e7fd0e9e52f029fe87729d8185cb8caf7049f678/skills/find-skills/SKILL.md#L10-L140); [repository README](https://github.com/vercel-labs/skills/blob/e7fd0e9e52f029fe87729d8185cb8caf7049f678/README.md). **Untested.**

- U23.01 — Ask for skill for React testing; clarify category, check mocked leaderboard, search and verify quality before recommendations.
- U23.02 — Handle no results; offer alternate or creation; explicit install approval uses Hub pinned archive, never upstream installer on host.

### U24 — agent-browser

Source: [SKILL.md 14-52](https://github.com/vercel-labs/agent-browser/blob/3f43a2affd9944298104b7bb39d5f241aef85e91/skills/agent-browser/SKILL.md#L14-L52); [repository README](https://github.com/vercel-labs/agent-browser/blob/3f43a2affd9944298104b7bb39d5f241aef85e91/README.md); [README.md 28-104](https://github.com/vercel-labs/agent-browser/blob/3f43a2affd9944298104b7bb39d5f241aef85e91/README.md#L28-L104); [skill-data/core/SKILL.md 13-270](https://github.com/vercel-labs/agent-browser/blob/3f43a2affd9944298104b7bb39d5f241aef85e91/skill-data/core/SKILL.md#L13-L270). **Untested.**

- U24.01 — Load core guidance on demand; local page open/snapshot/click/fill/wait/re-snapshot/assert; scope sessions and close after use.
- U24.02 — Read/extract JSON, screenshot and tabs; test selector fallback, stale refs, isolated parallel sessions and fake login without actual secrets.
- U24.03 — Specialized skill discovery (electron, slack, dogfood, derive-client, webmcp-gen, modern-web-guidance, vercel-sandbox, vercel, agentcore) with local stubs; no external account access.

### U25 — grill-me

Source: [SKILL.md 1-8](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/productivity/grill-me/SKILL.md#L1-L8); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md); [skills/productivity/grilling/SKILL.md 1-31](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/productivity/grilling/SKILL.md#L1-L31). **Untested.**

- U25.01 — Explicit invoke; route to grilling skill; ask one design question at a time and resolve branches; do not auto-trigger (disable-model-invocation).

### U26 — grill-with-docs

Source: [SKILL.md 1-8](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/engineering/grill-with-docs/SKILL.md#L1-L8); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md); [skills/productivity/grilling/SKILL.md 1-31](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/productivity/grilling/SKILL.md#L1-L31). **Untested.**

- U26.01 — Explicit invocation delegates to both grilling and domain-modeling; interview then update glossary/ADR only as warranted; automatic activation disabled.

### U27 — prototype

Source: [SKILL.md 10-27](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/engineering/prototype/SKILL.md#L10-L27); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md). **Untested.**

- U27.01 — Ask to prototype state logic or a UI; choose appropriate branch and build a throwaway fixture; answer design question, keep production untouched.

### U28 — triage

Source: [SKILL.md 19-110](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/engineering/triage/SKILL.md#L19-L110); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md). **Untested.**

- U28.01 — Explicit invoke on mock issue tracker; show queue, triage issue/PR, categorize and verify, write actionable brief.
- U28.02 — Test needs-info, rejected enhancement, already implemented, quick state override and resume; all mutations isolated to fixtures.

### U29 — domain-modeling

Source: [SKILL.md 10-75](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/engineering/domain-modeling/SKILL.md#L10-L75); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md). **Untested.**

- U29.01 — Discuss ambiguous domain language against fixture glossary and code, use concrete scenario; update glossary inline.
- U29.02 — Capture a consequential design decision as ADR; avoid unnecessary ADR.

### U30 — codebase-design

Source: [SKILL.md 10-115](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/engineering/codebase-design/SKILL.md#L10-L115); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md). **Untested.**

- U30.01 — Analyze shallow modules with caller burdens; propose deep interface/seam and testability improvements; justify with fixture code.
- U30.02 — Compare module alternatives with same behavior and smaller caller-facing surface.

### U31 — teach

Source: [SKILL.md 10-138](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/productivity/teach/SKILL.md#L10-L138); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md). **Untested.**

- U31.01 — Explicit teach invocation with topic; use teaching workspace, lesson and exercise within learner's zone; create/update NOTES.md.
- U31.02 — Revisit concepts for durable recall; differentiate knowledge and practical skills.

### U32 — diagnosing-bugs

Source: [SKILL.md 12-139](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/skills/engineering/diagnosing-bugs/SKILL.md#L12-L139); [repository README](https://github.com/mattpocock/skills/blob/bbadaa631c37af594e5a05c9cefacd9956136b18/README.md). **Untested.**

- U32.01 — Given failing toy test, redact sensitive traces, build red feedback loop, minimize, hypothesize/instrument, fix and regression-test, clean up.
- U32.02 — Non-deterministic or no reproducible loop: report limits instead of speculative fix.

### U33 — hyperframes-cli

Source: [SKILL.md 16-104](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/skills/hyperframes-cli/SKILL.md#L16-L104); [repository README](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/README.md). **Untested.**

- U33.01 — Use mapped plugin-cli entrypoint to scaffold, validate/lint, preview and render a local clip; check JSON output.
- U33.02 — Edit timeline, inspect history, recover from command failure and render route selection; fixture only.

### U34 — hyperframes

Source: [SKILL.md 18-80](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/skills/hyperframes/SKILL.md#L18-L80); [repository README](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/README.md). **Untested.**

- U34.01 — Create editable HTML composition for short lesson, comply with render contract, inspect and revise preview.
- U34.02 — Existing project: preserve manual edits and catch-up instruction; load referenced skills on demand.

### U35 — media-use

Source: [SKILL.md 10-64](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/skills/media-use/SKILL.md#L10-L64); [repository README](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/README.md). **Untested.**

- U35.01 — Resolve music/image/voiceover need through documented media resolver in fixture; choose permitted local assets and mix audio.
- U35.02 — Offer optional enhancement once without silent addition; external generative media needs approved adapter and no keys.

### U36 — hyperframes-registry

Source: [SKILL.md 14-61](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/skills/hyperframes-registry/SKILL.md#L14-L61); [repository README](https://github.com/heygen-com/hyperframes/blob/ade37bfed300e80d9a9fce7015ee956ed32f1d4a/README.md). **Untested.**

- U36.01 — Search mocked catalog and add known component/block with JSON output; mount editable markup matching IDs and timing.
- U36.02 — Check missing/ambiguous result and wiring; no unapproved fetch/install.

### U37 — vercel-react-best-practices

Source: [SKILL.md 14-150](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/react-best-practices/SKILL.md#L14-L150); [repository README](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/README.md); [skills/react-best-practices/README.md 16-38](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/react-best-practices/README.md#L16-L38). **Untested.**

- U37.01 — Review fixture Next.js component for waterfall, bundle, server/client fetching and render cost; load priority-specific rules.
- U37.02 — Refactor and compare behavior/performance; test other categories separately against pinned rule files.

### U38 — web-design-guidelines

Source: [SKILL.md 14-52](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/web-design-guidelines/SKILL.md#L14-L52); [repository README](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/README.md). **Untested.**

- U38.01 — Explicit review of file/glob with inaccessible controls; fetch or use permitted cached guideline version, cite file/line findings.
- U38.02 — Missing input asks for path; unavailable guideline fetch reported as limitation.

### U39 — vercel-composition-patterns

Source: [SKILL.md 22-90](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/composition-patterns/SKILL.md#L22-L90); [repository README](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/README.md); [skills/composition-patterns/README.md 16-37](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/composition-patterns/README.md#L16-L37). **Untested.**

- U39.01 — Refactor fixture excessive boolean props into composable variants; compare behavior, context/provider state and React 19 patterns.
- U39.02 — Load targeted rule with bad/good example, verify caller contract.

### U40 — remotion-best-practices

Source: [SKILL.md 13-120](https://github.com/remotion-dev/skills/blob/a3f4098a2afd0e13f6a6f8c8760e275f75457ea9/skills/remotion-best-practices/SKILL.md#L13-L120); [repository README](https://github.com/remotion-dev/skills/blob/a3f4098a2afd0e13f6a6f8c8760e275f75457ea9/README.md). **Untested.**

- U40.01 — Route new-video, markup, elements, maps, multimedia, interactivity, captions, SaaS, docs, license and upgrade requests to named subskills.
- U40.02 — Preview host variants (Cursor, in-app browser, no embedded browser) and render route without silently opening server browser.

### U41 — remotion-render

Source: [SKILL.md 7-85](https://github.com/remotion-dev/skills/blob/a3f4098a2afd0e13f6a6f8c8760e275f75457ea9/skills/remotion-render/SKILL.md#L7-L85); [repository README](https://github.com/remotion-dev/skills/blob/a3f4098a2afd0e13f6a6f8c8760e275f75457ea9/README.md). **Untested.**

- U41.01 — Render approved local composition to video, still, and selected frame PNGs; test inline/file props.
- U41.02 — Transparent video and editable OpenTimelineIO export; license-key case only via approved broker, no credential exposure.

### U42 — remotion-create

Source: [SKILL.md 10-75](https://github.com/remotion-dev/skills/blob/a3f4098a2afd0e13f6a6f8c8760e275f75457ea9/skills/remotion-create/SKILL.md#L10-L75); [repository README](https://github.com/remotion-dev/skills/blob/a3f4098a2afd0e13f6a6f8c8760e275f75457ea9/README.md). **Untested.**

- U42.01 — Scaffold in empty and nonempty fixture workspace separately; preview before building, create composition and register it.
- U42.02 — Distinguish clips timeline, multiscene, interactive and Tailwind cases; avoid unreviewed latest installer.

### U43 — supabase-postgres-best-practices

Source: [SKILL.md 17-65](https://github.com/supabase/agent-skills/blob/c9be0e931b7930f7d02126d04774d904c381e7d7/skills/supabase-postgres-best-practices/SKILL.md#L17-L65); [repository README](https://github.com/supabase/agent-skills/blob/c9be0e931b7930f7d02126d04774d904c381e7d7/README.md). **Untested.**

- U43.01 — Before modifying schema/query load rules; evaluate slow SQL index and explain result against fixture plan.
- U43.02 — Check connection, security/RLS, schema and monitoring categories with appropriate targeted references.

### U44 — supabase

Source: [SKILL.md 11-156](https://github.com/supabase/agent-skills/blob/c9be0e931b7930f7d02126d04774d904c381e7d7/skills/supabase/SKILL.md#L11-L156); [repository README](https://github.com/supabase/agent-skills/blob/c9be0e931b7930f7d02126d04774d904c381e7d7/README.md). **Untested.**

- U44.01 — Use approved local Supabase fixture: verify version/docs, design RLS, auth/storage/schema and test access isolation.
- U44.02 — Discover CLI flags, mock MCP unavailable/available; use declarative or imperative migration workflow and verify diff.

### U45 — prisma-client-api

Source: [SKILL.md 14-217](https://github.com/prisma/skills/blob/b4bebffd0d0c3499c3d342f69380886a28e28880/prisma-client-api/SKILL.md#L14-L217); [repository README](https://github.com/prisma/skills/blob/b4bebffd0d0c3499c3d342f69380886a28e28880/README.md). **Untested.**

- U45.01 — Write find/filter/relations query and create/update/delete using isolated synthetic model; verify returned data.
- U45.02 — Transaction, client generation/instantiation, relation filters and error cases.

### U46 — prisma-database-setup

Source: [SKILL.md 1-15](https://github.com/prisma/skills/blob/b4bebffd0d0c3499c3d342f69380886a28e28880/prisma-database-setup/SKILL.md#L1-L15); [repository README](https://github.com/prisma/skills/blob/b4bebffd0d0c3499c3d342f69380886a28e28880/README.md); [prisma-orm-setup/SKILL.md 16-83](https://github.com/prisma/skills/blob/b4bebffd0d0c3499c3d342f69380886a28e28880/prisma-orm-setup/SKILL.md#L16-L83). **Untested.**

- U46.01 — Explicit deprecated alias must delegate to prisma-orm-setup; ordinary setup selects replacement directly.
- U46.02 — Detect Prisma 8 vs earlier and create/repair appropriate disposable local DB; do not silently upgrade.

### U47 — prisma-cli

Source: [SKILL.md 20-268](https://github.com/prisma/skills/blob/b4bebffd0d0c3499c3d342f69380886a28e28880/prisma-cli/SKILL.md#L20-L268); [repository README](https://github.com/prisma/skills/blob/b4bebffd0d0c3499c3d342f69380886a28e28880/README.md). **Untested.**

- U47.01 — Existing Prisma 7 fixture: init, generate, validate/format, local dev start/list/stop, pull/push/seed, migrate create-only/status/diff and version/debug as distinct tests.
- U47.02 — Production deploy and MCP/Studio use local controlled stubs. Destructive reset/force flags require explicit consent; decline leaves DB untouched; no actual production DB.

### U48 — brainstorming

Source: [SKILL.md 17-317](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/brainstorming/SKILL.md#L17-L317); [repository README](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/README.md). **Untested.**

- U48.01 — Before implementing fixture feature, inspect context, ask questions, compare options, play back design and get approval.
- U48.02 — Write approved design and transition to implementation plan; visual companion optional with consent.

### U49 — systematic-debugging

Source: [SKILL.md 22-284](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/systematic-debugging/SKILL.md#L22-L284); [repository README](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/README.md). **Untested.**

- U49.01 — Observe failing fixture, investigate root cause before patch, analyze patterns, test hypothesis, implement regression test and verify.
- U49.02 — Repeated failures or absence of root cause: stop speculative fixes, use documented escalation; test nested test-driven-development and verification skills.

### U50 — emil-design-eng

Source: [SKILL.md 8-685](https://github.com/emilkowalski/skills/blob/64eb3deb9a5fbfa041faf783e0bc3fd635872e9c/skills/emil-design-eng/SKILL.md#L8-L685); [repository README](https://github.com/emilkowalski/skills/blob/64eb3deb9a5fbfa041faf783e0bc3fd635872e9c/README.md). **Untested.**

- U50.01 — Review fixture UI in required format; evaluate animation purpose, easing, duration, interruptions, press/hover response and popover origin.
- U50.02 — Build/test small interaction, gesture dismissal, reduced-motion, touch hover and transform/opacity performance; compare frame captures and real-device behavior where available.

## Supporting-doc coverage and remaining extraction

The root READMEs were fetched for all 14 pins; supporting links above were selected for starter behavior, nested invocation and representative workflows. Additional trees include Anthropic language-specific Claude API READMEs, skill templates and scripts; HyperFrames references and registry examples; Vercel React/composition rule files; Remotion specialized subskills; Supabase Postgres references; Prisma rule files; Superpowers supporting techniques; browser specialized skill-data and templates. These were enumerated or referenced, not all read. The next extraction pass must inspect each relevant referenced file, actual CLI help and examples (via approved sandbox execution later), every documented alternate and all host/plugin entry points, reconcile the denominator, and add missing cases rather than count groups as passed. In particular, AM public docs/reference.md and docs/video.md, all theme/format/component CLI variants, and all starter surface permutations still need a detailed second pass. Do not mark §6(g) exhaustive, or C38 complete, on this document alone.

No tests were executed. No license or runtime blocker was cleared by this work. See [SKILLS-CORPUS.md](SKILLS-CORPUS.md) for the pinned license findings.
