# 0102 · Research interface and stable Settings

26 December 2026 · Owner requested a visual detour during Work 4. Production review pending.

## One workspace

The shell owns layout and visual preferences. Research is the new build's default. Classic restores the prior presentation. A device-local value in `camus.interface.v1` follows storage changes across tabs. A blocked store falls back to the current document. Selecting an interface never calls the settings write API. Both layouts keep the existing background and palette records. Research starts on a plain surface when the bundled wallpaper is implicit. An explicit choice of that image is remembered locally. Existing personal backgrounds remain available.

The same local stylesheet reaches the shell, Chat, Learning and Classroom. The desktop command bar moves primary navigation to the bottom on small screens. Preserve entry points, keyboard actions, native controls, rich text, code highlighting and independent slide, page and reader content. Home draws three deterministic height fields on demand. A directional shading pass and an occlusion horizon produce the point cloud. No external images, sensor data, statistics, animation loop or learner input are involved.

## One Settings viewport

All three editors consume the same inset, column width and height variables. Each editor owns its scrolling and validation. The tutor's return action follows the navigation rather than shifting it. Narrow displays collapse the index into Browse settings. The shell still owns `/settings/connections`. The native provider editor uses `/settings/provider-profiles` in continuous mode. Only its native render boundary maps it back to the engine's connections key. The native workbench opens its real controlled dialog when Camus requests a Classroom section. Direct routes, the account menu and the older Classroom entry still reach the same controls. No engine source or saved provider choices change.

## Recovery

In Appearance select **Classic** under **Interface on this device**. Reload to verify. This keeps the Settings width repair and the two routing repairs. A full source rollback uses the local annotated tag `camus-pre-redesign-20261226` at `2a9643c252b4bc8b8ac480c9b858e093c204aac0`. The independently verified bundle is `G:/merge-kit-backups/source-2026-12-26-2a9643c25/source.bundle` with SHA-256 `e3303da8f0007270aa8ae56d022dedc52d2fe478b09f76e351bd29d196fc7b4f`. Restore into a separate checkout and validate there. Keep existing volumes, private files and unrelated work in place. The bundle contains tracked source only.

[Production evidence and limits](../qa/2026-12-26-research/REVIEW.md). Review the existing screens before any installed rollout. Resume the Skills checks in [0101](0101-concurrent-skill-recovery.md).
