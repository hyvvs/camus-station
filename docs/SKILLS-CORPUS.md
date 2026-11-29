# Skills compatibility corpus — Phase 0 source inventory

**2026-11-29 — 50 candidates, 50 source paths verified, 0 Hub installs, 0 complete compatibility smoke tests.** References and original smoke scenarios only. No third-party skill text, scripts, fonts, or other assets are vendored. All full compatibility outcomes remain **Untested**. An isolated CLI/frame subtest for answer-me-with-html passed (see [SKILLS-SPIKES.md](SKILLS-SPIKES.md)); it did not exercise the Hub or a model session. C18 remains unverified; there is no measured Full/Adapted rate yet.

## Evidence method and scope

Read-only GitHub REST requests to `https://api.github.com/repos/<owner>/<repo>/commits/HEAD` resolved the pins below; then `https://api.github.com/repos/<owner>/<repo>/git/trees/<commit>?recursive=1` returned the tracked paths. All 14 selected repository tree responses reported `truncated=False`. Raw pinned URLs were retrieved for the three reference SKILL.md files and licenses, the HTML CLI for static inspection, all 18 existing Anthropic skill LICENSE.txt files, and root licenses where present for the selected repositories. No downloaded program was run. Use the commit and path in the table to reproduce via `https://raw.githubusercontent.com/<owner>/<repo>/<commit>/<path>` or inspect the same tree endpoint; do not resolve HEAD again for this cohort.

