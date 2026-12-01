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

## Original Calendar development profile

The separate Calendar profile adds the original wheel over the exact six-module image. Its complete reviewed closure is croniter 6.0.0, python-dateutil 2.9.0.post0 and pytz 2026.6; existing six 1.17.0 stays unchanged. All are universal wheels with permissive notices retained under docs/licenses/native-calendar. No document parser or PyMuPDF is added. Preparation verifies wheel/source/build hashes; installation is offline, rejects external version drift and requires `pip check` to pass. Original LICENSE and THIRD_PARTY_NOTICES are retained in the image. Runtime environment, command, entrypoint, working directory and user remain identical to the base.

```powershell
$calendarWheels = '.phase0-artifacts/calendar-wheels'
python -m pip download --only-binary=:all: --no-deps --require-hashes -r deploy/requirements.tutor-calendar.lock --dest $calendarWheels
docker tag sha256:37e2ce3478e1426937df7c471e0675f524d38d3852cdcd97f3f3f7d21a72df8b camus-calendar-input-api:37e2ce3478e1
$calendarContext = python -B deploy/prepare_calendar_context.py $calendarWheels
if ($LASTEXITCODE -ne 0) { throw 'Calendar preparation failed' }
docker build --tag camus-native-calendar-api:probe $calendarContext
```

Add CALENDAR_MODULE_CHECKS=1 to the full isolated NATIVE_MODULE_CHECKS/continuity flags above to select/freeze this fixed test image before startup. [Exact image and evidence](../docs/qa/2026-12-01-native-calendar/REVIEW.md). This remains opt-in and is not installed on the owner stack. Scheduled skill/partner delivery and the rest of the 25 modules still need their own readiness/permissions/real-execution acceptance.

## Original backend tests in isolation

Download the exact development-only tools with `python -m pip download --only-binary=:all: --no-deps --require-hashes -r deploy/requirements.native-tests.lock --dest .phase0-artifacts/native-test-wheels`, prepare with `python -B deploy/prepare_native_test_context.py .phase0-artifacts/native-test-wheels`, then build that printed context as camus-native-calendar-tests:probe. The recipe pins the accepted Calendar base and does not change the runtime application image. Only original tracked tests/config/licenses are copied; no host backend source, .env, private configuration, credentials or learner data is mounted. Tests import the original image's backend.

Run the original eight-file Calendar/Cron selection with a read-only, offline, non-root container, two CPUs/2 GiB/256 process limits, no capabilities/no-new-privileges, and fresh tmpfs at /tmp, /app/data and /native-tests/data (uid/gid 1000). Use `python -B -m pytest -q -p no:cacheprovider --basetemp=/tmp/calendar-pytest --import-mode=importlib` followed by tests/services/test_calendar.py, test_calendar_series_drag.py, test_calendar_ics.py, tests/api/test_calendar.py, tests/multi_user/test_calendar.py and the three tests/services/cron/test_cron_{repository,service,tool}.py files. The tmpfs at /native-tests/data is necessary for original auth initialization during collection; it is disposable, not owner state.

```powershell
docker run --rm --network none --read-only --memory 2g --cpus 2 --pids-limit 256 --cap-drop ALL --security-opt no-new-privileges:true --tmpfs /tmp:uid=1000,gid=1000,mode=1777 --tmpfs /app/data:uid=1000,gid=1000,mode=0700 --tmpfs /native-tests/data:uid=1000,gid=1000,mode=0700 -e HOME=/tmp/test-home camus-native-calendar-tests:probe python -B -m pytest -q -p no:cacheprovider --basetemp=/tmp/calendar-pytest --import-mode=importlib tests/services/test_calendar.py tests/services/test_calendar_series_drag.py tests/services/test_calendar_ics.py tests/api/test_calendar.py tests/multi_user/test_calendar.py tests/services/cron/test_cron_repository.py tests/services/cron/test_cron_service.py tests/services/cron/test_cron_tool.py
```

Current result is **90 passed / 2 failed**, exit 1: the two original Partner executor tests correctly require the absent Partners module. They remain visible and assigned to S4-01/S4-03/S8-03, not filtered, skipped or promoted. The complete native backend baseline remains open. Test-only pytest/pytest-asyncio/pluggy/iniconfig pins and notices do not enter the application runtime.
