# Gateway Phase 1 foundation

`skill_chats.py` is the durable control-plane store for ordered, pinned
skill-chat bindings. It uses Python 3.11 standard library only. An authorized
caller can create a normal chat or a kept-active Hub chat, enumerate its own
workspace chats, attach up to three skills, pause/resume/end, reorder and
change the chat model. Each edit requires the current revision. Active
bindings are returned in priority order for a future runtime adapter.

Run on Windows PowerShell from the repository root:

```powershell
$env:PYTHONPATH = (Resolve-Path packages/contracts/python).Path + ';' + (Resolve-Path services/gateway).Path
python -B -m unittest discover -s services/gateway/tests -v
```

The JSON records are inspectable, versioned and written atomically; the
gateway metadata root is private, not mounted in the skill runner. The
user's notes, files and skill-created progress remain in the separately
authorized workspace content directory. This store assumes a single
gateway process and a trusted storage root, not shared multi-process writes.

The store is not an authentication or permission system. A future HTTP
adapter must derive owner/workspace from verified identity and authorize
membership, never trust raw caller-supplied IDs. Attachments must be resolved
against the canonical enabled registry, and every turn must revalidate
permissions and the pinned revision before loading instructions or executing
anything. No HTTP listener or upstream changes are introduced by this
increment. Upstream chat history, context compaction, model execution,
permission prompts, stateful starter workflows and the UI remain unverified;
these domain tests alone do not satisfy C22–C28.

`skill_sources.py` parses GitHub/skills.sh URLs and pasted ecosystem
installer commands into inert source references; it never starts a host
installer. A later fetcher must resolve refs (including ambiguous branch
paths) and verify immutable commit provenance before import.

`skill_archives.py` inspects ZIPs in memory, including actual decompressed
sizes and CRC checks, rejecting traversal, special files, ambiguous Windows
paths and collisions. It identifies skill, license and executable-candidate
files without executing or extracting them. The initial limits are 16 MiB
compressed, 64 MiB expanded, 4096 entries and 1 MiB per SKILL.md. These
limits and the private single-writer store are implementation choices, not
owner-approved scope reductions; large repositories need a bounded selected
package fetch path. Preview is not install, license clearance or a safety
verdict. Source resolution, actual install/enablement, permission enforcement,
marketplace search, folder input and runtime adapters remain outstanding.

`skill_registry.py` implements reviewed local ZIP install, immutable
owner-private content versions, workspace enablement, exact byte reads,
update and removal. Local content versions are SHA-256 digests, explicitly
not Git commits. ReviewedImport is an internal trust boundary and must not
be exposed as a public JSON request or inferred from archive metadata.
No real third-party install or license approval is included.

`skill_permissions.py` records a single consent envelope per skill version
and declared capabilities. Allow is durable within a chat; Always allow
applies throughout the workspace. Not now suppresses that chat's access.
Trust-all and trusted verified sources never grant host execution, secrets
or any capability outside the declared set; the contained runner still has
to enforce the actual policy. An expanded envelope or version needs a fresh
explicit grant unless the user's trust setting applies.

`skill_preferences.py` persists non-secret typed config, auto activation,
dismissal, workspace/subject rule references and defaults with revision
checks. The reviewed schema and rule references are internal adapter input.
No raw imported frontmatter can enable itself. A changed config version
requires an explicit migration instead of silently reinterpreting values.

`skill_turns.py` combines the owner-private enabled registry, reviewed
manifest resolver, parser, chat state, preferences and permission policy.
Suggestions do not load bodies. Selected approved guidance is read from
the exact version; disabled/removed/stale versions become visibly inactive.
This returns a selection plan, not a model response or execution receipt.
Rules remain references requiring runtime resolution. No runner or provider
is called, and the runtime must revalidate permission and pinned identity
before execution. The single-process metadata stores must not be shared
between gateway workers or mounted into skill containers.

Docker Compose test-only verification (from repo root; no upstream
services, no network, no provider keys):

```powershell
docker compose -f deploy/compose.contract-tests.yaml run --rm --no-deps contract-tests
```