Popularity sample: [skills.sh All Time leaderboard](https://skills.sh/) retrieved on 2026-11-29, with observed ranks shown in the table (frontend-design #16 and skill-creator #206 also appeared). This is a deliberate cross-category sample of highly ranked skills, not a claim to be the first 50 leaderboard results. References and Anthropic public skills are required independent of popularity. Ranking is dynamic and install counts are not evidence of safety.

License status describes observed license files/declarations, not a legal clearance or dependency review. Unknown and incomplete-license entries are metadata-only and blocked from installation/enablement pending human review. For all candidates, imported dependencies, nested assets, copyright, remote services and tool permissions still need individual review. No restricted-license exception is implied.

## Three reference findings

### Socratic tutor

- [Pinned SKILL.md](https://github.com/janestreet/agent_skills/blob/469868f4489cbdbe178c775a0af05bb6bef63689/socratic-tutor/SKILL.md), blob `93bb7befeb73c41b4354175f9ef765547d4f3506`; [LICENSE.md](https://github.com/janestreet/agent_skills/blob/469868f4489cbdbe178c775a0af05bb6bef63689/LICENSE.md), blob `cb7afe58fa6a98b61f7a572e3318b98c28f91955`: complete MIT text, Jane Street Group, LLC (2026).
- The recursive tree contains only SKILL.md under the skill folder. It has no bundled executable. The actual workflow checks explicit tutoring intent, decomposes the topic into subskills, places the learner with 3–5 diagnostic questions, and tracks 0–5 mastery levels. Level changes require repeated independent evidence, including recall; earlier skills are rechecked and a final mixed assessment precedes completion. Save/resume uses a compact state block; progress and difficulty commands are conversational.
- Hub mapping: prompt invocation, learner skill map, conversational controls and state restore; do not infer mastery from a single correct answer. Test a multi-turn session, not merely the initial question.

### Answer me with HTML

- [Pinned SKILL.md](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/SKILL.md), blob `6a26d9bb98d08fb754e9008a85a0d7cb9bd40a7c`; exact executable [skills/answer-me-with-html/scripts/am.mjs](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/scripts/am.mjs), blob `7c1cc82fde33ab3a0caf1b439e73256fd6978209`.
- [Root LICENSE](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/LICENSE) and [skills/LICENSE](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/LICENSE) have identical blob `17eca290eefa4fa9d5594edcad845be8df899eb0`, full MIT, Answer me with HTML contributors (2026). Nested [licenses/OFL-Bangers.txt](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/licenses/OFL-Bangers.txt), blob `4db15c822a57083086037bc9c84d1f4fe4eef8f1`, is full SIL OFL 1.1, Bangers Project Authors (2010). Static CLI read confirms embedded Bangers CSS with a data font URI, an OFL notice, and a source reference to @fontsource/bangers. No separate font binary is tracked inside the skill folder. Preserve both MIT and OFL notices if later approved; the font itself remains OFL and must not be sold alone.
- Skill folder tree contains SKILL.md, licenses/OFL-Bangers.txt, scripts/am.mjs and references/codebase.md, settings.md, video.md. Static CLI inspection found **two** embedded `data:font/woff2` URIs: Bangers and a font named Temml in MATH_CSS. The pinned repository tree contains no Temml-specific license or notice file; the embedded Temml font's precise license and attribution remain unverified. Root [package.json](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/package.json) declares dependencies @dagrejs/dagre ^3.1.3, @fontsource/bangers ^5.3.0, marked ^18.2.0 and temml ^0.14.0. The actual bundled versions, embedded dependency license obligations and missing notices need review; do not infer their licenses from the root MIT file. This blocks a bundling/enablement decision until cleared. CLI static inspection also found `update_check`, `AM_HOME`, `--no-open`, and HTTPS URLs: offline rendering is a requirement to test, not a guarantee from a single-file bundle.
- The skill describes Node >=20, no package install for the bundled CLI, Markdown input, diagrams/charts/decision blocks, configurable page appearance, draft repair and output paths. Default data is under the user's home; remap the skill directory placeholder and output/data paths into the allowed sandbox workspace. Always-on is a user setting; video needs an explicit request and separate review. Server browser-opening and update checks off by default; offline rendering remains required, but approved network and per-page network choice are allowed under revised §4. CLI/frame spike evidence is separate from full documented-usage tests.

### Book study

- [Pinned SKILL.md](https://github.com/sanyuan0704/sanyuan-skills/blob/08b6572ef108f22d4e8a3ecf9182a4bbef097744/skills/book-study/SKILL.md), blob `643977ca2e75527e56c426f6676295a36e649600`; [root LICENSE](https://github.com/sanyuan0704/sanyuan-skills/blob/08b6572ef108f22d4e8a3ecf9182a4bbef097744/LICENSE), blob `a3433dae8e06960c2d71999d79834695347963be`: complete MIT text, sanyuan0704 (2025). This resolves the missing root-license evidence in SKILLS-HUB §1, but the explicit human license gate still applies.
- Tree shows SKILL.md plus references/page-templates.md and references/pedagogy.md; no nested license override or executable in that skill folder. The skill writes structured wiki files under project-relative book-wiki/, tracks a study plan and mastery map, restores state, and supports chapter selection, ingest, query, review, compare, questions and status. It requires explanation, examples and practical application; test scores alone do not confer mastery. Review intervals progress from one day through 60 days; failed reviews reset to one day. Preserve user-created study outputs on removal.
- Hub mapping: launcher commands/forms, workspace-scoped storage, review scheduler and knowledge query. Use synthetic text and a disposable workspace to exercise resume and mastery; never fetch copyrighted books or write arbitrary host paths. No runtime test or external audit verification was performed.

## Repository pins

Each source ID below resolves to exactly one repo and commit; the ID in every corpus row is a foreign key to this table. Root license evidence is not a blanket statement about every nested asset.

| ID | Repository | Commit (full SHA) | License evidence |
|---|---|---|---|
| JS | [janestreet/agent_skills](https://github.com/janestreet/agent_skills/tree/469868f4489cbdbe178c775a0af05bb6bef63689) | `469868f4489cbdbe178c775a0af05bb6bef63689` | MIT, LICENSE.md |
| AM | [QingYunA/answer-me-with-html](https://github.com/QingYunA/answer-me-with-html/tree/4ad397361bcb59b0791b84783ed99ef91d4b2f07) | `4ad397361bcb59b0791b84783ed99ef91d4b2f07` | MIT root + skills/LICENSE; OFL-1.1 embedded Bangers; Temml and bundled dependency notices unresolved |
| BS | [sanyuan0704/sanyuan-skills](https://github.com/sanyuan0704/sanyuan-skills/tree/08b6572ef108f22d4e8a3ecf9182a4bbef097744) | `08b6572ef108f22d4e8a3ecf9182a4bbef097744` | MIT root LICENSE |
| AN | [anthropics/skills](https://github.com/anthropics/skills/tree/e4bb5d960d87126ff3b3a8af1a104b7db67560ba) | `e4bb5d960d87126ff3b3a8af1a104b7db67560ba` | Per-skill LICENSE.txt (Apache-2.0 observed for 18); no root license found |
| VS | [vercel-labs/skills](https://github.com/vercel-labs/skills/tree/e7fd0e9e52f029fe87729d8185cb8caf7049f678) | `e7fd0e9e52f029fe87729d8185cb8caf7049f678` | MIT root LICENSE |
| VB | [vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser/tree/3f43a2affd9944298104b7bb39d5f241aef85e91) | `3f43a2affd9944298104b7bb39d5f241aef85e91` | Apache-2.0 root LICENSE |
| MP | [mattpocock/skills](https://github.com/mattpocock/skills/tree/bbadaa631c37af594e5a05c9cefacd9956136b18) | `bbadaa631c37af594e5a05c9cefacd9956136b18` | MIT root LICENSE |
| HF | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes/tree/ade37bfed300e80d9a9fce7015ee956ed32f1d4a) | `ade37bfed300e80d9a9fce7015ee956ed32f1d4a` | Apache-2.0 root LICENSE |
| VA | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills/tree/5a37a6329fbad3666c3207392a6a7c0110e92efb) | `5a37a6329fbad3666c3207392a6a7c0110e92efb` | No conventional license file found; individual declarations below |
| RM | [remotion-dev/skills](https://github.com/remotion-dev/skills/tree/a3f4098a2afd0e13f6a6f8c8760e275f75457ea9) | `a3f4098a2afd0e13f6a6f8c8760e275f75457ea9` | Unknown: no conventional license file or declaration in selected frontmatter |
| SU | [supabase/agent-skills](https://github.com/supabase/agent-skills/tree/c9be0e931b7930f7d02126d04774d904c381e7d7) | `c9be0e931b7930f7d02126d04774d904c381e7d7` | MIT root LICENSE |
| PR | [prisma/skills](https://github.com/prisma/skills/tree/b4bebffd0d0c3499c3d342f69380886a28e28880) | `b4bebffd0d0c3499c3d342f69380886a28e28880` | MIT root LICENSE |
| OB | [obra/superpowers](https://github.com/obra/superpowers/tree/22f0b463e7a5e579904dd6211a520321035526f7) | `22f0b463e7a5e579904dd6211a520321035526f7` | MIT root LICENSE |
| EM | [emilkowalski/skills](https://github.com/emilkowalski/skills/tree/64eb3deb9a5fbfa041faf783e0bc3fd635872e9c) | `64eb3deb9a5fbfa041faf783e0bc3fd635872e9c` | MIT root LICENSE |

Anthropic canvas-design includes many font binaries and associated OFL notices in canvas-fonts/; preserve and audit them alongside the repository THIRD_PARTY_NOTICES.md. The observed 18 individual LICENSE.txt files all begin with Apache License, Version 2.0; doc-coauthoring has no license file/declaration found. Vercel agent-skills has MIT declarations in two chosen SKILL.md frontmatters but no conventional root or nested license file in the tree; request full terms/notice before enabling. Remotion skills have no conventional license file and the three selected frontmatters lack a license declaration; do not infer a license from the Remotion product.

## Cohort

Each path is the exact tracked SKILL.md path in the referenced Git tree. Proposed smoke tasks use synthetic/local inputs. Any required scripts, external API or tools must be mapped, permissioned and sandboxed before execution. Ranks are the sampled leaderboard's all-time ranks; — means not recorded. A smoke task is a proposed test, not an observed result.

| # | Skill | Source ID | Pinned path | License status | Smoke task | Rank | Outcome |
|---:|---|---|---|---|---|---:|---|
| 1 | socratic-tutor | JS | `socratic-tutor/SKILL.md` | MIT | Tutor fractions with placement questions, one question per turn, skill map and later recall. | — | Untested |
| 2 | answer-me-with-html | AM | `skills/answer-me-with-html/SKILL.md` | MIT + OFL-1.1; embedded Temml and dependency terms unverified | Render a two-panel water-cycle explanation into workspace HTML; test iframe and reply bridge. | — | Untested |
| 3 | book-study | BS | `skills/book-study/SKILL.md` | MIT; gate remains | Start a synthetic book, ingest a chapter, test mastery, reload state and review due concepts. | — | Untested |
| 4 | academy-guide | AN | `skills/academy-guide/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Give guidance for a fictional learner using a provided course outline. | — | Untested |
| 5 | algorithmic-art | AN | `skills/algorithmic-art/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Produce a seeded geometric pattern with editable parameters. | — | Untested |
| 6 | brand-guidelines | AN | `skills/brand-guidelines/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Apply supplied brand constraints to a sample layout. | — | Untested |
| 7 | canvas-design | AN | `skills/canvas-design/SKILL.md` | Apache-2.0; font notices need review | Design an A4 study poster using locally permitted fonts. | — | Untested |
| 8 | claude-api | AN | `skills/claude-api/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Draft a mock request and error-handling example without contacting provider. | — | Untested |
| 9 | discernment-nudge | AN | `skills/discernment-nudge/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Respond to a decision scenario with a useful question. | — | Untested |
| 10 | doc-coauthoring | AN | `skills/doc-coauthoring/SKILL.md` | Unknown: no license file or declaration | Coauthor a short classroom policy with reader feedback. | — | Untested |
| 11 | docx | AN | `skills/docx/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Create a two-section DOCX from synthetic notes. | — | Untested |
| 12 | frontend-design | AN | `skills/frontend-design/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Build a small accessible study card. | 16 | Untested |
| 13 | internal-comms | AN | `skills/internal-comms/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Draft a team update from synthetic milestones. | — | Untested |
| 14 | mcp-builder | AN | `skills/mcp-builder/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Draft and test a mock read-only tool schema. | — | Untested |
| 15 | pdf | AN | `skills/pdf/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Extract a supplied synthetic PDF table and create a one-page summary PDF. | — | Untested |
| 16 | pptx | AN | `skills/pptx/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Create three slides from synthetic lesson notes. | — | Untested |
| 17 | skill-creator | AN | `skills/skill-creator/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Draft a small skill and smoke-test spec without installing it. | 206 | Untested |
| 18 | slack-gif-creator | AN | `skills/slack-gif-creator/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Prepare a tiny looping animation for local export. | — | Untested |
| 19 | theme-factory | AN | `skills/theme-factory/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Apply a theme to an existing sample artifact. | — | Untested |
| 20 | web-artifacts-builder | AN | `skills/web-artifacts-builder/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Design a local interactive quiz with fixture data. | — | Untested |
| 21 | webapp-testing | AN | `skills/webapp-testing/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Test a fixture form against a local sandbox page. | — | Untested |
| 22 | xlsx | AN | `skills/xlsx/SKILL.md` | Apache-2.0 (skill LICENSE.txt) | Create a grade workbook with formulas and verify totals. | — | Untested |
| 23 | find-skills | VS | `skills/find-skills/SKILL.md` | MIT root | Find candidate study skills from a mocked directory; no installs. | 1 | Untested |
| 24 | agent-browser | VB | `skills/agent-browser/SKILL.md` | Apache-2.0 root | Navigate a local synthetic form and report visible results. | 2 | Untested |
| 25 | grill-me | MP | `skills/productivity/grill-me/SKILL.md` | MIT root | Challenge assumptions in a fictional lesson plan. | 6 | Untested |
| 26 | grill-with-docs | MP | `skills/engineering/grill-with-docs/SKILL.md` | MIT root | Ask design questions grounded in fixture requirements. | 10 | Untested |
| 27 | prototype | MP | `skills/engineering/prototype/SKILL.md` | MIT root | Make an isolated prototype of a quiz view. | 18 | Untested |
| 28 | triage | MP | `skills/engineering/triage/SKILL.md` | MIT root | Classify three synthetic bug reports. | 19 | Untested |
| 29 | domain-modeling | MP | `skills/engineering/domain-modeling/SKILL.md` | MIT root | Model a book/learner/reading session domain. | 24 | Untested |
| 30 | codebase-design | MP | `skills/engineering/codebase-design/SKILL.md` | MIT root | Propose modules for a toy project. | 25 | Untested |
| 31 | teach | MP | `skills/productivity/teach/SKILL.md` | MIT root | Teach a beginner a simple program concept. | 27 | Untested |
| 32 | diagnosing-bugs | MP | `skills/engineering/diagnosing-bugs/SKILL.md` | MIT root | Diagnose a reproducible failing fixture. | 28 | Untested |
| 33 | hyperframes-cli | HF | `skills/hyperframes-cli/SKILL.md` | Apache-2.0 root | Plan or render a local fixture clip after approval. | 3 | Untested |
| 34 | hyperframes | HF | `skills/hyperframes/SKILL.md` | Apache-2.0 root | Draft an animated water-cycle explanation. | 4 | Untested |
| 35 | media-use | HF | `skills/media-use/SKILL.md` | Apache-2.0 root | Select local permitted media for a fixture lesson. | 7 | Untested |
| 36 | hyperframes-registry | HF | `skills/hyperframes-registry/SKILL.md` | Apache-2.0 root | Resolve an example component from a mocked registry. | 9 | Untested |
| 37 | vercel-react-best-practices | VA | `skills/react-best-practices/SKILL.md` | MIT declared in frontmatter; full license absent | Review a fixture React component for costly rerenders. | 55 | Untested |
| 38 | web-design-guidelines | VA | `skills/web-design-guidelines/SKILL.md` | Unknown: no license file or declaration | Audit a local HTML fixture with cached guidelines if permitted. | 60 | Untested |
| 39 | vercel-composition-patterns | VA | `skills/composition-patterns/SKILL.md` | MIT declared in frontmatter; full license absent | Refactor a toy component with excessive boolean props. | 173 | Untested |
| 40 | remotion-best-practices | RM | `skills/remotion-best-practices/SKILL.md` | Unknown | Route a local animation request to the appropriate skill. | 43 | Untested |
| 41 | remotion-render | RM | `skills/remotion-render/SKILL.md` | Unknown | Plan a render of a supplied fixture composition. | 180 | Untested |
| 42 | remotion-create | RM | `skills/remotion-create/SKILL.md` | Unknown | Draft a minimal local composition without installer execution. | 181 | Untested |
| 43 | supabase-postgres-best-practices | SU | `skills/supabase-postgres-best-practices/SKILL.md` | MIT root | Review fixture SQL and propose an index. | 156 | Untested |
| 44 | supabase | SU | `skills/supabase/SKILL.md` | MIT root | Draft a local RLS policy for synthetic users. | 261 | Untested |
| 45 | prisma-client-api | PR | `prisma-client-api/SKILL.md` | MIT root | Write a query against a toy schema. | 182 | Untested |
| 46 | prisma-database-setup | PR | `prisma-database-setup/SKILL.md` | MIT root | Plan a disposable local database setup. | 187 | Untested |
| 47 | prisma-cli | PR | `prisma-cli/SKILL.md` | MIT root | Explain a dry-run migration plan for a fixture schema. | 189 | Untested |
| 48 | brainstorming | OB | `skills/brainstorming/SKILL.md` | MIT root | Clarify requirements for a small study app. | 205 | Untested |
| 49 | systematic-debugging | OB | `skills/systematic-debugging/SKILL.md` | MIT root | Find the root cause of a failing toy function. | 277 | Untested |
| 50 | emil-design-eng | EM | `skills/emil-design-eng/SKILL.md` | MIT root | Review animation and interaction in a mock study view. | 170 | Untested |

## Acceptance and next work

- Freeze this denominator of 50 for the first compatibility run. Record blocked license cases separately, without counting them as successes or silently removing them. Replacements or new candidates require a documented cohort revision.
- Before any run, verify pinned source, inspect all files and license terms, scan for network/host commands, and enforce the skill-specific permission and sandbox requirements in SKILLS-HUB §4. Unknown and incomplete licenses require approval. Do not run any install scripts on the host.
- For each approved candidate, store a run identifier, pin, fixture, permission decisions, mapped and inactive parts, expected/observed outputs and failure reason. Assign Full, Adapted or Instructions only based on actual evidence. The target is at least 45 of this 50-skill cohort Full or Adapted; all entries are Untested today.
- This document provides source inventory evidence only; it does not verify C12–C14 or C18. The isolated CLI/frame subtest is recorded separately. No integration, upstream change or third-party Hub installation was made.
