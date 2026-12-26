# ADR 0017: One persistent frontend with original native route trees

Status: Implemented behind an explicit opt-in; production verification in progress. This is not G2, installation, full parity, merge or release approval.

## Problem and decision

The owner requires a continuous Camus Station experience and full functionality from both engines. Warm SSO alone still replaces documents. Use one authority-origin Next frontend, with one persistent desktop and the original native pages, nested layouts, providers and components. Next parallel route slots retain each engine; React Activity hides the inactive tree. Physical route adapters preserve native parameter names. Empty primary leaves anchor Next metadata for every real URL; no framework code is patched. Direct Settings navigation targets General rather than a redundant redirect.

The host uses the pinned Tutor Next 16.4.5/React 19.2.3 toolchain. Each native source issuer resolves its own aliases and locked packages; native editor dependencies are not flattened. Explicit per-engine type resolution checks their original types. Standalone builds retain their original toolchains and entry points.

## Native boundaries

- Tutor HTTP/files/SSE/WS retain their original protocol under /native/tutor; Classroom APIs retain /api. ADR 0016 defines their authenticated edge. No global fetch/history override, iframe stitching, HTML/RSC rewriting or native database access in the frontend.
- Root providers keep original initialization, locale/device inputs, dialogs, model/agent registries and native storage notices. A small version-bound Next context adapter keeps each retained engine's pathname, search and dynamic IDs independent, including their overlapping workspaceId parameter names. Original routers and server page props remain intact.
- The original native workspace remains the scope authority. Dock hrefs retain its selected scope; the Chat dock resumes its actual native conversation URL rather than opening a fresh /chat. Explicit Start a chat and native New chat keep the original creation path. Persistent cross-restart study-context ownership remains S3.
- Original unsaved/busy/appearance guards run before navigation. Native Settings is disposed after an approved exit as in the original app; save/discard behavior and re-entry must be tested. The opt-in Tutor approval branch uses its original router for same-origin UI destinations, without disabling future unload guards.
- Server-owned Classroom gates stay native: the optional runtime probe calls the exact original sandboxWorkspaceEnabled predicate. The gateway projects only validated booleans. Revalidation keeps an already verified form mounted while reading; initial failures remain errors rather than an invented disabled state. Every operation still authorizes at the original API.
- Native installation administration is restored only for an explicitly configured exact verified owner subject, retaining publisher-only behavior for others. No owner ID/data migration or automatic multi-user administration.
- Classroom's one reachable Server Action remains in the native server. The first-party gateway accepts one fixed operation and bounded argument, requires authority session/Origin/CSRF, supplies the build-pinned public action reference and signed native principal, and forwards unchanged bounded RSC bytes. The original React codec reads the result. The native deletion function, owner and protected-session checks remain original. Public action metadata is extracted without its encryption key; native/frontend manifests must agree before the disposable run. No arbitrary target/action, database copy or write replay.
- Original compiled presentation CSS/public assets come from recorded immutable build inputs. Only the active engine sheet applies, with canonical chrome last. Functional public-asset collisions fail for review. Native CSS modules still compile normally; no native style source is rewritten. Canonical branding and appearance remain first party.
- Successful canonical model apply/restore invalidates original Tutor options and reloads the original Classroom model-settings client. It is a cache notification, not another settings authority. Full settings/config ownership, scopes and conflicts remain S3/S4.

## Verification and limits

The full native Tutor Node/unit/type suites pass after the navigation seam. Classroom's frozen suite passes 16,419 tests with 889 native skips before and after the role/gate seams. Focused real jose contracts and first-party gateway security tests pass. Production builds and a separate native type probe pass; these do not establish every workflow.

Joined production checks are running against real services and a fresh isolated owner/local synthetic model. Regressions found so far (Home header obstruction, form unmount during gate refresh, Next metadata with only retained parallel leaves, and Chat dock opening a new conversation) are fixed and rerun rather than counted as passes. Only final passing receipts may promote bounded acceptance.

Before installation: complete actual route/history/draft/save/discard/scope/stream/reload/expiry checks, current-profile CSS/assets and responsive/contrast evidence, and preserve/export browser data on the old native origins. The installed owner app, all volumes, ChatGPT connection and model defaults remain unchanged. Player/editor/Workbench/jobs and all optional modules, all three journeys and all 118 parity requirements remain mandatory. Existing visual/G2/license/merge/release gates remain.

## Reproduction and rollback

Use deploy/prepare_continuous_assets.py with recorded image inputs, deploy/prepare_continuous_context.py, deploy/Dockerfile.continuous and the dedicated disposable combined-native acceptance profile. Source inputs and image IDs are recorded privately; no owner environment or data enters the context. Local Docker input tags must be verified against exact image IDs before/after builds. The common mode defaults off; rollback keeps the prior installed images/origins and original data. No owner deployment is changed by building or running these fixtures.
