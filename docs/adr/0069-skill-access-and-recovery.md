# 0069 · Permission decisions, draft selections and reminder recovery

22 December 2026 · Work 4, S5-01 and the personal instruction portion of S5-02. Extends [the previous decision](0068-agent-and-scheduled-skill-permissions.md). Applied to the private continuous desktop candidate.

## Who can grant access

Skills and Settings → Agents & tools → Skill permissions use the same permission store in General. The conversation menu reviews a binding in that chat. A blocked chat handoff has a way back to those decisions. The kept Chat assistant and its reminders are the current package consumers. A review names the scope and version, exposes the full digest, explains the requested capabilities and shows the separate outcome for scheduled work. A personal instruction cannot grant a capability. Native editor permissions and independent copies retain their own limits.

Only a server-verified capability manifest can enter this list. Verify the Socratic starter and notice against the existing independent Git blob pins. It needs no privileged tools. An archive review alone cannot confer trust. Privileged tests substitute a synthetic manifest at that boundary. The product still needs the actual requesting identity in any future delegated request and an admission path for additional independently reviewed packages. Never derive that identity or grant from generated content.

A change requires the authenticated session, the authority origin, CSRF, an exact request shape and a fresh review digest. Include the installation instance, active and workspace revisions, version, capabilities, current policy, conversation revision and bindings. Compare under the same process locks used for writes. Rotate the review marker on every decision. Treat stale views, including a change followed by rollback, as a reason to refresh. Never retry a grant automatically.

- **Allow** remembers this chat. **Not now** blocks it until the learner reconsiders. Neither creates permission for a privileged scheduled job.
- **Always allow** applies to that reviewed version and capability set in General, including unattended runs. **Trust all skills** covers reviewed packages, including future versions. Both require confirmation. Ask once is the default.
- A workspace block wins over trust and chat grants. Remove or replace it in workspace controls. Revoking removes grants for that envelope. Restoring access leaves the old job receipts invalid. Pausing and ending a binding remain available.

## Native reminders

Write a local Chat firing ID into the existing metadata on both messages in the same SQLite transaction. On restart, revalidate the session and skills, then check for the committed pair before invoking the model or tools. A partial pair is left intact and raises a review error. Check again in the write transaction. Recovery does not repeat the optional desktop notification. Legacy messages have no new identifier and stay unchanged.

A Partner can stream inside the callback. Use an exclusive digest-only claim before calling it and a completion marker on success. A replay after success can settle the schedule directly. A claim without completion records an uncertain delivery and tells the learner to check the original channel. This trades an automatic retry for avoiding a potential duplicate, including interruptions before the first send. Acknowledgement from an external recipient remains outside this guarantee. The supported deployment has one local scheduler and gateway. Independent hosts, transport IDs, external actions already sent and manual deletion of all occurrence evidence remain separate constraints.

## Personal skills in the Hub

A local Markdown draft accepts UTF-8 text with an optional restricted name and description header. The form clears destinations, asks before replacing unsaved text, and retains the review and create-only installation procedure. Reject extra or malformed metadata. Export re-reads one personal native copy and compares both the saved identity pin and displayed version before returning only the handle, description and instructions. No grants, transcripts or attachments travel in the file.

Use in Chat and Use in Classroom carry a short-lived proposal in this tab. The learner explicitly adds it to the native draft. Check the original engine, General scope, identity, layer and exact personal version again. Keep the existing selection, original draft and native submission path. No automatic message, hidden global selection, persistent link or token in the URL. Classroom needs the optional workbench and native agent runtime.

See [STATUS](../STATUS.md) for reproduction. Hub source discovery, external and archive installation, source trust management, full launcher forms, save-chat review and output workflows have separate acceptance criteria. No change to the executable runner boundary, upstream storage schemas, installer or distribution approvals.
