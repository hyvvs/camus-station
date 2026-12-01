# Incremental native runtime

This opt-in development image adds the original Memory, Notebook, Solve and Visualize wheels to the frozen core/server API. It is a deployment adapter, not replacement implementations. The current owner installation remains unchanged. Document/media/knowledge dependencies and the other 19 modules remain required S4 work; catalogue readiness does not establish full workflow parity.

From the repository in PowerShell, using the already present exact base image:

```powershell
docker tag sha256:0b711539b9195b9a24de636d7a7bd2e051fe59192d5006d7d660ccafbb7d5f40 camus-modules-input-core:0b711539b919
$nativeModuleContext = python -B deploy/prepare_tutor_modules_context.py
if ($LASTEXITCODE -ne 0) { throw 'Native module preparation failed' }
docker build --tag camus-native-modules-api:probe $nativeModuleContext
```

The recipe pins that base by digest. Preparation copies tracked native backend/CLI files, original LICENSE and official build metadata/script, plus first-party installation code, into a unique ignored context. It records source/build hashes and rejects changed external/native module dependencies. The build compares existing native source with the frozen base, builds official disjoint v1.7.4 wheels offline and installs only those four with no dependency resolution. It checks all external package versions remain identical and PyMuPDF stays absent. Runtime Env/Cmd/Entrypoint/User/WorkingDir stay unchanged: the pip offline setting is limited to the build, preserving native runtime installation behavior.

The exact accepted image and production/native suite evidence are in [the persistence review](../docs/qa/2026-12-01-native-persistence/REVIEW.md). To validate the isolated full native UI/profile, set the documented CONTINUOUS_FRONTEND_CHECKS, CONTINUOUS_NATIVE_CHECKS, CONTINUOUS_OWNER_ADMIN_CHECKS, DIRECT_WORKSPACE_UI_CHECKS, CONTEXT_RESOLUTION_CHECKS, SELECTED_CONTEXT_CHECKS and NATIVE_MODULE_CHECKS flags to 1 before running deploy/tests/check_combined_native_sso.py. STATE/WORK/EXPIRY flags add the existing broader checks. The restart overlay uses only fresh random-project volumes, with exact-label restart/cleanup checks; it never references an owner's volume.

After the outstanding installation prerequisites in ADR 0017, an operator may include compose.native-modules.yaml after the existing development/owner overlays and set CAMUS_NATIVE_MODULE_IMAGE to the exact tested immutable image ID. It replaces the existing API image; it does not create another app or settings authority. Its build field is cleared so a later generic compose build cannot silently substitute the limited core image under that tag. No automatic owner update is implemented by these files. Existing core and personal full profiles, native formats/permissions, source licenses/notices and all original source remain. Public redistribution remains a separate license/release gate.
