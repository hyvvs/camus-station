# 0062 · One installation decision for personal instruction skills

21 December 2026 · Private Work 4 candidate. Extends [the workspace inventory](0061-learning-events-and-skill-inventory.md#skills-inventory).

## Installation

In General, open Skills and select Add skill. Write a short handle, a description and the instructions. Choose Chat, Classroom or both. Each destination is opt-in. The review shows where a new copy is needed, where the instructions already match, the version and the absence of new tool permissions. Editing a field discards that review. The original advanced management pages remain available. A workspace-specific collection never silently becomes a personal install.

The gateway accepts text only. It adds no executable files, dependencies or permission grants. It checks the current owner session, origin and CSRF proof, limits the request size, and derives the version from the normalized handle, description and instruction body. Handles use the personal `my-` prefix. A changed native title also changes the version. The review binds that version, the requested destinations, their current identities, the session and the private decision revision. Both endpoints read live native inventory. A different existing record with that handle or an unavailable requested service blocks installation.

Use each engine's original creation route. Chat receives an account skill and Classroom receives a single generated SKILL.md. The gateway checks both copies again before saving the decision. It stores a reference to each native identity and version in existing private skill preference rules. Instruction text stays with the engines. No format upgrade, automatic import or background enrollment is involved.

## Recovery and edits

A network failure can leave one native copy saved. Keep it. The learner can review again to reuse matching text and finish the other destination. Never delete or overwrite a copy to simulate a transaction across two stores. A stale revision cannot replace a newer decision. The write lock is local to the gateway process. Separate native editors can change their records at any time.

The list combines only verified copies with matching versions and saved identities. A native edit, deletion, replacement ID, unavailable version check or workspace override keeps the surviving individual entries visible. A workspace restriction on Chat remains visible even when Classroom is available. If private preferences are unreadable, native listings remain accessible and new version decisions fail closed. Existing native tools continue to own their original records.

## Selection

Both continuous pickers ask the gateway to resolve the current native ID and layer before adding a selection. Chat checks workspace restrictions and the turn resource catalogue, including assigned overrides. Classroom checks the configured owner inventory. A changed linked version requires a fresh decision for that selection. Confirmation is scoped to the current session, workspace, ID, revision and edit. Selecting the edit leaves the original shared version unchanged. The picker preserves the original callbacks, multi-select, keyboard controls and draft. Deselection works immediately. A picker context change cancels a pending check.

On installation, invalidate both native lists and notify other open tabs with a refresh signal. No instruction text travels in the notification. The default configuration retains its existing Classroom feature flags. The additional workbench build flag is for private verification. When enabled, the launcher uses the current Camus palette and glass controls. Reserve the shared header and dock in the workbench height. Preserve native keyboard sizing and fullscreen playback.

## Remaining scope

A selection check proves the choice at that moment. It does not reserve a copy for later execution. S5-01 remains active for reviewed packages, existing grants, pause and removal, and revalidation when starting or resuming work. A personal instruction version does not attest scripts, attached assets or runner capabilities. Keep those permissions separate. The remaining Hub lifecycle, contained runner, ordered starters and corpus tests follow in S5-02 through S5-05. No public release decision is implied.
