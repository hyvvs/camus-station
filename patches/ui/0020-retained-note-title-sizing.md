# Retained CoWriter title visibility

UI-COH-01, 2026-12-10. Actual Home/Back acceptance e531877629 finds the original page-title textarea at zero height after returning, while the saved body and title value remain. Its layout effect can measure while the retained native Activity tree is hidden. CSS minimum height cannot recover multi-line wrapping reliably.

One exact-source SHA/expression guard in native-branding.json substitutes the original six-line title sizing effect with a first-party useVisibleTextareaSize hook. It skips hidden/zero-width fields, observes the original field width, refits on reveal/resize/fonts and cleans up callbacks. It does not remount the editor, change stored title/body/drafts, replace controls or alter native saving/navigation. No dependency or upstream source edit.

The production saved-workbench profile exercises actual shared Home/Back with the same frame and original visible field, title wrapping at narrow sizes, reload and exact data readback; the saved-Notebook regression remains required on the exact image. Raw diagnostics stay private; final evidence and recovery/installation are recorded in [UI-COH-01](../../docs/execution/UI-COH-01.md#saved-cowriter-partners-and-memory-coherence-verified--2026-12-10). Suitable upstream proposal: skip hidden title measurement and refit on visibility/width changes; Camus keeps its adapter separately.
