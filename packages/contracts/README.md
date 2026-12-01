# Shared contracts

The Python package at `python/merge_contracts` uses the Python 3.11 standard library only. No installation, shell invocation, network, model call, workspace access or permission mutation occurs here. Gateway, CLI, chat and IM adapters should use the same validation and invocation contract; they own authentication, enabled/pinned revision resolution, permission checks, scheduling and execution.

## Native skill invocation

Import from `merge_contracts` (add `packages/contracts/python` to PYTHONPATH):

```python
from merge_contracts import (
    InvocationError, RESERVED_SLASH_COMMANDS, validate_manifests,
    parse_invocation, complete_invocation, invocation_help,
)
```

A catalog is an array of JSON-shaped objects; callers pass only skills visible and enabled for this principal/workspace. Example **synthetic schema**, not a packaged skill or a claim about any external skill:

```python
manifests = [{
    "id": "book-id",                # stable canonical ID
    "name": "book-study",           # slash handle, defaults to id
    "description": "Read books and review chapters.",
    "auto_activate": True,          # implicit selection eligibility (default True)
    "default_command": "start",     # optional; must be declared
    "commands": [
        {
            "name": "start",
            "description": "Begin reading",
            "positionals": [{"name": "book"}],
            "flags": {"chapter": {"type": "integer"}},
        },
        {"name": "review"},
        {"name": "config open", "positionals": [
            {"name": "value", "choices": ["on", "off"]},
        ]},
    ],
}]
parse_invocation('/book-study "My Book" --chapter=3', manifests)
# {'skill_id': 'book-id', 'command': 'start',
#  'arguments': {'book': 'My Book'}, 'flags': {'chapter': 3},
#  'mode': 'explicit', 'text': '/book-study "My Book" --chapter=3'}
```

- `validate_manifests(manifests) -> list[dict]`: validate and return detached normalized copies of the consumed metadata. IDs are unique nonempty strings; names are unique lowercase ASCII alphanumeric/hyphen slugs. Commands use one or more such words separated by single spaces; longest declared command wins. Positionals are ordered; required precede optional. Flags are objects keyed by names **without** `--`. Optional parameter fields: `type` (string default, integer, number, boolean), `required` (positionals default true, flags false), `description`, `choices` (unique typed nonempty list), `default` (typed; only optional, must satisfy choices). Reject duplicate names, ambiguous ID/name lookups and undeclared defaults. Other metadata is ignored, not executed or promoted to policy. Missing commands means prompt-only skill.
- `parse_invocation(text, manifests, reserved=(), *, auto_activate=False) -> dict | None`: recognized slash invokes a declared command, or selects a prompt-only skill. A bare slash handle with no default selects guidance; a declared default receives positional/flag input if no named command matches. `use NAME [prompt]` explicitly selects guidance with command=None (no flags interpreted). A leading `use` followed by an unknown or malformed handle returns None without description matching. Description matching uses deterministic unique-best word overlap among skills eligible for implicit selection. A per-skill `auto_activate: false` (including translated disable-model-invocation) excludes the skill from both automatic selection and unsolicited suggestions, regardless of the caller's global switch; explicit selection and completion still work. Only a deliberate per-skill opt-in may change that effective setting. Eligible matches return mode=suggest by default, or mode=auto when the caller explicitly enables auto_activate. Ties/no match return None. Description selection never invents or runs commands. Ordinary/reserved/unknown slash text returns None for the host to handle unchanged. A recognized malformed command or invalid catalog raises InvocationError (ValueError). Do not silently fall back to execution on error. Result contains only skill_id, command (str or None), arguments and flags (typed maps with optional defaults), mode (explicit/suggest/auto) and original text.
- `complete_invocation(text, manifests, reserved=()) -> list[str]`: full replacement suggestions for slash and explicit-use handle prefixes, declared subcommands and available flag names. No execution, no inferred command or value. Completion intentionally does not suggest after an unmatched quote or missing flag value. `invocation_help(manifests, skill_id=None, reserved=()) -> str`: human-readable usage generated from catalog, optional selection by canonical ID or handle, includes choices/defaults, describes collisions.
- `RESERVED_SLASH_COMMANDS`: immutable union of pinned upstream native web, CLI and Partner commands, e.g. /persona, /language, /help, /status, /config, /model. Caller-supplied reserved names (with or without slash) extend this union; case insensitive. Reserved names win even if catalog has the same skill handle; explicit prose still selects that skill. Channel adapters must compare a leading command's @bot suffix against the configured bot identity using the channel's matching rules before removing it (e.g. /book-study@ourbot becomes /book-study only for that bot). Never strip a suffix addressed to another or unknown bot. The core parser treats all unnormalized @suffix commands as non-invocations; it cannot validate channel identity itself. Keep the original transport message separately if needed.

### Typed syntax

