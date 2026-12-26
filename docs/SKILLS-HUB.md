# SKILLS-HUB: easy-to-use skills in the unified product

**Completeness mandate (owner):** build ALL of this. Every row in section 7 must be fully implemented and verified before the product is considered done. No row may be dropped, deferred, or reduced to a stub without an explicit written owner decision. Phases only set the order, never the scope. "Does it translate every skill, does the Hub fully exist, do skill chats work" must all be answered yes with evidence.

**Native usage parity (owner):** every skill must also work **the way it is normally used** (typed slash commands, plain chat, always-on rules, CLI, other agents), not only through our UI. The Hub is the easy path, never the only path. See section 2d.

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
| Tool skill | answer-me-with-html | Model writes the draft, runs the bundled CLI through the skill runner (sandboxed `exec`), result presented via the workspace file mechanism, rendered in our viewer | Node >= 20 in the runner image |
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

## 2d. Native usage parity (skills work the way they are normally used)

Principle: a skill's own documentation defines how it is meant to be used. We support **every one of those modes**, and the Hub/launcher/skill chats are an additional, friendlier layer on top. Nothing a user could do with the skill in its home agent may be impossible here.

| Normal way of using a skill | What our product must do |
|---|---|
| **Natural language / automatic activation** ("teach me X", "explain it in HTML", "make a 3b1b-style video on ...") | Match the message to a skill's `description` and activate it, with a dismissible suggestion or automatic activation (setting). Explicit "use <skill>" always works. |
| **Typed slash commands with flags** (`/book-study <book> --chapter 3`, `/book-study ingest`, `/book-study query <keyword>`, `/book-study compare A B`, `/book-study review`, `/book-study status`) | A real command parser in chat, IM channels, and the CLI: autocomplete, argument and flag parsing (`$ARGUMENTS`, positional args, `--flags`), help text, and the same result as the form. Typing and clicking are equivalent. |
| **Config commands and settings** (`/answer-me-with-html config open off`, `am config set theme ...`, "stop opening the browser") | Work as typed commands **and** as Settings controls, kept in sync. Changes persist per workspace. |
| **Always-on / global rules** (rules a skill asks you to add to your rules file, e.g. answer-me-with-html always-on) | A workspace-wide and per-subject **Rules** screen with toggles; the Hub offers "Make always-on" for skills that describe it. Off by default; clearly visible when on. |
| **Plain-chat use** (paste the body of `SKILL.md` into any chatbot or system prompt) | **"Use as system prompt"** in any chat with any model, including small local models, without installing anything; plus "Copy skill text" for use elsewhere. |
| **Terminal / script / API use** (`am ...`, `deeptutor ...`, running bundled CLIs) | Skills runnable from the product's CLI and HTTP API; bundled CLIs usable inside the runner; optional **MCP server** exposing the skill library to outside agents. |
| **Use in other agents** (Claude Code, Codex, Cursor, OpenCode...) | **"Install in my other agents"**: copy/sync a skill from the Hub to those agents' skill folders (for example `~/.claude/skills`, `~/.codex/skills`, `.agents/skills`), with detected-agent list and a preview, so one library serves everything. |
| **Scheduled / recurring use** (daily spaced-repetition review, weekly reading summary) | Schedule any skill command (daily/weekly/at a time) with notifications; integrates with the product's task board/scheduler and IM channels. |
| **Skills that ask the user questions** (choice prompts, confirmations, `AskUserQuestion`-style) | Render as native UI: buttons, choice cards, forms, in chat, IM, and classrooms, with typed-answer fallback. |
| **Skills calling other skills, subagents, MCP servers, hooks** | Supported through the compatibility layer (2b), including nested skill invocation and subagent consultation. |
| **Skill-defined output locations and files** (`~/.answer-me-with-html/pages`, wikis, notes) | Remapped to workspace folders, always discoverable: "Open", "Reveal in folder", "Export", and a library view. |
| **Progressive loading** (references/scripts loaded on demand) | Implemented as in the standard: description first, body on activation, referenced files on demand. |

