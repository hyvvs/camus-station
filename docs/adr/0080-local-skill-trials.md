# 0080 · One local trial of a reviewed skill

22 December 2026 · Owner approved implementation and testing on the development host only · Work 4, S5-01 with partial S5-02 and S5-03. Extends [0079](0079-worker-pauses-and-workspace-history.md).

## What the learner controls

In the development candidate, open **Skills → Package → Package contents and origin → Review installed files**. A local trial appears only for eligible installed packages. The version must be enabled in General. Review the archive identity, file digest, origin, notices and warnings. Review of the license and these automatic checks does not establish that the author or script is safe.

1. Enter text, choose one private text result, or both. The script can repeat any input. Leave out sensitive information. A saved link, whole conversation, file path, folder or collection cannot serve as input.
2. **Review input** shows the actual text and pinned version. **Edit input** discards this approval. **Run once** is a separate confirmation. Trust settings and earlier runs never substitute for this click.
3. **Cancel trial** discards the ticket and asks the runner to stop. Closing the review or losing the connection during execution also cancels the request. A retry requires a fresh review.
4. Camus displays only plain text. **Save private reply** explicitly creates a new entry in the existing encrypted private library. No automatic save, shared publication, model call, overwrite or conversation change. **New trial** clears the form. Already viewed text and copies remain under the learner's control.

The ordinary install flow continues to inventory scripts as inactive. Imported instructions, both native pickers, scheduled jobs, Partners and channels cannot trigger this execution path. The standard gateway and packaged desktop never register it.

## Execution contract

Use one selected package with a reviewed `SKILL.md`, exactly one `run.py` or `run.mjs` beside it and optional reviewed notices. Keep the existing installation receipt, permissive license review and immutable version checks. Program text must be nonempty UTF-8 up to 128 KiB. No additional program assets, installation hooks, dependency setup, selectable executable, shell invocation or automatic startup.

The module reads the global string `text` and optional string `saved` (Python `None` or JavaScript `null` when absent). It writes its result to standard output. Each selected text and the combined output are individually limited to 128 KiB of UTF-8. A minimal Python fixture is `print(text)`. A JavaScript equivalent is `console.log(text)`. Output markup remains literal. Standard error, Docker diagnostics and interpreter traces are never included in the trial reply.

The opted-in single-process gateway requires a loopback peer, a local authority, the configured personal owner, a current same-origin session and CSRF verification. The server holds up to eight short-lived tickets in memory for 120 seconds from review. No trial token in a URL or browser storage. A run consumes its approval once. Only a complete, current result permits one explicit save. Restart discards pending tickets. There is no replay queue.

Recheck the owner, session, installation, active version, enablement revision, permission review, operation pause epochs, input revision and digest before sending input, during execution and before publishing or saving. Verify the package bytes at review, launch, handoff after container inspection, publication and save. Check the execution pause on every trial, the workspace read pause for selected results and the write pause when saving. Failure or withdrawal discards the ticket. Polling limits the delay before stopping an active worker. Data already handed to it cannot be recalled.

## Local isolation

Only the host adapter can contact the local Docker engine. A single runner uses fixed CLI argument arrays, a local pipe or Unix socket and a stripped environment. It never gives the program a Docker socket, host mounts, user folders, credentials, the gateway environment or a provider connection. Only the selected script and exact input strings go over standard input after container inspection. The immutable Linux amd64 images must already be present. Pulling is disabled.

- `python@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1` runs isolated Python. A Landlock execution rule must be installed before the script is read.
- `node@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb` runs Node with the permission model and native addons disabled. The bootstrap checks permission restrictions before reading input.

Each container has a read-only root, no network, no host IPC or PID namespace, no added privileges, no capabilities, a non-root identity, no Docker log driver, one CPU, 128 MiB memory without additional swap and 32 processes. A host deadline and a container timeout bound program execution to ten seconds. Container setup and teardown are separate. The host checks settings before use, caps the output stream and discards unsuccessful output. Auto-removal is backed by targeted cleanup of that invocation only. Failure to confirm removal disables further runs on the runner instance.

