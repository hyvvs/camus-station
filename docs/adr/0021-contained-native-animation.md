# ADR 0021: Contain generated native animation execution

Status: implemented for isolated local validation under existing untrusted-code
requirements. Owner activation remains pending the recorded acceptance and
browser-preservation/install work. No new native source patch, dependency,
account scope, data format or migration is introduced.

The original MathAnimatorPipeline remains responsible for analysis, generation,
geometry/vision review, repairs, retry history and workspace publication. A
first-party, explicitly enabled deployment adapter replaces only render/probe
execution in Camus's API process; standalone upstream use is unchanged. The
ordinary no-worker profile does not import optional Manim modules or install
hooks. An unavailable worker never falls back to executing code in the API.

A dedicated executor uses the already approved native package/toolchain image.
It is non-root, has a read-only root, no capabilities, no-new-privileges, bounded
memory/CPU/processes/time/tmpfs, no app/account/host mounts, no Docker socket and
no published port. Its only network is private to the API. Bind its listener
before an additive Linux seccomp filter forbids new sockets, ptrace, process
memory syscalls and io_uring setup. The Docker default filter stays in force.
Fail closed for root, unknown ABI, unexpected pre-existing threads or filter
installation failure. The [kernel documentation](https://kernel.org/doc/html/latest/userspace-api/seccomp_filter.html)
describes filter inheritance across fork/exec. Only x86-64 is exercised locally;
arm64 has explicit syscall numbers but requires actual platform acceptance.

Each container boot accepts one operation. Native progress and bounded output
chunks return on the existing connection. Terminal success/error, disconnect,
cancel and hard timeout end that container lifetime; Docker kills detached
children and resets tmpfs. The [Docker restart policy](https://docs.docker.com/engine/containers/start-containers-automatically/)
requires a monitored start, so readiness waits ten seconds. A new boot nonce is
required before reuse; it is freshness metadata, not public authentication.
The API serializes operations; the supported API deployment remains one worker
process. Startup latency and concurrent/long-work UX still require refinement.
Tmpfs lifecycle isolation does not claim secure physical erasure or no host swap.

The admitted native workspace is frozen by the original pipeline. Bounded
regular materials include dot-prefixed learning files, prior outputs and safe
internal symbolic links, flattened into regular worker files. Private app state,
conventional credential stores and external/private-target links are excluded.
Directory FDs/no-follow traversal constrain both ordinary and resolved inputs;
ancestor inode tracking terminates link cycles. No account tree is mounted.
Physical references are translated only for execution; main and image-block
original source bytes are restored before native publication. Returned files
are restricted to native source/artifacts/meta directories and published through
directory FDs/atomic leaf replacement. Native result helpers retain URLs/scopes.
Current bounds: 32 MiB/1024 material files, 10000 scanned entries, 1 MiB source,
128 MiB returned outputs, 1800 seconds operation; native per-process/probe limits
also remain. These bounds are explicit errors, never silent truncation.

[Production 54edf684fc and exact evidence](../qa/2026-12-02-contained-animation/REVIEW.md)
verify the bounded pipeline before/after restart plus hostile scene/cancel and
material/source fidelity checks. All original configured capabilities, resource
profiles/modes and complete product acceptance remain required. No original
requirement is dropped or accepted by this ADR. Complete Skills containment
remains S5-03; this worker serves the original built-in animation engine.

A separate tiny MIT Manim/Pillow compatibility backport fixes a discovered image
scene failure without changing versions; see patches/manim/0001-pillow13-cairo-image.md.
Original notices and all prior local-only/public-distribution gates remain.