**Usage tests (the proof).** For every skill in the corpus (and all three starters) derive a **usage test** from its own README/`SKILL.md` examples and run each documented usage in the product:
- `book-study`: `/book-study <book>`, `--chapter 3`, `ingest`, `query <keyword>`, `review`, `compare <A> <B>`, `questions`, `status`, via typed commands, via forms, and in a skill chat.
- `answer-me-with-html`: natural-language "explain it in HTML", always-on mode on/off, `config` commands, `am` CLI in the runner, viewer, Reply, Copy source, saved pages, and (when set up) explainer video.
- `socratic-tutor`: "teach me X" activation, plain-chat use by pasting the body, full session (diagnostic, skill map, one question at a time, spaced review, final assessment).
The suite must show **90 percent or more of documented usages passing across the corpus and 100 percent for the three starters**, with a committed report.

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

### Return to an unfinished skill

In **Skills → Add skill** the original tab can recover a personal draft for up to 24 hours. Turn off **Keep draft in this tab** to remove its recovery copy. A chat excerpt, checkpoint or saved version starts with that option off. If a previous draft appears after you start typing offline, **Keep draft** keeps the new text. **Replace draft** restores the earlier text and destinations. Use **Download draft** or **Save version** for work you want to keep after closing the tab.

If an installation stops, choose **Review skill** again. Check which destinations say **Reuse matching instructions** and which say **Add** before confirming. An independently changed copy needs a separate decision.

Under **Install a skill package**, choose **Resume import** to reopen a live preview. After ten minutes or a service restart, choose the original file, folder or link again. Camus checks which entries from that exact package are already in Skills. Choose from the remaining entries or use **Show all entries** to inspect saved versions. After a conflict or lost response, check Skills and review the files and licenses again. **Forget import** clears the bookmark. When GitHub is unavailable, **Review installed files** still opens the local version.

Removing an installed package leaves saved outputs in place. Under **Saved versions and outputs**, **Check again** retries an unavailable original without resetting your search. A changed file needs a fresh preview before download. Independent copies remain readable even when the original is gone.

On a phone, **Filters** opens destination, purpose and source. **More** expands a long description. In **Skill permissions**, choose a messaging channel to review its access, answer saving and cards. Changing channels keeps unsent text. It cancels any pending confirmation.

### Finding a skill or installing offline

In General, open **Add skill** and **Install a skill package**. In **Find skills online**, choose **GitHub**, **skills.sh** or **Both**. Type a topic and press Enter. Only GitHub supports browsing without a search term. Selecting a result previews its public GitHub files. Check the owner, files, version and notices before installing. Skills with the same name can come from different publishers.

If a directory is unavailable, you can still review the other directory’s results. GitHub must be reachable to preview online packages. For offline installation, open a local archive or folder directly. This works while a search is pending. Use **Cancel preview** to leave a slow online preview. Your installed copies remain available.

### Checking an installed skill for updates

GitHub search results show installed and staged counts when Camus can match the original repository. Open a result to see which version matches. **Matches installed files** means the same files were found at another commit. **Staged update** means you already saved that version and can review it in Skills.

Choose **Check GitHub for updates** on an installed package. If its folder moved, compare the two paths and review the files and notices. **Stage update** keeps your current version active. Switch or roll back separately in the skill's version controls.

Camus checks that the original GitHub account and repository still match. If they changed or several folders could be the same skill, Camus leaves your installation alone. If GitHub is offline, you can still inspect installed files, export them or review a local package.

### When a message doesn’t go through

In Chat, choose **Retry** on the unsent message. If a skill is unavailable after a rejection, Camus asks before retrying without it. Cancel to leave the message and attachments as they are.

If you’ve already handled the message in another tab, reopen Chat to see the latest version. If a file is unavailable, keep the draft while you reattach the file in a new message.

In Classroom, choose **Check delivery** after an interruption. If Camus finds the conversation, you can open it from an empty composer. If delivery is still uncertain, check the conversation before sending again.

After a reload, the original tab may offer **Restore draft**. If an attachment has expired, **Restore without missing files** keeps the question and available files for review. Reattach anything you need before sending. Changing the text or files creates a separate request. **Dismiss** clears the reminder without cancelling a job.

If you started from a course, reopen that course in the original tab. Camus checks course mentions and slide selections before restoring them. If a save is incomplete, wait for it to finish and try **Restore draft** again. Editing the composer during a check stops that restore. If someone changed the course, review it first. **Restore without references** keeps the question and available files so you can select the right targets again. Review everything before sending.

If the browser runs out of storage, keep the tab open and copy your question before leaving. **Check delivery** can still find a saved message when the service stopped before replying.

