# Shared Settings field ownership and acceptance

This is the working S3-02/S4-02 map. The original APIs/stores remain authorities for native-only fields. A common sidebar alone is not canonical configuration; no field family is complete without actual read/write/readback/conflict/restart evidence.

| Field family | Scope and authority | Projection/edit path | Preservation and pending acceptance |
|---|---|---|---|
| Appearance, semantic palettes, material/blur/background/editor colors | Gateway owner preference, ADR0009 | Original shared appearance component/API on every surface | Existing revisions, custom themes, local copied assets and native code options retained; full feature/visual acceptance remains |
| Official ChatGPT accounts and API/local/OpenRouter connections | Gateway encrypted owner vault | Existing Connections save/reconnect/model preview/apply/restore | Credentials stay private; native engines receive opaque owner/engine handles; preserve current owner/model/authorization |
| Common text learning default | Gateway reviewed owner preference; native effective settings read back | Existing scoped preview/apply/restore with native revisions | Sets only selected defaults; retains task pins, unusual provider options, locks and all unrelated profiles. Native manual changes remain visible rather than silently overwritten |
| Tutor provider/catalog services | Original runtime catalog; operator/owner permissions remain native | Original supported settings APIs, within the common Settings frame | Chat/task/embedding/search/TTS/STT/image/video, connection/provider references, wire format, headers, regional endpoints, capabilities, context windows, model limits and unknown fields remain. Complete canonical typed writes/import/drift reconciliation still required |
| Tutor task-specific models | Original task catalog and per-task overrides | Original Task models page/API | Reference/custom modes and every task-specific selection retained. Readback follows native service readiness; no collapse into the ordinary Chat model |
| Classroom provider and capability-role forest | Original deployment YAML + owner PostgreSQL overrides | Original revisioned model-config API/common Settings controls | Every root and child slot, server defaults, inheritance, null/disabled values, operator locks, key permissions, fallbacks and config-only roles retained. Canonical cross-capability writes/rollback remain |
| Effective model/service readiness | Original Tutor settings-readiness/v2 and Classroom effective slot view, overlaid with current canonical connection authorization | New read-only gateway projection; existing purpose-led settings routes own changes | Configuration is distinct from inference. Missing/disabled optional capability is not a failed chat. No account renewal/model request or setting write. Partial engine/permission failure remains an explicit unknown, never empty success |
| General language/output language/layout/fonts/learning display | Original native settings/browser stores, common presentation | Native drafts/Apply remain; common appearance owns only its designated fields | Lossless language and scope mapping/canonical preference writes still required; no silent browser/native format migration |
| Knowledge/embedding/parsers/attachments/materials | Original native stores and grants, ADR0020 | Original config/processing APIs, shared reference index to be completed | Preserve parser choices, backends, credentials, indexes, OCR/Office/page/table behavior and source provenance. A module-ready badge does not prove configured indexing |
| Voice/media/search/web/network/tool/channel services | Original native config/validators and external provider rules | Existing original pages under shared navigation | Keep all endpoint/options/credentials/roles, browser speech fallback, sandbox/SSRF/locks. Shared provider routing and real configured service acceptance remain |
| Skills/agents/permissions | Canonical gateway installations/permissions; original dispatch adapters | One registry and lossless original pickers/installers in S5 | Existing inventory is read integration preparation. Complete canonical write reconciliation, version/permission/usage acceptance remains; do not introduce separate independent skill inventories |
| Workspace/memory/mastery/plans/calendar/history | Original respective native stores/grants, gateway context metadata | Original APIs; explicit reversible Home-plan import separately gated in ADR0020 | No unsupported timestamps, silent truncation, duplicate writes or format conversion. Durable event/idempotency and all three journeys remain |
| Operator/system/runtime/restart settings | Original deployment/operator authority | Explicit operator actions; native locks/advanced controls | Read-only owner projections cannot authorize a deployment change. Retain all original CLI/web/API/deployment choices |

## Required shared behavior

