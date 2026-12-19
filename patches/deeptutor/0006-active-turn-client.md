# Keep a running agent turn on its original client

The Chat engine shares a two-entry SDK client pool. Applying a model setting clears the pool. Evicting a client or resetting it while a Partner turn was using it closed the HTTP connection mid-request. A retry then failed with “Cannot send a request, as the client has been closed.” The separate provider pool already has a lease but the agent loop uses a different pool.

The owner approved a cumulative runtime patch budget of about 75 lines for this fix on 18 December 2026. Runtime additions total 40 lines including indentation of the original constructor. Ignoring whitespace, 32 additions and 3 removals bring the prior 34-line runtime ledger to 69 changed lines. The older 18 test lines and UI ledger remain separate. This patch changes two files in v1.7.4 and adds no dependency, persistent state, retry or fallback rule.

Acquire under the existing reentrant pool lock before constructing the agent loop. Keep the client through tool calls, streaming and retries. Settings resets still drop cache entries immediately. Defer the physical close only for borrowed clients, then schedule it on the owning event loop when the last turn exits on success, error or cancellation. The lock is released before any await. The provider gateway continues to enforce disconnects and revoked credentials.

## Reproduction and verification

- The isolated provider suite held a Partner turn and Classroom grade at the same provider, changed both defaults, then released the replies. Before the fix the Partner failed and the grade succeeded. After the fix both replies arrived exactly once on their original connection. The following Partner stayed pinned and grading followed the new default.
- Run `deploy/tests/check_native_turn_clients.py` against the pinned API. It covers shared clients, cancellation, reset, eviction, an exception and shutdown without a network or mounted data.
- The focused original client, Partner, group, settings, channel and service suites gave 1,292 passes and one skip before and after the patch. The packaged and personal browser tests use the same source changes.
- A generic upstream candidate. No contribution was sent. Roll back by restoring the prior API image and its matching package base, then reverting this patch. Keep the current volumes and account data.
