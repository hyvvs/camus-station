# 0024: Retain group discussions and native Memory confirmations in Camus

First-party guarded build adapters only; original engine trees remain pinned.

- Activity reactivation previously set initial loading again and unmounted the live group composer. Keep same-group content mounted during refresh; retain initial/different-group loading. Transient errors retain the draft with the existing alert. Authoritative denials/deletions clear the view. Original group-client errors retain their message and gain in-memory HTTP status; requests, scopes, IDs and API schemas stay unchanged.
- Name the existing quote-dismiss control without changing its callback. Reuse the visible-width textarea fitter for resize/Activity restoration, retaining native wording, auto-sizing and the 176px cap. Other existing callers retain their uncapped default.
- Use the original PickerShell contract for Memory Reset confirmation/error acknowledgement in Camus surfaces. Retain the exact destructive warning, selected-document/seen-state reset request, cancellation and clear/reload callbacks. The first-party hook resolves Cancel on unmount/Activity hiding and rejects concurrent opens. No persisted draft/job format is introduced.
- Expose native provider-trace errors as alerts. Preserve original retry/fallback and run statuses; finished with model errors does not establish AI-quality success.

Final transformed native line counts are 38 for the group page, three for its composer, 22 for MemoryRunPanel and two for the group API client. Each remains below the roughly 50-line behavior boundary. First-party CSS is scoped; existing controls/options remain. No dependency or native/public release changes.

Record baselines, original-handler/refresh/denial tests and final production/recovery/install evidence in docs/execution/UI-COH-01.md. Until those checks pass, these are candidates. No whole UI, all channel delivery, AI quality, API-restart durability or full parity acceptance is inferred.
