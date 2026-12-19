# 0033 · Interrupted lessons, other clients and Memory

19 December 2026 · Private Step 3A candidate. Extends [0032](0032-guided-course-source-permissions.md). S3-01 remains open.

## Recover a job within its original permission

Keep the native run, stage, checkpoints and worker lease. After the start request returns the accepted run ID, retry only the status and finished-document reads on a temporary transport failure or HTTP 502, 503 or 504. Recheck the permission before each attempt. Stop after six delays, at the original 110-second deadline or upon cancellation, whichever comes first. Never repeat the course creation request. A lost admission response can still leave a draft. Tell the learner to check Classroom.

A replacement worker reclaims a stale lease and presents the original run ID and ticket. An active grant still requires the same source, recipient, model and account. A missing or expired grant pauses the job and leaves completed scenes in place. The former worker cannot commit after takeover. User cancellation is different from losing a generating worker. Do not recover a withdrawn permission.

For Chat, refuse a queued passage when the worker lacks Camus admission or execution services. A configured worker rechecks its lease and session before dispatch and between native writes. If it loses ownership or cannot link its answer, it must not announce success. Preserve messages already written. Each carries its own source marker, including a question saved before an interrupted reply. The two message writes are independent.

## Other clients

Use the same checked Classroom build for all workers. The server checks the request and queries the saved course before ordinary chat, session creation, follow-up messages and tool access. It checks the owner's roster, scene IDs and generation record. An edited roster or a browser sending only a stage ID cannot turn that course into an unrestricted session. For an incompatible client, direct the learner to the Guide or Reader in Camus. The current client continues through the reviewed discussion endpoint. These checks cover identifiable courses and the specified routes. They cannot identify unlabelled text someone pastes into an unrelated chat.

Use the original owner checks, routes and tools for ordinary work. Pin each modified build input by hash and verify the source used by the private build. Keep the two upstream checkouts unchanged. No new storage schema or dependencies.

## Memory

Install the same read-only projection in the packaged snapshot module and the API. No dependence on an API process having imported the reader first. Direct functions, background dispatch, title probes and full snapshots must agree on identity and timestamps. Do not read message bodies to compute stamps.

- Exclude marked turns even after disconnect. Skip unreadable metadata and chats containing only hidden messages. Legacy databases without the marker column retain their ordinary behavior.
- Keep ordinary messages in a mixed conversation and use the neutral label Chat in Memory. Leave the actual title and transcript intact. The original conversation still opens with all its messages.
- Check native snapshot refresh, the saved state and the input to consolidation. These checks do not purge or rewrite past summaries, existing learner data, other material types or exports. Do not promise retrospective erasure.
