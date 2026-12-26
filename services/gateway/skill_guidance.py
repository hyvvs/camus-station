"""Read-only, activation-bound instructions shared by the two desktop engines."""
import hashlib
import hmac
import json
import os
import re

from fastapi import Depends, HTTPException, Request, Response

from skill_imports import origin_for
from skill_registry import SkillRegistry, SkillNotFound, _LOCK as packages_lock
from skill_permissions import SkillPermissions, ReviewedSkill, _LOCK as policy_lock

SPACE = "personal"
HANDLE = re.compile(r"cs-[a-z0-9-]{1,28}-[0-9a-f]{20}")
ENGINES = ("tutor", "classroom")


def stamp(*fields):
    return hashlib.sha256(json.dumps(fields, separators=(",", ":")).encode()).hexdigest()


# A group is part of the command identity. Never flatten equal leaf names.
_SEGMENT = r"[a-z][a-z0-9_-]{0,23}"
_COMMAND = re.compile(rf"commands/((?:{_SEGMENT}/){{0,2}}{_SEGMENT})\.md")


def instruction_file(path):
    return path in ("SKILL.md", "skill.ui.json") or bool(_COMMAND.fullmatch(path))


def _command(name, text):
    """Translate a bounded text-only subset, without loading YAML or evaluating directives."""
    meta = {}
    if text.startswith("---"):
        head, end, text = text[4:].partition("\n---\n") if text.startswith("---\n") else ("", "", "")
        if not end:
            return None
        for line in head.splitlines():
            key, sep, value = line.partition(":")
            if (not sep or key not in {"description", "arguments", "argument-hint"} or key in meta
                    or not value.strip() or len(value) > 160):
                return None
            value = value.strip()
            if len(value) >= 2 and value[0] in ("'", '"') and value[-1] == value[0]:
                value = value[1:-1].strip()
            meta[key] = value
    text = text.strip()
    title = meta.get("description", name.split(":")[-1].replace("-", " ").replace("_", " ").capitalize())
    lines = text.split("\n")
    if (not title or len(title) > 64 or "$" in title or not text or len(text) > 800 or len(lines) > 24
            or any(not v.isprintable() or re.search(r"[<>@/#!\x60\\{}]|\]\(", v) for v in [title, *lines])
            or any(line.strip() in ("---", "...") for line in lines)):
        return None

    names = []
    if "arguments" in meta:
        raw = meta["arguments"]
        names = [s.strip() for s in raw[1:-1].split(",")] if raw.startswith("[") and raw.endswith("]") else raw.split()
        if (not 1 <= len(names) <= 6 or len(set(names)) != len(names)
                or not all(re.fullmatch(r"[a-z][a-z0-9_-]{0,23}", n) for n in names)):
            return None
    hint = meta.get("argument-hint", "")
    if "argument-hint" in meta and (not hint or not hint.isprintable() or re.search(r"[<>@/#!\x60\\{}\x24]", hint)):
        return None

    # Legacy Camus templates use $1 for the first input. An explicit indexed
    # reference, a $0 or an arguments declaration selects zero-based shorthand.
    pattern = re.compile(r"\$(?:ARGUMENTS\[([0-5])\](?!\w)|([0-6])\b|([a-z][a-z0-9_-]*|ARGUMENTS)\b)")
    slots = list(pattern.finditer(text))
    if (len(slots) != text.count("$") or len(slots) > 12
            or any(m[3] == "ARGUMENTS" and text[m.end():].startswith("[") for m in slots)):
        return None
    indexed = bool(names) or any(m[1] or m[2] == "0" for m in slots)
    used = set()
    parts, start = [], 0
    for m in slots:
        if m[3] == "ARGUMENTS":
            if indexed:
                return None
            continue
        if m[1] is not None:
            pos = int(m[1])
        elif m[2] is not None:
            pos = int(m[2]) if indexed else int(m[2])-1
        elif m[3] in names:
            pos = names.index(m[3])
        else:
            return None
        if not 0 <= pos < 6:
            return None
        used.add(pos)
        parts.extend((text[start:m.start()], "$"+str(pos+1)))
        start = m.end()
    count = len(names) or len(used)
    if used != set(range(count)) or (used and any(m[3] == "ARGUMENTS" for m in slots)):
        return None
    template = "".join(parts) + text[start:]
    fields = [dict(name=names[i] if names else f"arg{i+1}",
                   label=names[i].replace("-", " ").replace("_", " ").capitalize() if names else f"Argument {i+1}",
                   type="text", required=True) for i in range(count)]
    result = dict(name=name, label=title, template=template, fields=fields)
    if template != text:
        result["originalTemplate"] = text
    if hint:
        result["hint"] = hint
    return result