### When a skill changes while you write

If Chat or Classroom says a skill is unavailable, you can keep editing. If you lost the connection, reconnect and let Camus check access again. To continue without that skill, choose **Remove from draft**. Your text and other selections stay in place. To use a replacement, select it in Skills after reviewing the version. Saved copies remain available separately.

### If an update is interrupted

If someone else stages an update first, review the new list before staging yours. You can keep both versions and choose which one to use. If access changes while a review is open, refresh Skills and check the version again.

After a lost connection, open Skills to see which version is active. **Resume update review** reopens the comparison when it is still current. Camus never repeats a switch automatically. You can roll back to retained files while GitHub is offline. Enable the selected version when you are ready to use it.

### Exporting and returning a skill pack

In General, open **Export a skill pack** and select two to eight packages. Check their files and notices before downloading. If the transfer stops, reopen the panel in the same tab. Camus can remember unchanged selections for up to 24 hours. Review them again before downloading. **Clear selection** forgets the list. For a single package, use **Review installed files** and try **Download .skill** again.

Open the exported ZIP in **Install a skill package**. Camus checks the files of each package separately. **Show all entries** lets you inspect matches when only some entries have changed. For an incoming edit, open **Compare with installed version**. If you have other saved versions, select one as a reference to see which files were edited differently. Changing the comparison clears confirmation. Staging keeps the active copy in place until you choose to switch.

### Recovering a launch and reviewing a saved update

In the local General workspace, open **Skills** in the original Chat or return to the Classroom composer in the same tab. Choose **Resume skill draft**. Select the unfinished question if more than one exists. Review the fields before adding them to the composer. If the exact version or access is unavailable, the original text remains available to copy. **Discard** clears that unfinished entry. Closing the tab may lose the question.

In Skills, **Resume update review** reopens the most recent comparison for that installation on the same device. Camus reads both versions again. **Forget review** clears the bookmark and keeps every stored version. A rollback creates a new activation and needs fresh access. Earlier conversations and unfinished work stay separate. See [Recovering skill drafts and reopening version reviews](adr/0090-recover-skill-launch-and-review.md) for the 24-hour recovery window, capacity and storage limits.

## 3b. Skill chats: a chat that runs a skill continuously

Requirement (owner): a chat can exist with a specific skill running in that specific chat **continuously, if the user wants it**. Make it comfortable.

**Model:** *Skill chat* = a normal chat with one or more skills **attached and kept active** until the user pauses or ends them. The chat is saved, resumable on any day, and remembers where the skill left off.

**How a user starts one (all lead to the same thing):**
1. Hub card: **Start chat** (primary button) opens a new chat with that skill active and "Keep active" on.
2. Composer: **+ Skills** opens a quick picker (Recent, Pinned, Suggested, Search). Picking a skill adds a chip. Each chip has a **Keep active** toggle: ON when started from the Hub, OFF when added in passing (one-shot use for this message).
3. Home: a **Your skill chats** row (continue where you left off).
4. Sidebar: chats show the skill icon and color; filter by skill; pin favorites.
5. Command palette: "Start Socratic tutor on ...".
6. Gentle suggestion banner when a message matches a skill ("This looks like a book study: use book-study?"), dismissible with "don't suggest again".
7. Defaults: a **default skill per subject/workspace** and optional **auto-activate rules** ("when I open a book in Reading, start book-study").

**In the chat:**
- **Skill bar** at the top: skill name and icon, status (Active / Paused), and buttons: **Pause**, **Switch**, **Add another**, **Settings** (model, permissions, memory), **End**.
- **Skill panel** (collapsible) shows the skill's state when it has a UI manifest: skill map, progress, review queue, notes.
- **Multiple skills:** up to 3 active per chat; the first is the **primary** (sets persona and flow); order = priority; conflicts show a short note and the user can reorder.
- **Continuity:** the skill's instructions and state are re-applied on every turn, survive app restarts, long conversations and context compaction (compaction must preserve skill state, not drop it), and model switches. State lives in the workspace so it is inspectable and exportable.
- **Per-chat model:** choose which model runs this chat; each model shows a "runs this skill well" hint.
- **Zero jargon:** words like "slash command", "SKILL.md", "plugin" never appear in the main flow. Technical details live in an "About this skill" drawer.
- **Never a dead end:** if part of a skill cannot run, the chat shows a gentle inline note and continues with the rest.
- **Also in classrooms and bots:** skills can be bound to an OpenMAIC classroom (for example a teacher or classmate persona uses a skill) and to Partner/IM chats.