Use one visible Settings category/search registry with all original destinations. Keep original drafts, save/discard guards, scopes and keyboard focus. Inspect the effective native response before claiming a setting is applied. Model lists are not inference. Every writable canonical adapter needs a field mapping, preview where existing choices change, native revision checks, unknown-field/credential preservation, readback and image/data-safe rollback. Do not repair drift automatically.

Configuration rows are owner-bound, exclude credentials/endpoints/diagnostic bodies and retain each engine's own authorization checks. Classroom children remain independently usable when a parent is off; unassigned browser ASR remains browser speech, while explicit disabled ASR stays off. A reconnect requirement is projected only onto managed model choices that actually use that saved account; independent native choices are retained.

Current exact-image personal runtime25/25 is installed and backed up (NATIVE-RUNTIME-INSTALL.md). It does not imply all external services or original engine modes have been configured or verified. All118 requirements/32 tasks/all three equal journeys remain mandatory.


## Scoped default safety increment — 2026-12-03

[SETTINGS-SYNC-01](SETTINGS-SYNC-01.md) records explicit Chat/Classroom targets, fresh native routing/default verification, generated-profile option preservation and review-history conflict/restore handling. These learning-default writes preserve all other services and role overrides. They do not close the full canonical service/role/lifecycle map above; the unrevisioned Tutor final-check/POST window and redacted secret-only edits remain explicit limitations.

## Assignment scope and learning controls · 2026-12-12

[SETTINGS-ROUTING-02](SETTINGS-ROUTING-02.md) covers the common editor on Connections & models. The assignment, its resolved value and actual provider performance are three separate facts. Retain the native advanced control alongside each assignment.

| Field | Authority and scope | Save, inheritance and recovery |
|---|---|---|
| Chat, embeddings, speech, transcription, images, video | The active profile and model in each distinct native service catalog | Select the saved pair in that service only. Preserve the other profiles, credentials and options. A missing provider requires configuration. |
| Web search | Native search service | Select the service profile. No invented model ID. |
| Background tasks | Native task service and the ten task kinds returned by the engine | Follow the conversation, reference a Chat pair or choose a separate task model. Each task can also follow the global task choice. Returning to global removes only that override. |
| Classroom | Native provider catalog and role forest, including all 21 roles | Show the resolved provider separately from the assignment. Respect operator locks and configuration-only roles. Clear an override to follow the parent or deployment default. Explicit Off differs from clearing. Retain transport, window and fallback on applicable model changes. Warn when model-specific thinking resets. |
| Provider credentials | Per-owner vault, with native providers under their original authorities | A blank key field on the same connection keeps the key. An endpoint or provider-kind change requires an explicit replacement or removal. Never populate the editor with the previous secret. |

### Provider changes · 2026-12-18