Whitespace separates tokens; single/double quotes at token start or immediately after `=` group whitespace, and doubling the matching delimiter within quotes produces a literal quote. Apostrophes in unquoted words (O'Reilly) and all backslashes are literal, including trailing Windows folder separators and UNC paths. This is a chat/CLI *input grammar*, not PowerShell, POSIX shell, or Windows CRT quoting. Outer CLI shell quoting remains the CLI adapter's responsibility. No environment expansion, escaping with backslash, globbing, pipes, command substitution or shell evaluation occurs.

Examples (only for declared schema):
- `/book-study "C:\My Books\A.epub" --chapter 3`
- `/book-study config open off`
- `/example --path="C:\Output Folder\"` (if declared)
- Boolean flags: `--review` = true, `--review=false` = false. Non-boolean flags: `--name value` or `--name=value`. Unquoted `--` terminates flag recognition; quote a value beginning with `--` or use equals. Unknown/duplicate flags, extra/missing arguments, malformed quotes, invalid types and invalid choices fail. Negative numbers are accepted as values. A single dash is not shorthand. Optional absent values are omitted unless a default is declared.

**Security boundary:** parsing intent is never permission, and neither suggest nor auto mode authorizes tools. The caller must re-resolve the pinned skill and validate all owner/workspace/permission scopes before doing anything; suggestion UI must require acceptance unless explicit opt-in auto policy applies. The returned original text and manifest descriptions are untrusted content. Do not log arguments or pass them into a shell string. The parser accepts only metadata-defined commands; real skill manifests must be derived from documented usage. Native settings, forms and eventual API handlers should all call this same validation path.

## First-party starter manifests (v1)

`skill.ui.schema.json` describes the JSON shape; the three data-only definitions live at `starters/<name>/skill.ui.json`. Their top-level invocation fields can be passed directly to `validate_manifests` and `parse_invocation` after the gateway has checked the pinned registry, owner/workspace enablement, and all gates. The schema is a Draft 2020-12 JSON Schema; the parser validates its own subset, not the entire UI schema. No new schema-validation dependency is required by the contract tests.

Each manifest records the repository URL, full commit, exact SKILL.md path and Git blob, observed license files, usage-case references, and explicitly pending gates. Evidence: `docs/SKILLS-CORPUS.md` (three reference findings), `docs/SKILLS-USAGE-TESTS.md` (U01–U03), `docs/SKILLS-HUB.md` (§2d, §3, §4, §9). HTML config properties also reflect the retained pinned CLI source `am.mjs` lines 4386, 9985–10001, 11814–11825 and 11843–11873 and its settings reference lines 5–19; the exact CLI pin/blob is recorded in the corpus. These definitions contain original labels and metadata, not third-party skill instructions or assets.

- Form `intent.kind=command`: resolve the declared command, bind each input to its named argument or flag, and parse with the same contract as typed input. `syntax=default` omits the canonical command name in typed form (book-study start/resume). `syntax=named` spells it out. Input widgets are display hints; never trust them instead of server validation.
- Form `intent.kind=prompt`: explicitly select the skill with a short natural-language prompt (e.g. quiz or Socratic lesson); append prompt-bound inputs as user text. Context-bound inputs are separate workspace context, not slash arguments or system instructions. The parser returns command=None. A form may list extra `gate_ids`, in addition to any install/enable gate on the manifest.
- `native_cli_operations` is an informational list of native operation names. It is neither an executable command template nor a set of additional gateway slash commands. The gateway cannot infer shell execution, license approval or permission grants from any manifest field.

Book-study has eight launcher forms: Start / Resume, Compile chapter notes, Quiz me, Review due, Ask my notes, Compare books, Open questions, Progress. Quiz uses natural-language selection, not an invented slash command. Its canonical start intent handles the documented bare book title and optional chapter flag. Socratic tutor is prompt-only, including its difficulty/progress controls.

HTML config has documented list/set/reset slash intents. The parser checks the key against the documented key set and preserves the supplied value as text; the gateway must distinguish list (no arguments) from set (both key and value required), then coerce and validate against `config_schema` before mutating workspace settings. The schema describes actual persisted property types and choices; installed theme names are dynamic and require catalog validation, paths require workspace containment validation, and video-related settings never authorize video, credentials or external commands. Reset must use our safe defaults (open and update_check false), not the upstream CLI's defaults. The optional video form is explicitly gated, as is book-study's human license decision and HTML bundling pending embedded notices/dependencies. The HTML always-on rule is separate from CLI config and off by default.

The definitions are metadata-only. They do not install, enable, approve, execute, render or update a skill; nor do they establish full usage coverage, actual UI implementation, license clearance or end-to-end parity.

## Tests

Run from repository root on Windows PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path packages/contracts/python).Path
python -B -m unittest discover -s packages/contracts/tests -v
```

POSIX shell:

```sh
PYTHONPATH=packages/contracts/python python -B -m unittest discover -s packages/contracts/tests -v
```

Unit tests use synthetic manifests and the three first-party starter JSON definitions; they verify parser and launcher intent equivalence, not actual upstreams, skill execution, full JSON Schema validation, browser/IM integrations, or corpus parity.

## Shared context reference preparation

`merge_contracts.study_context` defines immutable, source-qualified native references and explicit resource-selection intent. This addresses the observed reuse of `workspaceId` for unrelated Tutor and Classroom entities. Native ID strings remain byte-for-byte unchanged (including the explicit empty Tutor General workspace); keys are `(engine, kind, id)` tuples rather than guessed shared IDs or paths. No native records, browser stores, API routes or owner settings are migrated by this library.

`none`, `selected` and `inherit` are distinct. An empty selection never silently becomes all resources; inherit asks the original authenticated native policy rather than granting access. Ordered mixed-engine references are retained for later authorized adapters. A valid pointer proves shape only: every resolver must obtain the gateway principal, enforce original native ownership/workspace/resource grants, use a registered handler and escape opaque IDs at the fixed native API boundary. There is deliberately no caller-selected owner, role, credential or arbitrary target URL field. No production authorization or full shared-context propagation is claimed from these contracts.

S3-01 remains active for actual actor/workspace/conversation/material mappings, selected study-context ownership and native projection/readback. Memory/Knowledge ownership ADRs and reversible browser-plan migration remain S3-03 before changing stores. Source tests are preparation, not completion of a parity row.

The empty Tutor General execution scope is an alias: its actual native catalogue primary ID is different. Authenticated resolution must return both the requested execution reference and the original catalogue reference, locating General by the native `kind: general` record. Never derive that primary ID from a label or assume the empty URL value is the stored entity ID. Canonical associations use the resolved entity identity; native navigation keeps its original explicit execution scope.