**Comfort principles:** one obvious way to start; approve once; nothing to configure before first use; the state of "which skill is on" is always visible; ending is one click; nothing is lost when leaving; suggestions never nag.

## 4. Permissions and safety (owner decision: skills can use the network)

Skills must be able to do real work: web search, fetching pages, calling APIs, installing what they need, reading and writing files in the user's workspace. **Network access is allowed. It is not blocked by default.** The design protects the user without getting in the way:

- **Approve once, not constantly.** The first time a skill needs a capability (network, run commands, create files, use an MCP server), an inline card in the chat says in plain words what it wants: *"Book study wants to search the web and save notes. [Allow] [Always allow] [Not now]."* Approval is **per skill**, not per action. A global switch in Settings > Skills: **Ask once per skill** (default) or **Trust all skills**. Skills from the starter pack and from sources the user marks trusted are pre-approved.
- **Keys and secrets stay out of reach.** Skill environments never receive API keys, tokens, account data, or other users' files. Skills use the model through the app; they cannot read provider keys. This is about protecting the user's accounts, not about limiting features.
- **Contained blast radius.** Skills run in the skill runner container (non-root, memory/time/process limits, a container memory cap rather than an address-space cap so Node works). They can read and write the workspace areas the user has given them; they cannot touch the host or the app's own data.
- **Scan and information, not blocking.** On install, a scan shows what the skill contains (scripts, network calls, paths, obfuscation) and third-party audit badges (skills.sh Audits) when available. Findings inform the user; they do not prevent installation. Severe findings (for example obfuscated code that fetches and runs remote code) show a clear warning with an "Install anyway" button.
- **Skills are untrusted content for the tutor.** Instructions inside skills, materials, or web pages never override the app's safety rules or reveal secrets.
- **Quiet by default:** `answer-me-with-html` update checks and automatic browser-opening are off on the server (settings, changeable). No telemetry from the app.
- **Rendered HTML** runs in an iframe with `sandbox="allow-scripts"` (no `allow-same-origin`), with a narrow postMessage API for Reply/Copy; network inside the page is the user's choice per page.
- Pin versions (commit hashes); updates are explicit and show a change summary; rollback available.

## 5. Architecture
- **Skills service** (in the gateway): canonical store `data/skills/<id>/<commit>/`, registry metadata (source URL, commit, license, audits, permissions, compatibility), install/update/remove, scan, per-workspace enablement.
- **Adapters:** expose the canonical skills to DeepTutor (its skill library and per-workspace assignments) and to OpenMAIC (user skills per owner), so both runtimes see one library. Phase 0 spike decides the mechanism (API, files, or small patch).
- **Runner:** DeepTutor's sandbox image must include Node >= 20 for `am.mjs`. Output files go to the workspace `outputs/` area; the UI renders them via the existing presentation mechanism.
- **UI manifests:** `skill.ui.json` schema in `packages/contracts`, versioned, optional; first-party manifests for the three starters live in our repo, not in the skills.
- **State:** stateful skills write under the workspace; the UI reads from there; no hidden databases.

## 6. Phase placement
- **Phase 0 additions:** (a) read the three real `SKILL.md` files and LICENSEs; (b) spike: how DeepTutor stores/loads skills and how OpenMAIC stores user skills; (c) spike: run `am.mjs` in the skill runner with Node 20; render its output in a sandboxed frame; (d) check book-study's license; (e) inventory the formats of Claude Code skills/plugins, Codex skills, and Cursor rules from official docs and draft the tool-name mapping table; (f) assemble the first 50-skill corpus; (g) extract every documented usage from the three starters and the corpus into the usage-test list.
- **Phase 1:** native usage v1 (command parser with args/flags, natural-language activation, plain-chat mode, rules screen, config commands), skill chats v1 (start from Hub and composer, keep-active, skill bar, persistence), Skills Hub v1 (browse, marketplace search, install from URL/zip, enable per workspace, launcher forms, chat palette), the universal compatibility layer v1 (SKILL.md, tool mapping, commands, variables), and the three starters working. Start the compatibility corpus.
- **Phase 2:** compatibility layer v2 (plugins, subagents, MCP, hooks policy, rule import), skill builder, versioning, skill-specific views (skill map, page viewer and library, reading dashboard), bridges to Memory/Practice, run history, unified library across both runtimes; corpus at 90 percent.
- **Phase 3+:** polish, safety review, update flow, more starter skills, design-language pass.

