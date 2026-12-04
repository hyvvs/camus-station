# Original Manim dry-run TeX directory regression

2026-12-02. Newly installed Manim makes nine original conditional tests run. On the exact 25-module candidate 3b409c04, the unchanged complete default backend suite gives **13,758 pass / one fail / 127 original skips / zero collection errors**, plus 31 passing subtests, 354.41 seconds. All 13 original Video Lesson isolation tests pass separately. The failing original test is test_value_tracker_scene_does_not_break_the_probe.

A direct original child-process diagnostic proves FileNotFoundError for media/Tex. Manim dry-run omits normal media initialization, while DecimalNumber creates TeX objects; the TeX helper tries to create its child before the parent exists. This is a real native failure newly exposed by enabling its renderer, not a test to skip or a timeout to increase.

One line creates the configured TeX cache directory recursively before loading the scene. The original four layout-probe tests then pass unchanged in an offline/read-only/non-root container (4.99 seconds). No test, native timeout, collision review, schema, output placement, auth/config default or geometry logic is changed. The subprocess keeps its original temporary work directory. Existing full-suite output and direct before/after outputs are retained verbatim and hash-bound in manifest.json.

[Patch rationale/budget/rollback](../../../patches/deeptutor/0005-manim-dry-run-tex-directory.md). Full-suite repetition and rebuilt actual runtime/production acceptance remain required before the expanded profile is accepted. Owner images, data, connections and defaults are unchanged. Generated render/probe code still needs the required contained secret-free worker before owner activation.

Completed after-repeat: optional API e0f613df, full original suite 13,759 pass / 127 skips / zero failures, plus 31 subtests; actual installed geometry probe and production d224ab3b73 pass. See [full bounded evidence](../2026-12-02-native-final-engines/REVIEW.md). Owner activation and generated-code containment remain separate.