def launcher(payload):
    """Adapt only static text templates. Never evaluate package syntax."""
    form = _declared_form(payload)
    paths = sorted(path for path in payload if _COMMAND.fullmatch(path))
    if not paths or form is False:
        return form
    commands = list(form["commands"]) if form else []
    if len(paths) + len(commands) > 8 or sum(len(payload[path]) for path in paths) > 8192:
        return False
    for path in paths:
        name = _COMMAND.fullmatch(path)[1].replace("/", ":")
        if any(command["name"] == name for command in commands):
            return False
        try:
            body = payload[path].decode("utf-8-sig").replace("\r\n", "\n").strip()
        except UnicodeError:
            return False
        command = _command(name, body)
        if not command:
            return False
        commands.append(command)
    return {"commands": commands}


def _declared_form(payload):
    """A pinned, optional form description. No actions, markup or remote fields."""
    raw = payload.get("skill.ui.json")
    if raw is None:
        return None
    def unique(entries):
        result = dict(entries)
        if len(result) != len(entries):
            raise ValueError("duplicate key")
        return result

    def name(value):
        return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,23}", value)

    def label(value):
        return (isinstance(value, str) and 1 <= len(value) <= 64
                and value.strip() == value and value.isprintable()
                and not re.search(r"[<>]|(?:^|\s)[@/]\S", value))

    try:
        if len(raw) > 8192:
            return False
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
        if (not isinstance(data, dict) or set(data) != {"commands"} or
                not isinstance(data["commands"], list) or not 1 <= len(data["commands"]) <= 8):
            return False
        commands = set()
        for item in data["commands"]:
            if (not isinstance(item, dict) or set(item) != {"name","label","fields"}
                    or not isinstance(item["name"], str)
                    or not re.fullmatch(rf"(?:{_SEGMENT}:){{0,2}}{_SEGMENT}", item["name"])
                    or item["name"] in commands or not label(item["label"])
                    or not isinstance(item["fields"], list) or len(item["fields"]) > 6):
                return False
            commands.add(item["name"])
            fields = set()
            for field in item["fields"]:
                if (not isinstance(field, dict) or set(field)-{"name","label","type","required","options"}
                        or not name(field.get("name")) or field["name"] in fields
                        or not label(field.get("label")) or type(field.get("required",False)) is not bool
                        or field.get("type") not in ("text","number","choice")):
                    return False
                fields.add(field["name"])
                options = field.get("options")
                if field["type"] == "choice":
                    if (not isinstance(options,list) or not 1 <= len(options) <= 12
                            or not all(map(label,options)) or len(set(options)) != len(options)):
                        return False
                elif "options" in field:
                    return False
        return data
    except (ValueError, RecursionError, UnicodeError):
        return False


def parse(payload):
    """Allow a narrow Markdown profile. Never load resources, YAML, code or plugins."""
    raw = payload.get("SKILL.md", b"")
    if len(raw) > 16000:
        return None
    body = raw.decode("utf-8-sig").replace("\r\n", "\n").strip()
    if any(ord(c) < 32 and c not in "\n\t" for c in body):
        return None
    fields = {}
    if body.startswith("---"):
        header, end, body = body[4:].partition("\n---\n") if body.startswith("---\n") else ("", "", "")
        if not end:
            return None
        for line in header.splitlines():
            if not line.strip():
                continue
            key, sep, value = line.partition(":")
            if (not sep or key not in {"name", "description", "license", "title"} or key in fields
                    or not value.strip() or len(value) > 512):
                return None
            fields[key] = value.strip().strip("'\"")
    if not body.strip():
        return None
    return fields.get("description", "")[:240], body.strip()


def reviewed(registry, owner, row):
    found = _review(registry, owner, row)
    return found[:2] if found else None


def _review(registry, owner, row):
    origin = origin_for(registry, owner, row)
    if not origin or row["executableCandidates"] or row["skillId"] == "socratic-tutor":
        return None
    prefix = row["selectedSkillFile"][:-8]
    if any(not instruction_file(path) and prefix + path not in row["reviewedLicenseFiles"] for path in row["files"]):
        return None
    payload = registry.verified_package(owner, row["skillId"], row["versionRef"])
    instructions = parse(payload)
    form = launcher(payload)
    if not instructions or form is False:
        return None
    activation = stamp(row["versionRef"], row["installationId"], row["enablementRevision"])
    if any(_COMMAND.fullmatch(path) for path in payload):
        # A newly supported command package always requires its own instruction grant.
        activation = stamp("plain-command-v1", activation)
    grant = ReviewedSkill(row["skillId"], "sha256:" + activation, frozenset(), verified_source=origin.pin())
    return grant, instructions, form


def ready(engine):
    return engine == "tutor" or (engine == "classroom" and len(os.getenv("CAMUS_CLASSROOM_SKILLS_KEY", "")) >= 32)


