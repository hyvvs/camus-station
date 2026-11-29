"""Pure native skill invocation contracts. No I/O or execution."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Any, Iterable

__all__ = [
    "InvocationError", "RESERVED_SLASH_COMMANDS", "validate_manifests",
    "parse_invocation", "complete_invocation", "invocation_help",
]

# Union of the pinned DeepTutor web, CLI and Partner command vocabularies.
# Additional surface-specific commands can be supplied by the caller.
RESERVED_SLASH_COMMANDS = frozenset({
    "persona", "language", "help", "new", "clear", "branch", "stop",
    "sessions", "resume", "delete", "status", "model", "history", "tool",
    "link", "quit", "session", "regenerate", "retry", "cap", "kb",
    "notebook", "show", "refs", "config",
})
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_TYPES = {"string", "integer", "number", "boolean"}
_STOP = frozenset(
    "a an the and or of to in on at for with by from is are be as it "
    "this that these those my me you your i we our can could would should "
    "please want need help make create using use about into how what when "
    "which where then task skill skills agent user users workflow".split()
)


class InvocationError(ValueError):
    """Invalid manifest or recognized invocation; never a permission grant."""


@dataclass(frozen=True)
class _Token:
    value: str
    quoted: bool = False


def _tokens(text: str) -> list[_Token]:
    """Tokenize our own syntax, preserving every backslash literally.

    Quote at a token's start or immediately after '='. Double the delimiter
    inside a quoted segment to express a literal quote. No shell expansion.
    """
    result = []
    chars: list[str] = []
    started = False
    quoted = False
    quote = None
    i = 0
    while i < len(text):
        c = text[i]
        if c == "\0":
            raise InvocationError("NUL is not allowed in an invocation.")
        if quote:
            if c == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    chars.append(c)
                    i += 2
                    continue
                quote = None
            else:
                chars.append(c)
        elif c.isspace():
            if started:
                result.append(_Token("".join(chars), quoted))
                chars, started, quoted = [], False, False
        elif c in ("'", '"') and (not started or chars and chars[-1] == "="):
            if not started:
                quoted = True
            started, quote = True, c
        else:
            chars.append(c)
            started = True
        i += 1
    if quote:
        raise InvocationError("Unclosed quoted argument.")
    if started:
        result.append(_Token("".join(chars), quoted))
    return result


def _name(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise InvocationError(f"{field} must be a lowercase hyphenated name.")
    return value


def _string(value: Any, field: str, *, nonempty: bool = False) -> str:
    if not isinstance(value, str) or (nonempty and not value.strip()):
        raise InvocationError(f"{field} must be a string" + (" with content." if nonempty else "."))
    return value


def _bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise InvocationError(f"{field} must be a boolean.")
    return value


def _mapping(value: Any, field: str) -> dict:
    if not isinstance(value, dict):
        raise InvocationError(f"{field} must be an object.")
    return value


def _list(value: Any, field: str) -> list:
    if not isinstance(value, list):
        raise InvocationError(f"{field} must be an array.")
    return value


def _valid_value(value: Any, kind: str) -> bool:
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "integer":
        return type(value) is int
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _parameter(spec: Any, name: str, *, positional: bool) -> dict:
    spec = _mapping(spec, "Parameter")
    kind = spec.get("type", "string")
    if not isinstance(kind, str) or kind not in _TYPES:
        raise InvocationError("Parameter type must be string, integer, number or boolean.")
    required = _bool(spec.get("required", positional), "required")
    if "default" in spec and required:
        raise InvocationError("A required parameter cannot have a default.")
    p = {
        "name": name, "type": kind, "required": required,
        "description": _string(spec.get("description", ""), "description"),
    }
    if "choices" in spec:
        choices = _list(spec["choices"], "choices")
        if not choices or not all(_valid_value(v, kind) for v in choices):
            raise InvocationError("Choices must be nonempty and match the parameter type.")
        if len(set(choices)) != len(choices):
            raise InvocationError("Parameter choices must be unique.")
        p["choices"] = list(choices)
    if "default" in spec:
        default = spec["default"]
        if not _valid_value(default, kind) or ("choices" in p and default not in p["choices"]):
            raise InvocationError("Default must match the parameter type and choices.")
        p["default"] = default
    return p


def validate_manifests(manifests: list[dict]) -> list[dict]:
    """Validate and return detached normalized command metadata.

    Catalog metadata outside the fields this contract consumes is ignored.
    Reserved slash names remain legal skill names for explicit prose selection.
    """
    result: list[dict] = []
    ids: set[str] = set()
    names: set[str] = set()
    for raw in _list(manifests, "Skill manifests"):
        raw = _mapping(raw, "Skill manifest")
        skill_id = _string(raw.get("id"), "Skill id", nonempty=True)
        name = _name(raw.get("name", skill_id), "Skill name")
        if skill_id in ids or name in names:
            raise InvocationError("Skill IDs and names must be unique.")
        ids.add(skill_id)
        names.add(name)
        skill = {
            "id": skill_id,
            "name": name,
            "description": _string(raw.get("description"), "Skill description", nonempty=True),
            "auto_activate": _bool(raw.get("auto_activate", True), "auto_activate"),
            "commands": [],
            "default_command": raw.get("default_command"),
        }
        command_names: set[str] = set()
        for command in _list(raw.get("commands", []), "Commands"):
            command = _mapping(command, "Command")
            command_name = _string(command.get("name"), "Command name", nonempty=True)
            for part in command_name.split(" "):
                _name(part, "Command name segment")
            if command_name in command_names:
                raise InvocationError("Duplicate command name.")
            command_names.add(command_name)
            positionals = []
            parameter_names: set[str] = set()
            optional_seen = False
            for p in _list(command.get("positionals", []), "Positionals"):
                p = _mapping(p, "Positional")
                pname = _name(p.get("name"), "Positional name")
                if pname in parameter_names:
                    raise InvocationError("Duplicate parameter name.")
                parameter_names.add(pname)
                param = _parameter(p, pname, positional=True)
                if optional_seen and param["required"]:
                    raise InvocationError("Required positionals must precede optional positionals.")
                optional_seen |= not param["required"]
                positionals.append(param)
            flags = {}
            for fname, f in _mapping(command.get("flags", {}), "Flags").items():
                _name(fname, "Flag name")
                if fname in parameter_names:
                    raise InvocationError("Duplicate parameter name.")
                flags[fname] = _parameter(f, fname, positional=False)
            skill["commands"].append({
                "name": command_name,
                "description": _string(command.get("description", ""), "Command description"),
                "positionals": positionals, "flags": flags,
            })
        default = skill["default_command"]
        if default is not None and (not isinstance(default, str) or default not in command_names):
            raise InvocationError("default_command must name a declared command.")
        result.append(skill)
    # Help's ID/name lookup must not be ambiguous.
    if any(a["id"] == b["name"] for a in result for b in result if a is not b):
        raise InvocationError("A skill ID must not shadow another skill's name.")
    return result


def _reserved(extra: Iterable[str]) -> frozenset[str]:
    if isinstance(extra, str):
        raise InvocationError("reserved must be a collection of names.")
    names = set()
    try:
        for name in extra:
            if not isinstance(name, str):
                raise InvocationError("Reserved commands must be names.")
            names.add(_name(name.removeprefix("/").lower(), "Reserved command"))
    except TypeError as exc:
        raise InvocationError("reserved must be a collection of names.") from exc
    return RESERVED_SLASH_COMMANDS | names


def _convert(value: str, p: dict) -> Any:
    kind = p["type"]
    try:
        if kind == "string":
            result: Any = value
        elif kind == "integer":
            if not re.fullmatch(r"[+-]?[0-9]+", value):
                raise ValueError
            result = int(value)
        elif kind == "number":
            if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value):
                raise ValueError
            result = float(value)
            if not math.isfinite(result):
                raise ValueError
        else:
            if value.lower() not in {"true", "false"}:
                raise ValueError
            result = value.lower() == "true"
    except (ValueError, OverflowError) as exc:
        raise InvocationError(f"Invalid {kind} value for {p['name']}.") from exc
    if "choices" in p and result not in p["choices"]:
        raise InvocationError(f"Value for {p['name']} is not an allowed choice.")
    return result


def _command(skill: dict, tokens: list[_Token]) -> tuple[dict | None, int]:
    for command in sorted(skill["commands"], key=lambda c: -len(c["name"].split())):
        words = command["name"].split()
        if len(tokens) >= len(words) and all(
            not token.quoted and token.value.lower() == word
            for token, word in zip(tokens, words)
        ):
            return command, len(words)
    default = skill["default_command"]
    return next((c for c in skill["commands"] if c["name"] == default), None), 0


def _parse_parameters(command: dict, tokens: list[_Token]) -> tuple[dict, dict]:
    arguments, flags = {}, {}
    positional_index = 0
    options = True
    i = 0
    while i < len(tokens):
        token = tokens[i]
        value = token.value
        if options and not token.quoted and value == "--":
            options = False
        elif options and not token.quoted and value.startswith("--"):
            flag, equal, raw_value = value[2:].partition("=")
            p = command["flags"].get(flag)
            if p is None:
                raise InvocationError("Unknown flag for this command.")
            if flag in flags:
                raise InvocationError(f"Duplicate flag --{flag}.")
            if not equal:
                if p["type"] == "boolean":
                    raw_value = "true"
                else:
                    i += 1
                    if i == len(tokens) or (
                        not tokens[i].quoted and tokens[i].value.startswith("--")
                    ):
                        raise InvocationError(f"Missing value for --{flag}.")
                    raw_value = tokens[i].value
            flags[flag] = _convert(raw_value, p)
        else:
            if positional_index >= len(command["positionals"]):
                raise InvocationError("Too many positional arguments.")
            p = command["positionals"][positional_index]
            arguments[p["name"]] = _convert(value, p)
            positional_index += 1
        i += 1
    for fields, values in ((command["positionals"], arguments), (command["flags"].values(), flags)):
        for p in fields:
            name = p["name"]
            if name in values:
                continue
            if "default" in p:
                values[name] = p["default"]
            elif p["required"]:
                raise InvocationError(f"Missing required parameter {name}.")
    return arguments, flags


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[^\W_]+", text.casefold()) if len(w) >= 3 and w not in _STOP}


def _match_description(text: str, skills: list[dict]) -> dict | None:
    words = _words(text)
    scored = [
        (len(words & _words(skill["description"])), skill)
        for skill in skills if skill["auto_activate"]
    ]
    if not scored:
        return None
    best = max(score for score, _ in scored)
    winners = [skill for score, skill in scored if score == best and score > 0]
    return winners[0] if len(winners) == 1 else None


def _result(skill: dict, text: str, mode: str, command: str | None = None,
            arguments: dict | None = None, flags: dict | None = None) -> dict:
    return {
        "skill_id": skill["id"], "command": command, "arguments": arguments or {},
        "flags": flags or {}, "mode": mode, "text": text,
    }


def parse_invocation(
    text: str, manifests: list[dict], reserved: Iterable[str] = (), *,
    auto_activate: bool = False,
) -> dict | None:
    """Parse a declared slash invocation or suggest a skill by description.

    None means the caller retains the original message (including reserved
    and unrecognized slash commands). Invalid recognized commands raise
    InvocationError. A result conveys intent only, not authorization.
    """
    text = _string(text, "Message")
    skills = validate_manifests(manifests)
    reserved_names = _reserved(reserved)
    _bool(auto_activate, "auto_activate")
    by_name = {skill["name"]: skill for skill in skills}
    trimmed = text.lstrip()
    if trimmed.startswith("/"):
        match = re.match(r"/([a-zA-Z0-9-]+)(?=\s|$)", trimmed)
        if not match:
            return None
        name = match.group(1).lower()
        skill = by_name.get(name)
        if name in reserved_names or skill is None:
            return None
        tail = trimmed[match.end():]
        # A prompt-only skill accepts arbitrary text, not a made-up command.
        if not skill["commands"]:
            return _result(skill, text, "explicit")
        tokens = _tokens(tail)
        command, consumed = _command(skill, tokens)
        if command is None:
            if tokens:
                raise InvocationError("Unknown command for this skill.")
            return _result(skill, text, "explicit")
        arguments, flags = _parse_parameters(command, tokens[consumed:])
        return _result(skill, text, "explicit", command["name"], arguments, flags)
    # A leading "use NAME" is an explicit selection attempt. An unknown or
    # malformed handle must not fall through to a different implicit skill.
    explicit = re.match(r"use\s+(\S+)", trimmed, re.IGNORECASE)
    if explicit:
        skill = by_name.get(explicit.group(1).lower())
        return _result(skill, text, "explicit") if skill else None
    skill = _match_description(trimmed, skills)
    if skill is None:
        return None
    mode = "auto" if auto_activate else "suggest"
    return _result(skill, text, mode)


def complete_invocation(text: str, manifests: list[dict],
                        reserved: Iterable[str] = ()) -> list[str]:
    """Return full replacement candidates for a slash/explicit-use prefix."""
    text = _string(text, "Message")
    skills = validate_manifests(manifests)
    reserved_names = _reserved(reserved)
    prefix = text.lstrip()
    leading = text[:len(text) - len(prefix)]
    if re.fullmatch(r"use\s+[a-zA-Z0-9-]*", prefix, re.IGNORECASE):
        partial = prefix.split(maxsplit=1)[1].lower() if prefix.strip().lower() != "use" else ""
        return [leading + "use " + s["name"] for s in skills if s["name"].startswith(partial)]
    if not prefix.startswith("/"):
        return []
    eligible = [s for s in skills if s["name"] not in reserved_names]
    if not any(c.isspace() for c in prefix):
        return [leading + "/" + s["name"] for s in eligible if s["name"].startswith(prefix[1:].lower())]
    match = re.match(r"/([a-zA-Z0-9-]+)\s+", prefix)
    if not match:
        return []
    skill = next((s for s in eligible if s["name"] == match.group(1).lower()), None)
    if skill is None:
        return []
    tail = prefix[match.end():]
    head = leading + prefix[:match.end()]
    commands = [
        head + c["name"] for c in skill["commands"]
        if c["name"].startswith(tail.lower()) and c["name"] != tail.lower()
    ]
    try:
        tokens = _tokens(tail)
    except InvocationError:
        return commands
    command, consumed = _command(skill, tokens)
    if command is None:
        return commands
    params = tokens[consumed:]
    if any(not t.quoted and t.value == "--" for t in params):
        return commands
    if not tail or tail[-1].isspace():
        partial = ""
        base = text
    elif params and not params[-1].quoted and params[-1].value.startswith("--") and "=" not in params[-1].value:
        partial = params[-1].value[2:]
        base = text[:len(text) - len(params[-1].value)]
        params = params[:-1]
    else:
        return commands
    used = {t.value[2:].split("=", 1)[0] for t in params if not t.quoted and t.value.startswith("--")}
    # A prior value-taking flag without a value is not a flag-name slot.
    if params and not params[-1].quoted:
        last = params[-1].value
        if last.startswith("--") and "=" not in last:
            spec = command["flags"].get(last[2:])
            if spec is not None and spec["type"] != "boolean":
                return commands
    return commands + [
        base + "--" + name for name in command["flags"]
        if name.startswith(partial) and name not in used
    ]


def invocation_help(manifests: list[dict], skill_id: str | None = None,
                    reserved: Iterable[str] = ()) -> str:
    """Generate help only from declared commands and their parameter schemas."""
    skills = validate_manifests(manifests)
    reserved_names = _reserved(reserved)
    if skill_id is not None:
        skills = [s for s in skills if skill_id in (s["id"], s["name"])]
        if not skills:
            raise InvocationError("Unknown skill.")
    lines = []
    for skill in skills:
        name = skill["name"]
        handle = "/" + name
        lines.append(f"{name}: {skill['description']}")
        lines.append(f"  use {name} [prompt]")
        if name in reserved_names:
            lines.append(f"  {handle} is reserved by the host; use explicit prose selection.")
            continue
        if not skill["commands"]:
            lines.append(f"  {handle} [prompt]")
        for command in skill["commands"]:
            usage = [handle, command["name"]]
            for p in command["positionals"]:
                arg = f"<{p['name']}:{p['type']}>"
                usage.append(arg if p["required"] else f"[{arg}]")
            for fname, p in command["flags"].items():
                flag = f"--{fname}" + ("=<true|false>" if p["type"] == "boolean" else f" <{p['type']}>")
                usage.append(flag if p["required"] else f"[{flag}]")
            suffix = " (default)" if command["name"] == skill["default_command"] else ""
            lines.append("  " + " ".join(usage) + suffix)
            if command["description"]:
                lines.append("    " + command["description"])
            for p in [*command["positionals"], *command["flags"].values()]:
                detail = p["description"]
                if "choices" in p:
                    detail += " Choices: " + ", ".join(str(v) for v in p["choices"]) + "."
                if "default" in p:
                    detail += f" Default: {p['default']}."
                if detail:
                    lines.append(f"    {p['name']}: {detail.strip()}")
    return "\n".join(lines)
