# 0007 · Source-bound turns and suggestion isolation

Camus can now attach a reviewed passage to one saved conversation. The normal agent prepares workspace instructions, tools and memory before provider dispatch. A provider adapter alone would be too late. The automatic composer hint also has a separate model request using previous messages.

## Scope

Against the integrated v1.7.4 tree at `fdf0cd082`, this change adds two lines to request preparation, two to execution and replaces one line in the hint reader. Five additions and one deletion bring the recorded behavior ledger from 69 to 75 changed lines. No change to skill storage, schemas, provider defaults, UI source or dependencies.

- When the conversation carries an opaque `camus_passage` preference, call the deployment admission adapter before automatic routing. Missing adapter support fails the restricted request.
- Let the optional deployment executor take that scoped turn inside the normal cancellation, error and cleanup lifecycle. Unbound requests continue through the existing pipeline.
- Skip transcript-based hint generation for the same marker. The transcript stays in the normal store and the existing user preference remains untouched.

The first-party adapter lives in `services/native-engine/source_chat.py`. The bridge runs in the authenticated single-owner deployment. A packaged image must include all three matched files. The reviewed native presentation manifest preserves the original two Camus string substitutions. The remaining source, memory and model checks live outside the pinned engine tree.

## Verification and maintenance

Run the turn runtime, subscription, title, WebSocket and Chat hint tests with a new temporary `DEEPTUTOR_HOME`. Check the native branding manifest, both desktop recipes and the scoped composer acceptance in [Work 3A](../../docs/execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#source-bound-chat-and-saved-lessons--19-december-2026). Verify a second question after reload, an empty automatic suggestion, intact saved messages and explicit disconnection. To roll back a trial, disconnect any attached passages before switching to an older version that does not understand the marker. Never erase sessions to clear a binding.

A general purpose pre-routing policy, scoped execution interface and per-conversation suggestion opt-out could be proposed upstream. The private Camus marker and broker are deployment-specific.
