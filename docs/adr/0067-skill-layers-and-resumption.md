# 0067 · Check the selected skill and current study permissions together

21 December 2026 · Work 4, S5-01. Extends [Classroom admission](0066-classroom-skill-admission.md). Private desktop builds only.

## Which copy runs

The Chat editor can show a built-in even when an administrator assigned a different skill under the same name. The Skills library now uses the same native resource catalog as the composer. It resolves workspace, account, assigned, then built-in copies in that order. The current workspace registration still determines availability. A missing or null allowlist inherits the available catalog. An empty workspace allowlist permits no skills. An empty **conversation** selection inherits the workspace limit. Choosing a skill can only narrow it.

The gateway first proves the original workspace and account. A native selection must match the effective layer exactly. For mutable native instructions outside the shared personal format, a private authenticated check returns a fingerprint of the runtime copy in that account and workspace. The draft carries only the existing ID, layer and version fields. The fingerprint includes the full native instruction file, including its header. The gateway never serves the file path or instructions from this check. Personal copies retain their canonical version and confirmation rules. Built-in choices retain their provenance.

At submission, resolve again after the native parent and workspace decisions. A client without a picker can still start a turn under the current permissions. A legacy choice with no fingerprint cannot approve a changed saved mutable copy. Each inherited turn records its actual visible set, so granting more skills while queued cannot silently expand that job. A new turn can inherit the new set. Explicit choices remain independent of changes to unrelated or shadowed copies. The native editor, user grants and skill storage stay authoritative.

## Chat resumption

- For requests outside the HTTP middleware, enter the resolved native workspace for selection and worker execution. A mismatched live workspace stops the turn. A detached ordinary worker missing its original decision cannot assume a new inherited selection. Reopen the conversation and submit through normal admission.
- Compare the native learning-account policy before and after preparation. Keep only a digest in the live job. Check the current policy on skill reads, before dispatch and when an input wait ends. Check the material assignment again on resume. Independently compare the stored workspace, skill selection and versions, kept skill, reading context and passage binding. Unrelated preference edits can proceed.
- Keep the existing private kept-skill check and revalidate it on resume, including transitions from no active binding. A passage still runs through the separate restricted generation path, which strips skills and tools and preserves the previous conversation preferences. If learning access changes during generation, the next check refuses the answer before it enters the transcript. A passage-bound job does not switch back to ordinary chat when disconnected.
- The native learning-account policy limits capabilities, teaching persona and reading access. Optional learner guidance has its own consent and correction checks on participating paths. Nothing here enrolls ordinary Chat, explicit skill commands or Partner messages in private profile sharing. The learning policy digest compares current values. It cannot detect a change reversed between two checks with identical values and no native revision.

## Classroom and delivery

The desktop Classroom worker rebuilds the relevant course IDs from the owner session and original message log on takeover. A course or element reference joins the check when its message is consumed. Earlier references remain relevant after compaction. A queued follow-up cannot change a previous turn's permitted courses. At the existing skill checks, including agent construction, context preparation, provider dispatch and either side of tool execution, check for a restricted saved passage or a failed course lookup. Stop ordinary generation in either case. The dedicated passage and native project teaching paths keep their original handling. An already completed tool action cannot be undone by a subsequent refusal.

Mattermost redelivery uses the original post ID. A thread root, conversation ID, mail folder UID or recurring schedule ID is insufficient. The native Partner queue holds in-memory objects. A queued object retains its captured decision through dispatch and fallback, even without an external identifier. If a provider creates a new object after process loss without a reliable identifier, there is no safe correspondence to an earlier delivery. Do not equate messages by text, sender or timestamp. Durable multi-host replay still needs shared receipt storage.

## Evidence and boundaries

See [STATUS](../STATUS.md) for private reproduction commands and outcomes. Native grants and workspace catalogs use temporary stores. The synthetic model fixture supplies only offline provider selection and scripted responses. Course withdrawal and outage races use the original Classroom runner with a controlled course lookup. The restored desktop exercises the real catalog and private selection route. No external channels, physical device pair, production upgrade, dependency, persistent schema or upstream checkout change. These decisions cover native instructions. They do not authorize package code, plugin hooks or network access.
