# Create the configured TeX directory during a Manim geometry dry-run

Pinned DeepTutor v1.7.4. One added runtime source line in deeptutor/agents/math_animator/layout_probe.py; existing geometry tests unchanged. Conservative behavior ledger becomes **52 changed lines including 18 existing regression-test lines; runtime source is 34**, still approximately 50. Skin remains 145. This is a small correctness patch, not a broader native rewrite.

Enabling the original Manim dependency exposes a real previously skipped decimal-number scene failure. Manim dry-run skips ordinary media directory setup, but DecimalNumber creates MathTex. The existing helper cannot create media/Tex before its media parent exists, so the advisory probe returns None and loses its original layout review. Create Manim's configured tex_dir recursively before loading the scene; respect user configuration and keep the original private temporary working directory. Do not change global defaults, disable review, alter original tests or increase timeouts.

[Exact before/after evidence](../../docs/qa/2026-12-02-native-manim-probe/REVIEW.md): full original before suite 13,758 pass / one fail / 127 skips, direct missing-directory traceback, unchanged focused original tests 4 pass. Rebuilt expanded runtime and full after-suite follow separately. No owner deployment/default/connection change.

Upstream candidate: generic dry-run initialization fix, no Camus coupling or additional dependency. No upstream message/contribution sent. Rollback: revert this one added mkdir line; retain the before/after evidence. Generated Python containment remains required for both render and probe execution before owner activation.

Completed after-repeat: optional API e0f613df, full original suite 13,759 pass / 127 skips / zero failures, plus 31 subtests; actual installed geometry probe and production d224ab3b73 pass. See [full bounded evidence](../../docs/qa/2026-12-02-native-final-engines/REVIEW.md). Owner activation and generated-code containment remain separate.
