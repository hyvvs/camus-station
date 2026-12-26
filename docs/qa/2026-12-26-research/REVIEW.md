# Camus Station · Research

26 December 2026 · Production candidate · Owner review pending

[Open the offline comparison viewer](index.html) locally. Switch between Connections, Provider profiles and Classroom providers. Their outer edges, navigation and search should stay in place. Select Phone for the compact version. These are screenshots. The production app remains unchanged during review.

![Home with the ridged terrain figure and study activity](home-1440.png)

## Review set

Captured with an isolated ten-service installation and synthetic workspace data. Desktop is 1440 × 900. Phone is 390 × 844. The provider editors use a fresh workspace without a live account. The figures come from three generated height fields. They represent no user data.

| Screen | Desktop | Phone |
| --- | --- | --- |
| Home | [Ridged terrain](home-1440.png) · [Impact basin](basin-1440.png) | [Home](home-390.png) |
| Connections & models | [Workspace](connections-1440.png) | [Workspace](connections-390.png) |
| Provider profiles | [Chat](tutor-connections-1440.png) | [Chat](tutor-connections-390.png) |
| Classroom providers | [Model services](classroom-providers-1440.png) | [Model services](classroom-providers-390.png) |
| Chat | [Composer](chat-1440.png) | [Composer](chat-390.png) |
| Classroom | [Lesson composer](classroom-1440.png) | Picker exercised in the functional suite |
| Library | [Learning](library-1440.png) | [Learning](library-390.png) |
| Skills | [Inventory](skills-1440.png) | [Inventory](skills-390.png) |
| Appearance | [Research](appearance-1440.png) · [Classic](classic-1440.png) | Device switch checked on desktop |

## Five changes from the previous interface

1. Different provider widths displaced the search box and left navigation. All three native editors now use the same outer bounds, rail and scroll area in a given layout.
2. Provider profiles shared a path with the central settings page. A distinct route opens the actual profile editor. The Classroom link opens its own model service controls, including when opened directly.
3. Wallpaper brightness used to compete with labels and forms. The default has a quiet graphite surface. A personal image and the built-in wallpaper remain available with controlled contrast.
4. The floating desktop controls consumed space beside the work. Desktop navigation now shares a single top line. On small screens the destinations move below the work.
5. The repeated glass containers competed with each other. Home now uses one terrain figure, a materials index, recent work and the plan. Library and Skills use aligned rows. Chat and Classroom give the composer priority.

## Checks and boundaries

The production check in [check_research_ui.cjs](../../../deploy/tests/check_research_ui.cjs) exercises widths 320, 390, 768, 851, 1024, 1440 and 2000. It compares nine measurements within one CSS pixel across all three editors, checks navigation hit targets, tests scrolling and follows direct links. At 1440 the Research frame is about 1305 pixels wide. At 2000 it is 1580. Classic also matched outer bounds across five sampled widths. The original form content determines vertical scrolling.

The [Research rubric](../../UI-STANDARD.md) is a self-review of this sample. Depth and falloff 2, contrast of surfaces 2, separation through grid and lines 2, command bar 2, navigation clarity 2, content density 1, focal accent 2, typography and contrast 2, copy and cleanliness 1, motion 1. **17/20.** The workspace is synthetic, parts of Classroom retain technical wording, and the keyboard and motion sample covers the Home figure only. Remaining review includes populated workspaces, long translations, conditional states, accessibility and installed desktop behavior.

The Windows-profile captures in this folder are from `camus-runtime-smoke-31739026e7`, shell `camus-ram-shell-f43d9e3193`. The combined run on that build passed in `camus-runtime-smoke-e48bd3a9a8`. A separate browser check used temporary Daylight and wallpaper responses. The saved images use the actual fixture preferences. No model connection, owner data or active installation was required.

## Reversibility

In the candidate, choose **Settings → General → Appearance → Interface on this device → Classic**. Changing the layout and reloading preserved the workspace appearance record. Other tabs followed the change. The [rollback record](../../adr/0102-research-interface.md) includes the pre-redesign tag and independently restored source bundle. No migration is required.
