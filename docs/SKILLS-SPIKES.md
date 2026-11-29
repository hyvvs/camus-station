# Skills Hub — Phase 0 spike results (2026-11-29)

Scope: [owner specification](SKILLS-HUB.md) §6. No Hub, adapters, upstream patches, plugin installers, model calls, or third-party skill redistribution. G1 remains pending. See [source and license inventory / 50-skill corpus](SKILLS-CORPUS.md) and [native storage, vendor formats and tool mapping](SKILLS-COMPATIBILITY.md).

## Reference and storage findings

The three reference SKILL.md files and available complete license texts were read from the pinned Git revisions in the corpus. Jane Street socratic-tutor is prompt-only, MIT; book-study is MIT at its pinned root (previously unknown), but the owner explicitly reserves license approval. Answer me with HTML is MIT with a Bangers OFL-1.1 notice; its single-file CLI additionally embeds a Temml font for which the pinned tree does not establish a corresponding notice. Do not vendor or ship it until that and actual bundled dependencies are cleared. The owner authorized a private isolated CLI test; no skill was enabled in either product.

DeepTutor stores full folders and resources, with workspace/account/grant filtering and on-demand read_skill. OpenMAIC stores user skills in owner-scoped PostgreSQL records, with virtual SKILL.md reads; ZIP import does not retain resources. Use the canonical pinned folder store from §5 and project only permitted data via adapters; do not use a global builtin directory or cross-owner store. The compatibility document inventories official vendor formats, actual candidate tools, and unsupported semantics.

## Isolated DeepTutor runner and offline HTML test

On the Windows development host, Docker Desktop's engine responded with version 29.2.1 and `docker system df` returned exit 0. C: free space had recovered from zero to 41,678,761,984 bytes (~38.8 GiB). This supersedes the earlier daemon outage, but does not by itself clear the full application baseline.

The stock DeepTutor v1.7.4 `Dockerfile.runner` installs PyMuPDF (license gate), and its unversioned apt nodejs is not evidence of Node 20+. The default Compose sidecar uses a shared network and shared workspace mount, with no per-command network namespace. Therefore the test used the **exact unchanged runner server** (`upstream/deeptutor/deeptutor/services/sandbox/runner/server.py`, pinned tag v1.7.4) in a **disposable test image**, not the complete stock runner image or Compose stack. No upstream source or production resource limits were changed.

### Source pins and reproducibility

