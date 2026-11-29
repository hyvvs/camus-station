# SKILLS-HUB: easy-to-use skills in the unified product

Requirement (owner, "very important"): the merged product must offer skills like the three below **through a simple UI**: no terminal, no config files, no slash-command memorizing. Everything is click-driven, with the slash palette as an optional shortcut.

## 1. Reference skills (read the real files before building; this summary is from READMEs and a listing page)
| Skill | Source | License (verify) | What it is |
|---|---|---|---|
| `socratic-tutor` | github.com/janestreet/agent_skills | MIT | Prompt-only `SKILL.md`. Strict Socratic tutor: diagnostic, skill map with levels 0-5, one question at a time, spaced review, final assessment. |
| `answer-me-with-html` | github.com/QingYunA/answer-me-with-html (`skills/answer-me-with-html`) | MIT; Bangers font OFL 1.1 | Skill plus a bundled single-file Node CLI (`am.mjs`, Node >= 20, no `npm install`). Agent writes a short Markdown draft; the CLI renders one offline HTML page (flow, er, sequence, tree, timeline, chart, annotated text, comparison tables, an `ask` decision component, themes blueprint/shadcn/paper, light/dark). Optional explainer videos (`am video`, MP4 needs ffmpeg). Pages saved under `~/.answer-me-with-html/pages/`. Has an "always-on" mode (a rule telling the agent to add a page to every conclusion). |
| `book-study` | skills.sh/sanyuan0704/sanyuan-skills/book-study (repo sanyuan0704/sanyuan-skills) | **Unknown: check the repo LICENSE** | Reading coach. Commands: start/resume a book, `--chapter N`, `ingest` (compile chapter to a wiki), `query <keyword>`, `review` (spaced repetition), `compare <A> <B>`, `questions`, `status`. "Understanding is proven by explanation + example + application." skills.sh shows security audits (Gen Agent Trust Hub, Socket, Snyk: Pass). |

Install tooling that exists in the ecosystem: `npx skills add <repo> --skill <name>` (vercel-labs/skills, 70+ agents). Our Hub must **not** shell out to arbitrary installers on the user's machine; it fetches the repository archive at a pinned commit and installs the skill folder itself.

## 2. How each kind of skill runs
| Kind | Example | Runs how | Needs |
|---|---|---|---|
| Prompt skill | socratic-tutor | Loaded as a playbook into a DeepTutor chat session (its `read_skill` mechanism) or an OpenMAIC agent session | Model only |
| Tool skill | answer-me-with-html | Model writes the draft, runs the bundled CLI through DeepTutor's sandboxed `exec`, result presented via the workspace file mechanism, rendered in our viewer | Node >= 20 in the sandbox/runner image; no network |
| Stateful skill | book-study | Prompt skill plus durable files (wiki, progress, review schedule) kept in the user's content workspace; our UI reads that state | Workspace storage, scheduler hook |
| Plugin-style skills | Claude Code / Codex / Cursor plugins with commands, subagents, hooks, MCP servers | Imported through the **universal compatibility layer** (section 2b): every part is mapped to a native equivalent, or degraded gracefully | Adapters |

Compatibility is shown per skill as **Full** / **Adapted** (some parts mapped or degraded, listed on the card) / **Instructions only** (loaded as guidance, flagged parts inactive). **A skill is never refused just because it targets another agent.** "Not supported" is reserved for things impossible in principle, and even then the instructions still load.

## 2b. Universal compatibility layer (any skill, from any agent, must run)

Requirement: skills written for Claude Code, Codex, Cursor, Copilot, Gemini CLI, OpenCode, OpenClaw and others work here. `SKILL.md` (frontmatter `name` + `description`, markdown body, optional `scripts/`, `references/`, `assets/`) is the open common format and runs natively. Everything agent-specific is **translated, not rejected.** Verify current formats from each vendor's official docs at implementation time.