A shared model change takes effect for new requests. A Partner turn that has borrowed a client finishes on that client. Cache eviction, reset and cancellation release resources when the last user has finished. Explicit Partner and task choices still win. A disconnect or rejected credential follows the existing authorization checks. [Concurrent browser and native checks](SETTINGS-ROUTING-02.md#live-text-and-active-requests--18-december-2026) cover both engines.

Provider edits share the assignment lease. A stale change, deleted provider, removed managed model or upload interrupted by an endpoint revision requires a new review. Extra models configured only in the native editor remain available. Existing task and Classroom pins take priority over inherited settings. A Partner retains its explicit primary and optional backup through a default switch. No new channel listener or automatic backup is added. Reverting the first Chat default checks for later saved profiles, extended options and task or Partner references before clearing the generated profile. See [runtime evidence and limits](SETTINGS-ROUTING-02.md#provider-changes-and-recovery--18-december-2026).

For Reading quiz assignments, the native editor can supersede an earlier shared review or undo. Both stale operations return a conflict and retain the new choice. Simultaneous shared saves allow one writer and require the other to review the latest assignment. See [conflicts and remaining direct-write scope](SETTINGS-ROUTING-02.md#editor-conflicts-and-job-recovery--18-december-2026).

### Shared changes at commit · 2026-12-18

Chat checks both the reviewed redacted catalog and an opaque revision covering its credentials under the native service lock on saves and reversals. The screen must refresh its choices after a conflict. Removing a generated default also rechecks visible Partner references and pending model drafts. Classroom retains revision checks on its own assignments. Never replay a refused write. Keep credentials inside the original store. A generated connection can be removed on undo only after the native service verifies its managed credential. Existing media and search jobs retain their selected service. New jobs resolve the saved selection. See [conflicts and in-flight work](SETTINGS-ROUTING-02.md#credential-changes-and-active-services--18-december-2026).

**Knowledge and embedding selection.** The default applies to new indexes. A published index uses its stored provider, model and embedding signature. A credential edit alone preserves that binding. Keep the previous index available if a replacement fails. Retry explicitly after fixing access. When the bound endpoint changes, restore its original identity or rebuild using the chosen provider. Never send the query to a fallback provider to work around an incompatible vector space. See [verified indexing and retrieval](SETTINGS-ROUTING-02.md#embedding-changes-and-provider-coverage--18-december-2026).

**Settings during active media.** An in-progress job finishes with its original selection. A confirmed change applies to new requests. A stale editor must refresh its review. Keep the same request pending until the server confirms the revision. In the continuous shell, a local Settings request still waiting after 250 ms with media active may briefly reconnect the calendar subscription on HTTP/1.1. Preserve board updates, reminder listeners and the latest calendar revision. Never resubmit the write or media to free a connection. See [concurrent media and saves](SETTINGS-ROUTING-02.md#native-deployment-and-simultaneous-saves--18-december-2026).

**Unavailable model catalogue.** Loading the provider’s model list is part of the shared Classroom check. A failed preflight leaves both defaults as they were. Check the endpoint, connection and model access in Connections & models. Retry the current review if still valid. Refresh it after edits or expiry. The isolated [deployment checks](SETTINGS-ROUTING-02.md#fresh-deployments-and-recovery) confirm both the rejection and subsequent application, restart and Undo.

### Optional providers · 18 December 2026

| Scope | Existing owner and fields | How to verify |
| --- | --- | --- |
| Matrix | Partner channel schema, enabled state, homeserver, masked token, user and device IDs, room policy, allowed senders, media limit, encryption, delivery and sync controls | The private worker receives only its Partner's configuration. Keep startup opt-in. Clear a failed connection by correcting the Partner settings and restarting the channel. Encrypted rooms require their own dependencies. |
| GraphRAG | Knowledge base provider binding, query mode, configured completion model and selected embedding signature | Test structured completion, reject a dimension mismatch on append, then reopen and verify the previous sources. |
| LightRAG | Knowledge base binding, base model, extraction, keyword, query and vision roles, runtime limits, accepted embedding selection | Choose a base model in Knowledge. Cancel a lookup, reopen the same version and confirm the same selection and sources. |

[Private build and checks](SETTINGS-ROUTING-02.md#private-optional-providers--18-december-2026) retain the ordinary API as the default. No parallel settings store is introduced.

### Learning controls reserved for implementation

The following scopes implement the design contract of [Library and personal teacher](LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md). They remain planned. Model assignments confer no consent to send learning data.

| Control and surface | Authority and effective value | Enforcement and recovery |
|---|---|---|
| Learner profile in Settings → Learning | Owner and workspace. Global Off overrides all local choices. Track permission to use prior observations separately from permission to write new ones. Simple Off disables both. | Confirm clearing separately. Pausing preserves evidence. Re-read consent and revision before model calls, writes, delayed jobs and retries in both engines. |
| Personalization in Chat and Classroom | Conversation or lesson override inherits global limits. Show the effective state. Retain materials and selected skills when disabled. | A local Off blocks both reads and new observations for that scope. Corrections invalidate both engines’ cached context. Recheck on resume and handoff. |
| General and subject preferences, evidence and pending suggestions | Existing educational memory and its audit history. Preserve explicit corrections above inferred advice, source, time, scope and status. | Review, correct, reject or forget from the profile. A stale revision must prompt fresh review. Rejected observations cannot be reintroduced by an old job. |
| Materials, provider access and privacy | Actor, workspace, selected source versions, ranges, source mode, destination permissions and enabled tools | Display what each destination can use. Revalidate at execution. A missing grant or unavailable capability must never widen source scope, route data silently to another provider or alter saved defaults. |