def project(registry, policy, owner, row, *, actions=False):
    """No implicit trust. An explicit decision authorizes this activation only."""
    found = _review(registry, owner, row)
    if not found:
        return None
    grant, (description, body), form = found
    state, _ = policy.review_state(owner, SPACE)
    if not row["enabled"] or state["workspace"].get(grant.key()) is not True:
        return {"eligible": True}
    withdrawal = policy.job_decision(owner, SPACE, "hub", grant)[1][0]
    pin = stamp(owner, grant.key(), grant.verified_source, withdrawal)
    slug = re.sub("[^a-z0-9]+", "-", row["skillId"])[:28].strip("-")
    alias = "cs-" + slug + "-" + pin[:20]
    return dict(eligible=True, id=alias, title=row["displayName"], description=description,
                versionRef="sha256:" + pin, body=body, **({"launcher": form} if actions and form else {}))


def public(row):
    return {key: value for key, value in row.items() if key != "body"}


WORKERS = {"classroom": ("classroom", "classroom-agent", "socratic"),
           "partner": ("tutor", "private-partner", "coach"),
           "save": ("tutor", "private-partner-answer", "save")}
DIRECT_CHANNELS = ("telegram", "slack", "mattermost", "feishu", "napcat", "whatsapp", "zulip", "msteams", "wecom", "qq", "dingtalk")
WRITERS = {"save": "partner"}
for channel in DIRECT_CHANNELS:
    WORKERS[channel] = ("tutor", "linked-" + channel + "-direct", channel)
for channel in DIRECT_CHANNELS:
    WRITERS["save-" + channel] = channel
    WORKERS["save-" + channel] = ("tutor", "linked-" + channel + "-answer", "save-" + channel)


# Creating a private practice card is a separate capability decision. Never
# infer consent from an existing answer writer, or the other way round.
CARD_WRITERS = {}
for destination in ("partner", *DIRECT_CHANNELS):
    code = "save-card" + ("" if destination == "partner" else "-" + destination)
    CARD_WRITERS[code] = destination
    WORKERS[code] = ("tutor", "private-" + destination + "-card", code)
WRITERS.update(CARD_WRITERS)


def worker_offer(policy, owner, record, grant, worker):
    """The owner chooses a worker separately, even for trusted, zero-tool starters."""
    if not grant or not grant.starter_pack or grant.capabilities or grant.skill_id != "socratic-tutor":
        raise ValueError("unreviewed worker")
    engine, actor, slug = WORKERS[worker]
    # Only the built-in private answer writer gets a write capability. Bind it
    # to the parent approval epoch so re-enabling a Partner cannot revive it.
    parent = None
    if worker in WRITERS:
        parent, _ = worker_offer(policy, owner, record, grant, WRITERS[worker])
        grant = ReviewedSkill(grant.skill_id, grant.version, frozenset({"workspace-write"}),
                              verified_source=grant.verified_source)
    path = [engine, [[actor, grant.skill_id, grant.version, sorted(grant.capabilities), None]],
            record["installationId"], record["enablementRevision"]]
    if parent:
        path.append(parent.get("id"))
    decision, stamps, scoped, blocked = policy.agent_decision(
        owner, SPACE, "worker-" + actor, grant, path, scheduled=False)
    explicit = policy.review_state(owner, SPACE)[0]["workspace"].get(scoped.key()) is True
    offer = dict(worker=worker, skillId=grant.skill_id, token="worker:" + scoped.key(),
                 blocked=blocked or not record["enabled"] or bool(parent and not parent["approved"]),
                 approved=False)
    if parent:
        offer["savesFor"] = parent["worker"]
        offer["operation"] = "card" if worker in CARD_WRITERS else "answer"
    if explicit and not offer["blocked"] and decision.status == "approved":
        pin = stamp(owner, scoped.key(), stamps)
        offer.update(approved=True, id="cs-" + slug + "-" + pin[:20], versionRef="sha256:" + pin)
    return offer, scoped


def worker_projection(registry, policy, owner, record, worker, ids):
    from skill_access import reviewed_authorization
    from deeptutor_client import prompt_body, TutorUnavailable
    grant = reviewed_authorization(registry, owner, record)
    if not grant:
        return None
    offer, _ = worker_offer(policy, owner, record, grant, worker)
    if not offer["approved"] or (ids is not None and offer["id"] not in ids):
        return None
    data = registry.verified_package(owner, grant.skill_id, grant.version)
    try:
        body = prompt_body(data["SKILL.md"].decode("utf-8-sig"))
    except TutorUnavailable:
        return None
    if not body:
        return None
    return dict(eligible=True, id=offer["id"], title="Socratic tutor",
                description="Guide the learner with questions, one step at a time.",
                body=body, versionRef=offer["versionRef"])


