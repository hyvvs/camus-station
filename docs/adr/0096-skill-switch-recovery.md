# 0096 · Concurrent skill updates and switch recovery

24 December 2026 · Private candidate · Work 4 · S5-01 and partial S5-02. Extends [reviewed GitHub updates](0095-reviewed-github-updates.md) and [collection recovery](0092-resuming-skill-collections.md).

## Competing updates

One private gateway owns the registry. Independent clients can reach the publisher confirmation at the same time. Keep network waits outside both the package and policy locks. Once the network reply arrives, check the session, ticket, authority and installation again under the existing writer locks, always registry before policy. Only one review of a given revision can stage an update. A second client must review again against the new list. It can then stage its own candidate. No automatic merge, overwrite or switch. Shared storage across multiple gateway writer processes remains unsupported.

## Permissions during review

For remote packages, bind even an ordinary GitHub review to the current and incoming source permissions, the active instruction grant where applicable and the workspace trust setting. Include each relevant withdrawal marker. Revoking and regranting access requires another review. An unrelated publisher's approval leaves this review intact. Use the existing withdrawal store to retire pending reviews after a publisher mismatch observed while checking an installed source, trusted pin or final remote confirmation.

A retained version is a local copy. Reopening its review or rolling back makes no network request. A fresh local review can still choose the original retained files after an outage or a change at the publisher. Verify the original, active and target receipts locally and check the target files before switching. No background publisher monitoring, new grant or transfer of permission to a new activation.

## Switch contract

The General inventory supplies an opaque `switchReview` for each alternative. Send it with the existing `switch` operation. It binds the owner, session, installation, active and target versions, registry and scope revisions, receipts and permission state. Clients holding an older inventory must refresh. Check it under the same locks as the write. A saved bookmark contains no such value. Resuming a comparison requires a current inventory and a new explicit click. Enable, disable and remove keep their existing request shapes.

The registry commits one record through atomic replacement. If replacement reports an I/O error, check the complete record including the fresh activation UUID. Only that exact record confirms success. Keep all versions in either case. Never retry a switch automatically. The new activation starts disabled. Existing grants and worker selections do not move with it.

## Lost replies and reloads

Until the browser receives a definite result, the submitting tab holds an expiring reference containing an opaque history key, intended version, attempt ID and time. The key is derived from the owner, skill and first receipt, so another installation of the same imported skill cannot match it. No permission, review signature, instructions, skill name or learner content travels in this record. On failure or reload, read the current inventory. Report the active version in the existing Skills status line. Leave any still-valid comparison available through **Resume update review**. Report state without claiming which client wrote it. With tab storage unavailable, the inventory and manual version review remain available.

## Verification

Run the source and import tests with network disabled. Exercise two signed-in test sessions, transfers, approval withdrawal and reapproval, a competing save, an unrelated permission change and faults immediately before and after the atomic replacement. The browser check drops a switch before submission and interrupts delivery after a successful write. Verify the actual active version on reload and count submissions. See [the handoff](../STATUS.md) for restored profiles and remaining limits.