| Agent-specific thing | What the layer does |
|---|---|
| Tool names in instructions (Read, Write, Edit, Bash, Grep, Glob, WebFetch, WebSearch, Task/subagent, TodoWrite, AskUserQuestion, etc.) | A **tool-name mapping table** to our equivalents (workspace read/write, sandboxed exec, search, web fetch, consult-subagent, ask-user, notebook/todo). The runner prepends a short compatibility preamble so the model uses our tools when the skill names theirs. Unmappable tools are listed on the card and the skill still runs. |
| Frontmatter: `allowed-tools`, `argument-hint`, `model`, `disable-model-invocation`, `user-invocable`, etc. | Mapped to our permission model, launcher forms, model tiers, and invocation settings. Unknown keys are ignored and shown. |
| Slash commands (`commands/*.md`) | Imported as launcher buttons/forms and `/` palette entries; `$ARGUMENTS` and positional args are filled from the form. |
| Plugins (`.claude-plugin/plugin.json`, `marketplace.json`, `skills/`, `commands/`, `agents/`, `hooks/`, `.mcp.json`) | Import the whole bundle: skills, commands, subagents (as our agents/sub-agents), MCP servers (through DeepTutor's MCP services, off until the user approves). |
| Hooks (pre/post tool, stop, session events) | **Not executed silently** (security). Shown with a plain description; the user can enable safe ones mapped to our events. |
| Variables and paths (`${CLAUDE_PLUGIN_ROOT}`, `~/.claude/...`, `~/.answer-me-with-html`, `$HOME`) | Remapped to the skill folder and workspace output directories in the sandbox. |
| Inline command injection in command files | Executed only inside the sandbox after the first-run permission prompt. |
| "Add this rule to CLAUDE.md / AGENTS.md" (for example always-on modes) | Converted into a **Settings switch** that stores the rule in our own per-workspace rules, never into repo files. |
| Install instructions (`npx skills add`, `/plugin install`, manual copy) | Ignored at runtime; the Hub installs by pinned archive. |
| Cursor rules (`.mdc`), `AGENTS.md`, `CLAUDE.md`, Copilot instructions | **Rule import**: becomes a workspace persona/rule set the user can enable. |
| Agent-specific UI features (IDE panels, terminal-only prompts) | Replaced by the nearest in-app equivalent or skipped with a visible note. |

**Degrade, don't block.** When a part cannot be mapped, run in *Instructions only* mode for that part, tell the user exactly what is inactive and why, and offer "Run anyway".

**Skill discovery at scale (progressive disclosure).** Only each skill's `name` and `description` stay in context; the full body loads when the skill is chosen (by the user, by the model matching the description, or by a suggestion banner such as "This looks like a book study: use book-study?"). This keeps hundreds of installed skills usable on small local models too.

**Compatibility corpus (the proof).** Maintain a test corpus of at least 50 real skills (Jane Street's, `answer-me-with-html`, `book-study`, Anthropic's public skills, and top skills from skills.sh across categories). An automated harness installs each, runs a scripted smoke task in the sandbox, and reports Full/Adapted/Instructions-only and failures. **Target: 90 percent or more run at Full or Adapted.** Track the rate per release; regressions block merges.

## 2c. Also required (do not wait to be asked)
1. **Built-in marketplace browsing**: search skills.sh (use its public API if its terms allow; verify) and GitHub topics (`agent-skill`) directly in the Hub, with install in one click. No pasting required.
2. **Skill builder in the UI**: create a skill from a template or from a plain description (the model drafts `SKILL.md`), edit in a form/markdown editor, test it in a sandbox chat, save, version, and export/share as a zip or GitHub-ready folder.
3. **Turn a chat into a skill**: "Save this workflow as a skill."
4. **Skills everywhere**: usable in DeepTutor chat and capabilities, Reading and Book, OpenMAIC classroom/agent sessions, Partners and IM channels, and the CLI.
5. **Versioning**: update with a change summary, rollback to the previous version, pin or auto-update (auto-update off by default).
6. **Starter packs/collections** (Study, Explain, Reading, Classroom) and a share/export format for packs.
7. **Local-model friendliness**: per-skill hint on whether the current model can run it well; tier routing (fast/standard/deep) per skill.
8. **Localization**: Hub and launcher UI follow the app's language setting; skill text is left as written.
9. **Telemetry and safety** as in section 4. The safety model must hold for imported plugin parts too (hooks, MCP servers, commands).

## 3. UI specification
Place everything under a **Skills** section of the unified shell, plus entry points in chat. Use the project's design language.

1. **Skills Hub (home).** Search; filters (Study, Explain, Reading, Classroom, Other; Installed; Source: DeepTutor / OpenMAIC / Community). Cards show name, one-line purpose, author, license, version, compatibility, safety badge, and **one primary button** (Use / Install). A "Starter pack" row presents the three skills above, preinstalled and ready.
2. **Install dialog.** One field accepting a GitHub URL, a skills.sh URL, an `npx skills add ...` command pasted as text (we parse the repo and skill name), or a dropped zip/folder. Shows a preview (name, description, files, requested permissions, license, audit status) and an **Install** button. Installs to a pinned commit hash.
3. **Skill detail.** README-style description, what it can do (permissions in plain language), version/commit, license, update button, remove button, "Enable for this workspace" toggle.
4. **Launcher (the key to "easy").** Clicking Use opens a **form**, not a terminal. Commands in the skill become buttons or dropdowns. Optional per-skill `skill.ui.json` (our own schema) defines the form; for unknown skills the fallback is a chat with the skill attached and a plain text box.
5. **Chat integration.** A "+ Skills" button in the composer and a `/` palette list enabled skills and their commands with descriptions; selecting one inserts a chip. Running skills show progress and what they did (files created, commands run).
6. **Skill-specific views** (first-party UI manifests for the three starters):
   - **Socratic tutor:** "Learn a topic": topic box, optional materials from the library, current level. Session view shows one question at a time, answer box, hint, and a **skill map** (levels 0-5 per sub-skill) that fills as you progress; review reminders; final assessment summary.
   - **Answer as a page:** toggle "Answer as page" in the composer, and a "Make this a page" button on any answer. **Viewer** shows the page in a sandboxed frame with theme and light/dark buttons, Copy source, and a Reply button that sends your comments and choices into the chat input. Saved in a **Pages library** (search, delete). "Always-on" is a Settings switch, **off by default**. Explainer video is a separate optional button marked "needs extra setup".
   - **Book study:** "Study a book": choose a book from Reading/Knowledge or upload one; Start/Resume; chapter picker; buttons: Compile chapter notes, Quiz me, Review due, Ask my notes, Compare books, Open questions, Progress. Notes viewer for the compiled wiki; review queue linked to the product's Practice/spaced-repetition features where possible.
7. **Runs and outputs.** A history of skill runs with their outputs (pages, notes, files) and the ability to reopen or delete them.
8. **Settings > Skills.** Default permissions, update checks (off by default), telemetry (none), per-workspace enablement, and the model/tier each skill should use, with a "works with your current model" hint.

## 4. Safety and privacy (non-negotiable)
- Skills are **untrusted content**. Static scan on install (file types, scripts, network calls, paths outside the skill folder, obfuscation); show results; show third-party audit badges (skills.sh Audits) when available, clearly labeled as external.
- Execution only in the sandbox (runner sidecar / bubblewrap per DeepTutor docs). **No network by default.** Filesystem access limited to the skill folder and the user's workspace outputs. Secrets and key files are never readable.
- First run of any skill asks permission in plain language ("This skill can run commands and create files in your workspace"). Permission changes on update re-prompt.
- Disable behaviors that phone home or open windows on the server: `answer-me-with-html` `update_check` off, browser `open` off (render with `--no-open`); no telemetry.
- Rendered HTML runs in an iframe with `sandbox="allow-scripts"` only (no `allow-same-origin`), strict CSP, no network, and a narrow postMessage API for Reply/Copy.
- Pin versions (commit hashes); updates are explicit and show a diff summary.

## 5. Architecture
- **Skills service** (in the gateway): canonical store `data/skills/<id>/<commit>/`, registry metadata (source URL, commit, license, audits, permissions, compatibility), install/update/remove, scan, per-workspace enablement.
- **Adapters:** expose the canonical skills to DeepTutor (its skill library and per-workspace assignments) and to OpenMAIC (user skills per owner), so both runtimes see one library. Phase 0 spike decides the mechanism (API, files, or small patch).
- **Runner:** DeepTutor's sandbox image must include Node >= 20 for `am.mjs`. Output files go to the workspace `outputs/` area; the UI renders them via the existing presentation mechanism.
- **UI manifests:** `skill.ui.json` schema in `packages/contracts`, versioned, optional; first-party manifests for the three starters live in our repo, not in the skills.
- **State:** stateful skills write under the workspace; the UI reads from there; no hidden databases.

## 6. Phase placement
- **Phase 0 additions:** (a) read the three real `SKILL.md` files and LICENSEs; (b) spike: how DeepTutor stores/loads skills and how OpenMAIC stores user skills; (c) spike: run `am.mjs` in the DeepTutor sandbox with Node 20 and no network; render its output in a sandboxed frame; (d) check book-study's license; (e) inventory the formats of Claude Code skills/plugins, Codex skills, and Cursor rules from official docs and draft the tool-name mapping table; (f) assemble the first 50-skill corpus.
- **Phase 1:** Skills Hub v1 (browse, marketplace search, install from URL/zip, enable per workspace, launcher forms, chat palette), the universal compatibility layer v1 (SKILL.md, tool mapping, commands, variables), and the three starters working. Start the compatibility corpus.
- **Phase 2:** compatibility layer v2 (plugins, subagents, MCP, hooks policy, rule import), skill builder, versioning, skill-specific views (skill map, page viewer and library, reading dashboard), bridges to Memory/Practice, run history, unified library across both runtimes; corpus at 90 percent.
- **Phase 3+:** polish, safety review, update flow, more starter skills, design-language pass.

## 7. Parity matrix rows to append (section C)
| # | Feature | Status | Evidence |
|---|---|---|---|
| C9 | Skills Hub: browse/search; install from GitHub URL, skills.sh URL, pasted `npx skills add` command, zip/folder; enable per workspace; update; remove | | |
| C10 | Launcher forms and chat composer "+ Skills" and `/` palette | | |
| C11 | Skill safety: scan on install, plain-language permissions, sandboxed exec, no network by default, audit badges | | |
| C12 | Starter skill `socratic-tutor` with skill-map view | | |
| C13 | Starter skill `answer-me-with-html` with sandboxed page viewer, Pages library, Reply-to-chat, always-on switch (off by default) | | |
| C14 | Starter skill `book-study` with reading-coach dashboard (compile, quiz, review, query, compare, questions, status) | | |
| C15 | One skill library visible to both DeepTutor and OpenMAIC runtimes (incl. their existing skills) | | |
| C16 | Run history and outputs library | | |
| C17 | Universal compatibility layer: skills written for Claude Code/Codex/Cursor/others run (tool mapping, commands, plugins, MCP, variables, rule import) | | |
| C18 | Compatibility corpus of 50+ real skills with 90%+ Full/Adapted | | |
| C19 | In-Hub marketplace search (skills.sh + GitHub) and one-click install | | |
| C20 | Skill builder UI (template or description to SKILL.md, test, version, export) and "save chat as skill" | | |
| C21 | Skill versioning, update summaries, rollback | | |

## 8. Acceptance criteria
1. A non-technical user installs each starter skill and runs it **without opening a terminal or editing a file**; 3 clicks or fewer from Hub to first result.
2. Each starter works offline after install, except for the model call (a local model works).
3. A skill cannot reach the network or files outside its allowed areas (tested with a hostile test skill).
4. Removing a skill removes its files, enablement, and registry entry; outputs the user created remain until deleted.
5. All three run on the Windows development setup and in the compose stack.
6. Every row C9-C21 verified with evidence.
7. Compatibility corpus: 50+ real skills installed and smoke-tested; 90 percent or more run at Full or Adapted; the report is committed.
8. A skill written for Claude Code (including a plugin with commands and a subagent) installs and runs with no manual editing.

## 9. Ask-first
book-study license; any skill that requests network or exec outside the sandbox; enabling auto-update or any telemetry; bundling third-party skills in our repo (check each license and keep notices); shipping `answer-me-with-html` video export (needs ffmpeg/Chrome/TTS); changing upstream skill storage with a patch.
