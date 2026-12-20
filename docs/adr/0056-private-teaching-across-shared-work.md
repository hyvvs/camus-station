# 0056 · Private teaching across shared work

21 December 2026 · Work 3C decision for the private integration branch. Extends [0055](0055-corrections-during-active-study.md).

## Scope

A learner can choose to share a lesson, message, drawing, project or recording. That action gives no permission to share a teaching record. Treat shared artifacts independently of the current role, path and personalization switch. Someone may reopen them in another context after the original author has opted out.

## Boundaries

- Classroom builds a shared snapshot from the original stage and prepared scenes. Project the copies before enumerating assets and project the final manifest again after the project service has attached resources. Apply the same rule to the offline HTML and slide deck inputs. Keep the existing script field selection. Check citations against the original native scene so a clean copy cannot change the evidence check.
- Partner history, full model replay and the previous-turn cache are distinct reads. Filter the structured data in each. Check the context containing group members and injected history, callback metadata and tool previews. Project the group frame before subscriber fanout and replay. Project both channel queues, including thread and mirrored activity delivery. Preserve the native attachment handles, sender and reply routing needed for delivery. Only the local Camus deployment wrapper installs these adapters.
- Reserve the teaching record keys and the complete shapes of the profile, access view, recommendation state and comparison window. Keep this contract aligned in `apps/shell/continuous/export-sources.mjs` and `services/native-engine/teaching_privacy.py`. Use copy-on-change and preserve array positions. Verify the pinned native entry points at build or test time. Future teaching record shapes need a matching projection and regression fixture on both sides.
- Leave the original lesson, source files, grades, session archives, attachments and learner-edited text alone. The projection is for Camus metadata. It cannot retract a delivery, inspect the meaning of prose someone writes or remove personal information deliberately put in a document. Backups are private recovery data and retain the original records.

## Returning to a session

React can leave a hidden engine mounted while suspending its subscriptions. On reveal, lock the settings view before painting, reconnect to the current session and keep the original version on any pending edit. Discard an old suggestion proof. Hide unfinished practice while checking the access window, re-reading the current native result and checking the window again. Restore the in-memory draft only on a matching fingerprint. A connection failure keeps it hidden and retryable. A correction invalidates the stale exercise. No scratch text goes to the server or local storage.

Count a recovery only when the latest independent attempt and assessment both follow every earlier attempt and assessment. A delayed or overlapping assessment can show mixed results without implying improvement. A hint recorded only in the attempt still counts as assistance. Recheck the reason on a proposal without re-keying previously dismissed results. Never infer that a method caused a grade from timing alone.

## Verification and limits

Use synthetic material and no external delivery. Test the actual review controls, the pinned native snapshot builder, a full stored model turn, live and late group subscribers, thread delivery and a cold restore of both engines. Confirm the original grade, rejected suggestion, correction history and project bytes survive. Confirm an unrelated result stays eligible. See the [execution notes](../execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md#private-teaching-across-shared-work--21-december-2026).

### Repeating the compatibility checks

- Use the existing offline development images and a private copy of Classroom with its reviewed packages built. Run `deploy/tests/check_export_compatibility.py <private-copy>` in the gateway test environment. It checks the source copies, runs each original export test with and without the Camus adapter and then runs the Tutor note and document cases.
- Use the Linux image pinned by `deploy/tests/check_native_rag_pipeline.py` with networking disabled, read-only root and writable temporary memory at `/tmp` and `/native-tests/data`. Compare the Python files in the suites below and the four native modules used by the adapter against the pinned checkout. Mount only the new adapter as `/native-tests/teaching_privacy.py` read-only. Run each pass in a fresh container. For the integrated pass import and call `teaching_privacy.install()` immediately before invoking `pytest.main` in the same interpreter.

```text
-q -rs -p no:cacheprovider --disable-warnings --tb=short
tests/services/partners tests/services/partner_groups tests/partners
tests/api/test_partner_groups_router.py tests/api/test_partners_router.py
tests/api/test_partners_channel_schema.py tests/multi_user/test_partner_access.py
tests/services/memory/test_partner_snapshot_records.py tests/services/memory/test_partner_archive_snapshot.py
```

- The base image skips the Matrix SDK case. Run `deploy/tests/check_optional_providers.py <verified-cache> --complete --profile matrix` and repeat in a fresh container with the adapter installed before pytest. Use its seven verified local wheels and loopback fixture. The test exercises retries. It does not contact a live room or exercise encrypted delivery.

This adds no observation store, background inference, dependency or ordinary-chat enrollment. Live channels, real collaborators, installed devices and long-term learning behavior require separate evidence.
