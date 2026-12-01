# Native persistence and recovery checkpoint

S2-02/S2-03/S3-01 remain active; S4-01 begins with an explicit optional native runtime. No owner installation, data migration, full parity, visual/G2 acceptance, merge or release is claimed.

## Accepted execution

Disposable **70425aac7b exits 0** on frontend **46aced9f85e821121b9bd73e3a868adcd4b110307b8d84ded9f560eb1ef6191f**, Tutor API **37e2ce3478e1426937df7c471e0675f524d38d3852cdcd97f3f3f7d21a72df8b**, gateway **6b230a15a8459666d0f183b422d3c02fa1c5d3261be07efa7bf27c2956754682**, pinned Caddy 2.10.2 and the recorded Caddyfile. [Production log](production.log), [native module receipt](native-modules.json), [build receipt](module-build.json).

The original native catalogue reports **6/25 installed and ready**: core, server, memory, notebook, solve and visualize. Original Memory overview/read/write/restore and Notebook creation, record metadata, rename, export and deletion execute. The original workspace boundary returns 404 for another workspace's notebook; the original visualizer catalogue responds. Saved notebook/memory and gateway reference metadata remain readable across actual Tutor/gateway restarts using the original client's ordinary Settings/Chat recovery. This proves eventual recovery, not absence of transient restart responses. Solve/visualization generation and the remaining 19 modules are not accepted here.

The same run passes saved scope/conversation resume, explicit new Chat/General intent, independent tabs, real revision conflict/retry, original Settings cancel/save-draft/discard/approved exit, workspace switching/separate drafts, Classroom Settings/focus, background streamed reply, authority-session expiry, transcript reload and default restoration. The frame survives with zero cross-engine document requests, SSO handoffs or page errors. Every pre-existing container and volume is retained; only the random fixture and its fresh volumes/network are removed, and its port closes. Earlier f3d75ab550 also passes, before the final build-only pip environment correction; the final exact image is the 70425aac7b receipt.

## Completed-chat race

Failing 600d514b9e receives DONE sequence 8, then **44 ms later** applies a stale background response with status running/no active turn. The server is completed, while the browser resets to streaming/lastSeq 0. [Timing proof](stale-snapshot.json). Repeated failures 89cdae6b37, f45c303c70 and 753845539e are not accepted runs.

[Native patch 0004](../../../patches/deeptutor/0004-stale-session-revalidation.md) adds two source lines: remember the entry before reading, and reject a background snapshot if it changed while awaiting the response. Foreground loads remain original. Tests execute the actual native callback: two failing stale-completion/preference cases before, all five pass after. Shell **52 pass** on Windows and pinned Linux offline/nonroot/read-only. Fresh unchanged-source native run **6e579bf84c** passes **1,407 Node / 1,468 unit / 262 files / typecheck**; separate composition checks **8,755 files / zero diagnostics**, and the production build succeeds. The extra 16ed60e4e2 repeat overlapped an edit and is not used as a clean before/after baseline. The helper now records source hashes and rejects drift. [Native suite](native-frontend.log), [shell Windows](shell-windows.log), [shell Linux](shell-linux.log).

The conservative behavior ledger is 51 lines including 18 existing test lines, 33 runtime source lines. Tutor skin remains 145; Classroom source/budgets are unchanged. Existing fresh pre-patch baselines remain in the recovery review; this patch is isolated for upstream review.

## Restart transport and fixture corrections

Real b0d0dc2886 exposes a transport EOF after service restart. The edge permits GET/HEAD transport retries for up to three seconds, including the read-only native authorization proof. Authorization denials remain denials; writes received by the engine are not replayed. The mechanism follows [Caddy's documented transport policy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#load-balancing), tested against pinned 2.10.2.

Old-config fixture **cbdc669191 fails** its dropped read with 502; updated **e0dd7d318e exits 0**: off/on host isolation, query/body/range/download/SSE/WS, private/cross-origin denial, forged credential replacement, two dropped native/auth reads followed by success for both engines, a received POST counted exactly once, and bounded permanent failure. No installed Caddy reload was performed. [Transport receipt](edge-recovery.json).

Initial restart checks used tmpfs, which vanishes on restart. The explicit test overlay now uses fresh random-project volumes and retains only its matching synthetic native account. Generic auth readiness is not feature readiness; the final check waits for the saved record, then uses ordinary native navigation so the existing session-recovery callback participates. Raw test fetches do not implement that callback. Transient 401/503 responses remain visible in the receipt, not counted as uninterrupted availability.

573c2c3bb8 also read the still-visible Classroom composer immediately after clicking Chat. The harness now waits for the actual Chat route/engine/restored draft, as the existing native state test does. No native draft implementation changed to obtain this pass.

## Runtime and remaining scope

The opt-in image builds original disjoint v1.7.4 wheels offline from tracked source, checks matching base source/dependency closure, and proves no external distribution changed and PyMuPDF remains absent. Build scripts/Dockerfile/native source hashes are recorded. Base runtime Env, Cmd, Entrypoint, User and WorkingDir are identical: pip's offline setting applies only during build, preserving original runtime installers. Default core/personal full profiles remain. The overlay requires an explicit exact tested image and is not installed automatically.

The owner app remains on **2/25** core/server with original images/configuration, browser/server data, ChatGPT connection and defaults. Preserve/export old-origin browser data and finish ADR 0017 checks before installation. Document/media/knowledge dependencies, subset grants, full tools/providers/skills, Classroom/composed context, all three journeys and every 118-row requirement remain S3-S8 work. No full requirement row is promoted by this bounded checkpoint.