The development host and Docker daemon remain trusted. Container restrictions and interpreter checks are defense in depth. They carry no independent certification for hostile programs. This decision covers local tests using synthetic packages only. No third-party code or interpreter binaries are redistributed. Additional runtimes, network access, package bundling, owner installation, production or public distribution require separate review.

## Reproduce with synthetic state

Use the repository's existing gateway Python environment and installed shell and browser dependencies. Keep temporary state in the private development work area on G: and preserve the disk reserve. On Windows run the following from the repository. The opt-in variable controls the extra container tests only.

```powershell
$env:PYTHONPATH = 'deploy/desktop;packages/contracts/python;services/gateway;services/gateway/tests;deploy/tests'
$env:CAMUS_TEST_LOCAL_SKILL_CONTAINERS = '1'
.venv-deeptutor/Scripts/python.exe -B deploy/tests/check_local_skill_trials.py
.venv-deeptutor/Scripts/python.exe -B deploy/tests/check_local_skill_ui.py
```

The UI check uses the installed headless browser (or `CAMUS_HEADLESS_BROWSER`), a bundled Skills component, a temporary authenticated gateway and a stdio fixture bridge. Browser traffic stays inside the test. The browser checks the review and save flow at 320, 390 and 1440 pixels using the pinned JavaScript interpreter. Inspect `.phase0-artifacts/trial98-*.png` for component captures. The Python suite also exercises a reviewed Python package, a running worker losing permission, restart, duplicate submission, expiry, replacement, rollback, output limits, abort and cleanup.

For an isolated development gateway with its own synthetic configuration and private state directory, the opt-in factory is `local_skill_trials:create_local_app` under `deploy/desktop`. Use the usual required gateway configuration, a loopback authority, `GATEWAY_LOCAL_WORKSPACE=1`, `CAMUS_CONTINUOUS_FRONTEND=1`, one worker, no proxy headers and a loopback-only listener. The host command is `python -m uvicorn local_skill_trials:create_local_app --factory --host 127.0.0.1 --port 18090 --workers 1 --no-proxy-headers`. Keep Docker outside the app containers. Stop this separate process to disable the adapter. Use the normal gateway for ordinary deployments. No data migration is needed.

## Native account permissions

Queued and waiting study turns previously compared learning policies, workspace assignments and selected skills while leaving four native tool grants out of that comparison. In the private Chat adapter, include the effective set of optional built-in tools, named MCP tools, installed CLI apps and the execution override in the existing account policy digest. No tool invocation is needed to check the grant. Keep admin handling and built-in inheritance unchanged. Missing MCP or CLI lists already deny access. Sorting the grants avoids rejecting a reordered but equivalent list.

A changed grant invalidates the old decision at the next check, including a model handoff, learner reply, nested skill read or schedule resumption. It cannot revoke an operation that already finished. The learner can reopen the conversation for a fresh decision. Existing non-admin schedules pinned before this comparison was added may need review and rescheduling because the old receipt cannot establish which permissions applied. Keep their jobs and history intact. No automatic receipt rewrite, schema migration or permission expansion.

The offline rehearsal uses synthetic tool names. It verifies detection at the native account boundaries. It does not execute external MCP tools, installed apps or arbitrary commands. Per-tool dispatch in every worker, platform and transport remains separate evidence.

## Other Step 4 checks

For named workspace originals and verified publications, opening a file rechecks the visible conversation after reading the bytes. Downloading or copying a page from the preview reopens the original, checking the current workspace, publication and content again. Denial clears the preview and suppresses export. No new storage or sharing permission. Previously viewed or downloaded content cannot be withdrawn retrospectively.

The offline Partner suite exercises actual Telegram, Slack and Mattermost inbound adapters. It checks cross-channel answer and card refusal and verifies that the remaining discovered native transports cannot reuse an existing private writer. Successful refusal does not establish a positive integration or grant those transports new permissions. Live services and independent devices remain separate checks.
