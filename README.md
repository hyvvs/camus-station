# Camus Station

One learning application combining the complete pinned DeepTutor and OpenMAIC capability sets with Skills and continuous skill chats. A restrained reference to Albert Camus, a personal station for learning and practice; [brand and logo](docs/BRAND.md). This repository is an integration program in progress; full product parity is not yet complete.

[Download Camus Station 0.1.0](https://github.com/hyvvs/camus-station/releases/tag/v0.1.0): [Windows x64](https://github.com/hyvvs/camus-station/releases/download/v0.1.0/Camus-Station-0.1.0-windows-x64-setup.exe), [Mac Apple Silicon](https://github.com/hyvvs/camus-station/releases/download/v0.1.0/Camus-Station-0.1.0-macos-arm64.dmg), [Mac Intel](https://github.com/hyvvs/camus-station/releases/download/v0.1.0/Camus-Station-0.1.0-macos-x64.dmg). First-time setup requires Docker Desktop and the reviewed private offline engine bundle; the public installers do not contain or fetch personal engine images. [Setup and recovery](docs/DESKTOP-SETUP.md), [verified release scope and checksums](docs/releases/0.1.0.md).

Start with [STATUS](docs/STATUS.md) and the [active execution plan](docs/EXECUTION-PLAN.md), then the [development program](docs/MERGE-PROGRAM.md), [project ownership map](docs/PROJECT-MAP.md), [parity matrix](docs/PARITY-MATRIX.md) and accepted [ADRs](docs/adr/). All 118 parity rows remain mandatory.

| Source | Responsibility |
|---|---|
| apps/shell | Canonical desktop chrome, navigation, commands, material and appearance schema; also builds the native desktop bundle |
| apps/desktop | Windows/macOS native host, protected automatic offline runtime setup and recovery |
| services/gateway | Identity/SSO, shared appearance records, Skills orchestration and native adapters |
| packages/contracts | Shared invocation and interoperability contracts |
| upstream/deeptutor | Pinned v1.7.4 tutoring/knowledge/memory engine, minimal recorded opt-in hooks |
| upstream/openmaic | Pinned v1.5.0 classroom/authoring/playback engine, minimal recorded hooks |
| deploy | One local-owner stack, Caddy routing, isolated acceptance and provisioning |
| patches | Independent behavior and skin records for reproducible upstream maintenance |
| docs | Requirements, decisions, licensing and production acceptance evidence |

Read [deploy/README.md](deploy/README.md) for local operation. An existing owner stack must be reused: do not reinitialize its owner or delete its volumes. The 8080 preview and 8081 persistent owner stack are distinct. Credentials are entered privately in the application/operator workflow, never in chat or source.

The installed continuous frame and shared appearance present both native engines in one workspace; remaining dynamic states are being audited. Native providers, data and runtime boundaries remain intact. Centralized model/settings categories, editable shortcuts, official account access and complete feature/native usage acceptance remain required. See the current map for work order and the visual/G2/release gates. Preserve all upstream licenses. The exact native desktop dependency profile has recorded distribution approval; the personal engine image profiles remain private under their existing approvals.
