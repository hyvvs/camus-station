# Parity matrix: "does everything they do"

Seeded from the upstream READMEs (DeepTutor v1.6.15, OpenMAIC v1.4.2 stable / v1.5.0-rc.1). **Re-verify against the pinned tags in Phase 0**; add rows for anything missing. Each row gets: status (`not started` / `baseline works` / `integrated` / `verified`), evidence link, notes. A row is `verified` only in the merged build with evidence (test or screenshot).

## A. DeepTutor features
| # | Feature | Status | Evidence |
|---|---|---|---|
| A1 | Chat agent loop (tools, multi-round, `ask_user` pause, streaming, stop/regenerate) | | |
| A2 | Chat tools: brainstorm, web_search, paper_search, zotero_search, reason, geogebra_analysis, imagegen, videogen | | |
| A3 | Contextual tools: rag, kb_files, knowledge_frontier, read_source, read/write memory, read_skill, load_tools, exec, web_fetch, notebook tools, question_bank, github, consult_subagent, workspace_* | | |
| A4 | Capabilities: Ask Questions, Quiz, Research (deep_research), Visualize, Solve (deep_solve) | | |
| A5 | Course Study / My Courses (Little Tutor, Ask Questions) | | |
| A6 | Mastery Path (gated modes) and Practice (daily practice, question-bank practice, mistakes, scheduled repetition) | | |
| A7 | Immersive Reading: documents, EPUB, YouTube/Bilibili video, audio; citations, annotations, read-aloud | | |
| A8 | Audio Overview | | |
| A9 | Task Board | | |
| A10 | Partners (persistent companions) and IM channels (Feishu, Telegram, Slack, Discord, DingTalk, QQ, WeCom, WhatsApp, Zulip, Mattermost, Matrix, Mochat, Teams, WeChat) | | |
| A11 | My Agents: connect/consult subagent harnesses (Claude Code, Codex, Grok CLI, Antigravity, Kimi, opencode, MiMo, Hermes, OpenClaw, DeepSeek); import past conversations | | |
| A12 | Co-Writer (selection-aware editing, docx import, Markdown/Word export) | | |
| A13 | Book (living books, typed blocks, page chat, export) | | |
| A14 | Knowledge Center: engines (LlamaIndex, PageIndex, GraphRAG, LightRAG, LightRAG Server, WeKnora, IMA, MarginNote 4, Kiwix, Obsidian), versioned indexes, GitHub/doc-site/folder sync, parsing engines (MinerU, Docling, Tika, markitdown, PyMuPDF4LLM, LiteParse), `kb eval` | | |
| A15 | Learning Space: notebooks, question bank, personas, skills, EduHub import, MCP services, CLI apps | | |
| A16 | Memory: 3-layer (L1/L2/L3) with graph, audit/curation | | |
| A17 | Content Workspaces (folders, isolation, resource assignment, export/migration) | | |
| A18 | Settings control plane (providers, language/task/embedding/search/voice/multimodal models, readiness, themes, usage stats) | | |
| A19 | Providers incl. local (Ollama, LM Studio, llama.cpp, vLLM, Lemonade), per-model capability overrides, OpenAI Codex OAuth (experimental, see AGENTS.md rule 5) | | |
| A20 | Auth: optional multi-user, admin/grants, learner and guardian accounts, device credentials | | |
| A21 | Code execution sandbox (runner sidecar / bubblewrap / restricted subprocess) and office skills (docx/pdf/pptx/xlsx) | | |
| A22 | CLI (`deeptutor init/start/chat/run/kb/...`, JSON/NDJSON agent interface) and root SKILL.md | | |
| A23 | i18n (many locales) and themes (Default, Cream, Dark, Glass) | | |
| A24 | Install paths: Docker, PyPI, source; Compose | | |

## B. OpenMAIC features
| # | Feature | Status | Evidence |
|---|---|---|---|
| B1 | One-click lesson generation from a topic or materials (outline stage, then scenes) | | |
| B2 | Multi-agent classroom: AI teachers and classmates, live discussion, roundtable debate, Q&A | | |
| B3 | Scene types: slides (narrated, spotlight, laser), quizzes with AI grading, interactive HTML simulations, PBL (v3) | | |
| B4 | Deep Interactive Mode: 3D, simulation, game, mind map, online programming; AI teacher operating the UI | | |
| B5 | Whiteboard drawing by agents (equations, flowcharts, shapes, charts) | | |
| B6 | TTS and speech recognition (providers incl. VoxCPM2 voice cloning, FunASR, Lemonade) | | |
| B7 | Web search and web fetch inside class | | |
| B8 | Agent workbench: durable sessions (leases, resume, steer), 24 built-in skills, user skills, course-building tools, PPTX import | | |
| B9 | Course library: folders, pinning, undo, freshness/sync, per-owner libraries | | |
| B10 | Knowledge base uploads (foldered, @-mentionable) and material extraction (documents, audio, video; MinerU, AliDocMind, ffmpeg) | | |
| B11 | Media generation (images, video) via configured providers | | |
| B12 | Export: PPTX, Resource Pack, offline HTML, classroom ZIP import/export, MP4 via render-service | | |
| B13 | Model configuration (`openmaic.yml` slots, presets, fallbacks, lock, allowUserKeys) and 20+ providers incl. local | | |
| B14 | Identity modes (single user, shared team with ACCESS_CODE, anonymous, custom owner auth) and PostgreSQL/S3 persistence | | |
| B15 | OpenClaw/Codex/DeepSeek/WorkBuddy skill package (`skills/openmaic`) and `@openmaic/*` SDK packages | | |
| B16 | i18n (12 locales) and dark mode | | |

## C. Integration features (ours; required for "one place")
| # | Feature | Status | Evidence |
|---|---|---|---|
| C1 | Single entry point, navigation, and unified home | | |
| C2 | One sign-in (SSO) across both products | | |
| C3 | One settings screen for providers/models that configures both | | |
| C4 | One knowledge/materials library usable by both (DeepTutor KB to classroom generation and back) | | |
| C5 | Classroom generation as a DeepTutor capability ("teach this as a classroom") | | |
| C6 | Quiz/attempt results from classrooms feed DeepTutor memory and mastery | | |
| C7 | Shared theme and language setting | | |
| C8 | Single-command deployment (compose) and single backup/export | | |