- HTML skill commit `4ad397361bcb59b0791b84783ed99ef91d4b2f07`, path `skills/answer-me-with-html/scripts/am.mjs`, Git blob `7c1cc82fde33ab3a0caf1b439e73256fd6978209`, downloaded file SHA-256 `44e4610c22917cfd760e35619c394726b69e57881a3f211c2797cb973e41fa88`. See [pinned source](https://github.com/QingYunA/answer-me-with-html/blob/4ad397361bcb59b0791b84783ed99ef91d4b2f07/skills/answer-me-with-html/scripts/am.mjs).
- Test base images: `node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb`; `python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1`. Temporary image copies only Node binary and its LICENSE into Python base, uses UID/GID 1000, no pip/npm package installs. `docker build --network none --pull=false -t merge-kit-phase0-skills-probe:local .` returned 0; image manifest-list digest `sha256:e8cd77f0938114087802349ceb0fa6cd57dffd490e32f35cabcc392a883d9a40`.
- The exact test-only harness is retained under [phase0/skills-probe](phase0/skills-probe/). To reproduce the private test, stage the pinned CLI and notices in the ignored scratch directory, verify the SHA-256 above, and use the test Dockerfile and Python probe:

~~~powershell
$base='.phase0-artifacts/skills-hub'
New-Item -ItemType Directory -Force "$base/am-reference","$base/runner-probe","$base/outputs" | Out-Null
$ref='https://raw.githubusercontent.com/QingYunA/answer-me-with-html/4ad397361bcb59b0791b84783ed99ef91d4b2f07'
curl.exe --fail --silent --show-error "$ref/skills/answer-me-with-html/scripts/am.mjs" -o "$base/am-reference/am.mjs"
if ($LASTEXITCODE -ne 0) { throw 'CLI download failed' }
if ((Get-FileHash "$base/am-reference/am.mjs").Hash.ToLowerInvariant() -ne '44e4610c22917cfd760e35619c394726b69e57881a3f211c2797cb973e41fa88') { throw 'CLI hash mismatch' }
curl.exe --fail --silent --show-error "$ref/LICENSE" -o "$base/am-reference/LICENSE"
if ($LASTEXITCODE -ne 0) { throw 'MIT notice download failed' }
curl.exe --fail --silent --show-error "$ref/skills/answer-me-with-html/licenses/OFL-Bangers.txt" -o "$base/am-reference/OFL-Bangers.txt"
if ($LASTEXITCODE -ne 0) { throw 'OFL notice download failed' }
Copy-Item docs/phase0/skills-probe/Dockerfile,docs/phase0/skills-probe/probe.py -Destination "$base/runner-probe"
Copy-Item docs/phase0/skills-probe/frame-probe.cjs -Destination $base
docker pull node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb
docker pull python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
docker build --network none --pull=false -t merge-kit-phase0-skills-probe:local "$base/runner-probe"
~~~

- Actual PowerShell invocation from repo root after staging (no third-party code is committed):

~~~powershell
$base=(Resolve-Path '.phase0-artifacts/skills-hub').Path
$runner=(Resolve-Path 'upstream/deeptutor/deeptutor/services/sandbox/runner').Path
$out=Join-Path $base 'outputs'
docker run --rm --name merge-kit-phase0-skills-probe --network none --read-only --cap-drop ALL --security-opt no-new-privileges --pids-limit 256 --memory 1g --tmpfs /tmp:rw,noexec,nosuid,size=64m --mount "type=bind,source=$runner,target=/runner,readonly" --mount "type=bind,source=$base/am-reference,target=/skill,readonly" --mount "type=bind,source=$base/runner-probe/probe.py,target=/probe.py,readonly" --mount "type=bind,source=$out,target=/workspace/outputs" merge-kit-phase0-skills-probe:local python -B /probe.py
~~~

The harness starts the real server and invokes its HTTP `POST /exec` with argv, workdir /workspace/outputs, HOME and AM_HOME below outputs, AM_NO_UPDATE_CHECK=1, TMPDIR=/tmp, 30-second timeout and CPU cap, and a bounded output limit. The container has no external network, no host secrets/socket, read-only skill/runner source and read-only root. Only the scratch output directory and /tmp can be written. The harness checks routing, attempts an external connection to TEST-NET-1 (no route), and attempts to write /skill/probe-write (denied). The server is reachable solely through loopback inside the disposable container. This is not evidence of child/control-plane loopback isolation or full multi-owner production isolation.

Observed failures before the passing run: the default 512 MiB RLIMIT_AS allowed node --version but the CLI aborted (Failed to reserve virtual memory for CodeRange, exit -5). At 2048 and 4096 MiB without additional flags, undici WebAssembly allocation failed (exit 1). With Node's --disable-wasm-trap-handler (Node help confirms it uses inline bounds checks), 1024 MiB was insufficient/flaky: config succeeded in one attempt, another command aborted with heap/certificate initialization errors. The passing probe used 4096 MiB **virtual address space**, while cgroup physical memory stayed capped at 1 GiB, with Node's inline WebAssembly bounds checks. The adjustment was in the scratch request, not an upstream policy change.

Actual final runner output (trimmed JSON stderr/error fields were empty in each successful call):

~~~text
uid: 1000 root mount read-only: True
routing table: Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT
network probe denied: OSError [Errno 101] Network is unreachable
skill write denied: [Errno 30] Read-only file system: '/skill/probe-write'
runner: listening on 0.0.0.0:8900
runner /health: 200 ok
default 512 MiB / node --version {"stdout":"v22.23.5\n","exit_code":0,"timed_out":false,"error":""}
4096 MiB address-space cap / am config set update_check false: ✓ update_check = off; exit 0
am config set open off: ✓ open = off; exit 0
am config get update_check: off; exit 0
am config get open: off; exit 0
4096 MiB address-space cap / am render --no-open: ✓ /workspace/outputs/page.html
  sheet · blueprint · 2 panels · flow×1
  STE ✓ 0 warnings
OUTPUT /workspace/outputs/page.html 176920 bytes
docker run exit 0
~~~

The exact CLI render argv: `node --disable-wasm-trap-handler /skill/am.mjs render /workspace/outputs/draft.md --no-open -o /workspace/outputs/page.html`. The synthetic input contains title Offline skills smoke, lang en, a two-panel explanation and a Draft → Runner → Page flow diagram. Config commands also used the same CLI/Node flag. No browser launch, video, model, network, updater, or installation command was requested inside this run.

## Sandboxed frame test

The output HTML was rendered using locally installed Playwright and an available Chromium headless-shell executable (revision 1255; Chromium reported 159.0.8154.6). A trusted scratch harness created an offline browser context with service workers blocked and all route requests aborted; it loaded the real HTML through iframe srcdoc with sandbox="allow-scripts" only, Chromium sandbox enabled, and an additional CSP with default-src 'none', connect-src 'none', script-src 'unsafe-inline' (intersected with the HTML's own stricter script hashes), style-src 'unsafe-inline', img-src/font-src/media-src data:, form-action/base-uri/frame-src 'none'. The page's original CSP remains in place. The harness asserts visible title and the actual flowchart, opaque origin, blocked parent DOM access and rejected fetch to example.invalid.

~~~text
node .phase0-artifacts/skills-hub/frame-probe.cjs
{"chromium":"159.0.8154.6","title":"Offline skills smoke","svg":1,"sandbox":"allow-scripts","isolation":{"origin":"null","parentBlocked":true,"networkBlocked":true},"blockedRequests":0}
exit 0
~~~

No network request reached the route handler (CSP/opaque origin prevented the attempted fetch). Initial assertion counting all SVGs rather than the target flowchart saw 2; corrected the test selector to the accessible flowchart and asserted visibility. Local screenshot: `.phase0-artifacts/skills-hub/iframe-probe.png`. Raw logs, CLI copy, scratch harness, synthetic draft, HTML and screenshot remain in ignored `.phase0-artifacts/skills-hub/`; the authored test-only harness is also committed under `docs/phase0/skills-probe/`. No upstream skill source or generated HTML/font is distributed in this commit. The browser revision is not the pinned upstream E2E browser, and Reply/Copy postMessage integration has not been implemented or verified.

## G1 disposition

**Pass:** source/license retrieval for three starters, native skill store inventory, vendor-format/tool-name draft, 50 distinct real skill paths pinned, isolated offline CLI and restrictive frame smoke. **Open:** license decisions including book-study and missing bundled notices, stock production runner and owner-scoped isolation, once-per-skill permission and approved-network operation, artifact bridging, malicious-skill canaries, native usage and continuous skill chat acceptance, compatibility harness/model sessions, marketplace terms, all C9–C38 acceptance. The 50-skill cohort is metadata-only and not a 90% compatibility claim. The offline experiment is not the revised default network policy; the product must use container memory limits, not the scratch RLIMIT_AS workaround. The owner's explicit Phase 1 continuation authorizes non-gated implementation, not restricted installs or redistribution.
