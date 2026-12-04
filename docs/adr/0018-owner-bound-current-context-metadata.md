# ADR 0018: Owner-bound current-reference metadata

Status: accepted for the bounded metadata layer; frontend projection and complete study context remain S3-01 work.

## Decision

The gateway owns the current-reference pointer for each authenticated gateway subject. Reuse its existing owner-bound encrypted record store under a separate study-context kind; do not copy conversations, materials, provider settings, learner memory or native records. Existing database/encryption formats and key derivation remain unchanged. No owner record is migrated or created by deploying source alone.

A pointer contains the original requested native reference/execution scope and the original resolved native entity identity. General's empty Tutor URL scope is preserved separately from its actual catalogue primary ID. Engine/kind/ID qualify every pointer; unrelated Tutor workspaces and Classroom projects must not be identified by equal bare IDs or route parameter names.

Every selection is resolved through the registered fixed native handler under the verified native owner and explicit workspace. Session/origin/CSRF checks and post-resolution revocation checks remain. Cached metadata never grants access; reading a saved pointer resolves it again against the original native permission boundary. Do not silently reinterpret native account/entity changes, missing workspaces, denied resources or newer metadata schemas as General or all materials.

Selections use record revisions for compare-and-swap. A stale writer gets a conflict and cannot overwrite a later choice. Native account rebinding requires explicit review; no automatic identity or data migration. Preserve opaque same-version top-level metadata and refuse to downgrade newer schemas. Public responses expose reference metadata and revision, never native actor IDs, tokens, paths, preference bodies or transcripts.

## Scope and compatibility

The first handlers cover Tutor workspace/conversation pointers. The metadata API is opt-in and authority-only; standalone/default-off behavior remains. Gateway restart and another authenticated browser can read the stored pointer, after native verification. The frontend's current native routing/draft behavior is not replaced until projection and recovery acceptance pass. An absent pointer means no shared selection, not implicit authority to use General. Per-tab URLs and request scopes remain explicit: account-wide last-used metadata may seed a new view, but must not redirect existing tabs or change a running turn's captured native context.

Bounded frontend projection now seeds only entries without an explicit scope. The native Chat dock can resume the saved conversation; explicit new-chat actions retain their original meaning. Native route/session events select verified pointers after navigation. Per-tab scope and draft remain native and unchanged by another tab's metadata refresh. Selection requests serialize/coalesce, use the actual revision and never automatically replay failed writes. An explicit retry reads the current record before making one new attempt. Real production navigation and concurrent-conflict evidence is recorded in the shared-context review; complete composed context and other native handlers remain below.

Classroom/material handlers, composed subject/course/material/goal context, live frontend projection, native field ownership and broader grant/isolation remain required. Native learning stores retain authority. Memory/Knowledge ownership ADRs and reversible browser-plan migration still precede changes to those stores. No whole parity row, owner-data migration, installed owner update, visual/G2 acceptance, merge or release follows from this increment.

## Validation and rollback

Unit checks cover revision conflicts, wrong scope, actor/entity drift, expiry/revocation during proof, record encryption, restart, owner isolation, private response fields and unknown/newer metadata. Real native production acceptance must pass before a green checkpoint. Revert the first-party endpoints/controller to remove this layer; no native record or format needs rollback. Existing selected metadata stays encrypted and untouched. Owner browser-origin data preservation remains an installation prerequisite.