def available(config, owner, engine, ids=None, *, actions=False):
    private_turn = engine == "partner" and ids is not None and len(ids) == 1
    if (not (private_turn or ready(engine)) or not config.local_workspace
            or config.local_subject != owner or not config.continuous_frontend):
        return []
    worker = engine
    if private_turn:
        slug = ids[0][3:-21]
        worker = next((name for name, (_, _, code) in WORKERS.items()
                       if name != "classroom" and code == slug), "partner")
    registry = SkillRegistry(config.state_dir / "skills")
    policy = SkillPermissions(config.state_dir / "skill-permissions")
    with packages_lock, policy_lock:
        rows = []
        for record in registry.list(owner, workspace=SPACE):
            if not record["enabled"]:
                continue
            if engine in WORKERS and record["skillId"] == "socratic-tutor":
                row = worker_projection(registry, policy, owner, record, worker, ids)
            elif engine == "partner":
                continue
            else:
                row = project(registry, policy, owner, record, actions=actions)
            if row and row.get("id") and (ids is None or row["id"] in ids):
                rows.append(row)
        return rows


def fits(name, engine, native, limits):
    if engine == "tutor" and limits.get("skills") is not None and name not in limits["skills"]:
        return False
    return not any(row["native"]["id"] == name or row.get("handle") == name
                   for row in native if row["native"]["engine"] == engine)


def select(config, principal, engine, workspace, name, confirm, native, limits):
    if engine not in ENGINES or workspace or confirm is not None or not fits(name, engine, native, limits):
        raise HTTPException(409, "Check the selected workspace and skill.")
    rows = available(config, principal.owner_id, engine, [name])
    if len(rows) != 1:
        raise HTTPException(409, "This skill changed. Check Skills before continuing.")
    return dict(id=name, versionRef=rows[0]["versionRef"], review="package-instructions")


def register_guidance(app, config, current):
    @app.get("/gateway/skill-library/guidance/{engine}/actions")
    @app.get("/gateway/skill-library/guidance/{engine}")
    async def options(engine: str, request: Request, response: Response, principal=Depends(current)):
        response.headers["Cache-Control"] = "private, no-store"
        if principal.origin != config.authority_origin or request.query_params:
            raise HTTPException(403, "Use Skills in General.")
        try:
            rows = available(config, principal.owner_id, engine,
                             actions=request.url.path.endswith("/actions"))
            if rows:
                # The engine may be disabled even with a valid package grant.
                library, limits = app.state.skill_library, {}
                try:
                    native = (await library.tutor(principal, "", limits) if engine == "tutor"
                              else await library.classroom(principal))
                except HTTPException as error:
                    if engine != "classroom" or error.status_code != 404:
                        raise
                    rows = []
                else:
                    # Native reads can overlap an update or withdrawal. Only
                    # return actions that still belong to this exact activation.
                    rows = [r for r in available(config, principal.owner_id, engine,
                            [row["id"] for row in rows], actions=request.url.path.endswith("/actions"))
                            if fits(r["id"], engine, native, limits)]
            if current(request).session_hash != principal.session_hash:
                raise HTTPException(401, "Session changed.")
            return [public(row) for row in rows]
        except (ValueError, KeyError, OSError, SkillNotFound):
            raise HTTPException(409, "Reopen Skills to review the installed version.") from None

    @app.post("/internal/skills/instructions/{engine}", include_in_schema=False)
    def instructions(engine: str, request: Request, response: Response, value: dict):
        response.headers["Cache-Control"] = "private, no-store"
        key = config.internal_secret if engine in ("tutor", "partner") else os.getenv("CAMUS_CLASSROOM_SKILLS_KEY", "")
        if (engine not in (*ENGINES, "partner") or not config.local_workspace or not config.continuous_frontend
                or len(key) < 32 or request.query_params
                or not hmac.compare_digest(key.encode(), request.headers.get("x-camus-reader", "").encode())):
            raise HTTPException(404, "Not found")
        ids = value.get("ids")
        owner = config.local_subject
        expected = "user:" + owner if engine == "classroom" else config.local_username
        if (set(value) != {"owner", "ids"} or value["owner"] != expected or not isinstance(ids, list)
                or not 1 <= len(ids) <= 3 or not all(isinstance(i, str) and HANDLE.fullmatch(i) for i in ids)
                or len(set(ids)) != len(ids)):
            raise HTTPException(409, "Review the selected guidance.")
        try:
            result = available(config, owner, engine, ids)
            if {r["id"] for r in result} == set(ids) and len(ids) == len(result):
                return result
        except (ValueError, KeyError, OSError, SkillNotFound):
            pass
        raise HTTPException(409, "Review the selected guidance.")