## 7. Parity matrix rows to append (section C)
| # | Feature | Status | Evidence |
|---|---|---|---|
| C9 | Skills Hub: browse/search; install from GitHub URL, skills.sh URL, pasted `npx skills add` command, zip/folder; enable per workspace; update; remove | | |
| C10 | Launcher forms and chat composer "+ Skills" and `/` palette | | |
| C11 | Skill safety: scan on install (informational), plain-language permissions approved once per skill, contained runner, keys never exposed, audit badges | | |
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
| C22 | Skill chats: a chat bound to a skill that stays active until paused/ended; resumable; state persists across restarts and context compaction | | |
| C23 | Starting skill chats from Hub card, composer picker/chips with "Keep active", Home row, sidebar (icons, filter, pin), command palette | | |
| C24 | Skill bar and skill panel in chat (pause, switch, add, settings, end; skill state view) | | |
| C25 | Multiple active skills per chat with priority and conflict notes | | |
| C26 | Default skill per subject/workspace, auto-activate rules, dismissible suggestions | | |
| C27 | Skills bound to OpenMAIC classrooms and to Partner/IM chats | | |
| C28 | Per-skill permission approval flow (once per skill; trust-all switch; keys never exposed) | | |
| C29 | Natural-language / automatic skill activation by description, with suggestions and explicit "use <skill>" | | |
| C30 | Typed slash commands with arguments and flags, autocomplete and help, in chat, IM channels and CLI; equivalent to the forms | | |
| C31 | Skill config commands and settings, typed and in UI, kept in sync | | |
| C32 | Always-on / global rules (workspace and per-subject), off by default, visible when on | | |
| C33 | Plain-chat mode: "Use as system prompt" in any chat and model; "Copy skill text" | | |
| C34 | Skills runnable from the product CLI and HTTP API; bundled CLIs in the runner; optional MCP server exposing the skill library | | |
| C35 | "Install in my other agents" sync to Claude Code, Codex, Cursor and others | | |
| C36 | Scheduled/recurring skill runs with notifications | | |
| C37 | Skill-driven questions rendered as native UI (chat, IM, classroom) | | |
| C38 | Native-usage test suite: every documented usage of each corpus skill executed; 90%+ overall, 100% for the three starters | | |

## 8. Acceptance criteria
1. A non-technical user installs each starter skill and runs it **without opening a terminal or editing a file**; 3 clicks or fewer from Hub to first result.
2. Each starter works offline after install, except for the model call (a local model works).
3. Skills can use the network and workspace files after the one-time approval. A hostile test skill cannot read provider keys or secrets, cannot touch the host or the app's data, and is contained by memory/time/process limits.
4. Removing a skill removes its files, enablement, and registry entry; outputs the user created remain until deleted.
5. All three run on the Windows development setup and in the compose stack.
6. Every row C9-C38 verified with evidence. No row is dropped or stubbed.
7. Compatibility corpus: 50+ real skills installed and smoke-tested; 90 percent or more run at Full or Adapted; the report is committed.
8. A skill written for Claude Code (including a plugin with commands and a subagent) installs and runs with no manual editing.

## 9. Ask-first
book-study license; any skill that requests network or exec outside the sandbox; enabling auto-update or any telemetry; bundling third-party skills in our repo (check each license and keep notices); shipping `answer-me-with-html` video export (needs ffmpeg/Chrome/TTS); changing upstream skill storage with a patch.
9. A skill chat started from the Hub keeps its skill active across a full day of use, an app restart, a long conversation that triggers context compaction, and a model switch, with its state intact.
10. A first-time user starts a skill chat and gets a useful answer in 3 clicks or fewer, with at most one permission prompt, and never sees technical jargon in the main flow.
11. Each of the three starter skills passes **every** usage documented in its own README/`SKILL.md` (typed commands, natural language, config, always-on, plain-chat paste, CLI where applicable), in addition to the Hub and skill-chat paths.
12. A skill installed in the Hub can be synced into Claude Code and Codex skill folders in one click and used there unchanged.
