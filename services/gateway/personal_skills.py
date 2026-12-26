"""Personal instruction skills. Authority lives in existing private version rules.

Publish only learner-authored text through the original create-only APIs.
Never upload scripts, overwrite an editor, change a native grant, or erase
a successful destination when another is offline. No prompt text in rules.
"""
import asyncio
import hashlib
import json
import re

import httpx
from fastapi import Depends, HTTPException, Request, Response

from deeptutor_client import DeepTutorClient, SOCRATIC_NATIVE, TutorUnavailable, prompt_body
from skill_preferences import PreferencesConflict, SkillPreferences

HANDLE = re.compile(r"my-[a-z0-9]+(?:-[a-z0-9]+)*")
ENGINES = ("tutor", "classroom")
LABEL = {"tutor": "Chat", "classroom": "Classroom"}
RULE = "personal.instructions."
SCOPE = "camus-personal-instructions"
CONFLICT = "The skill or your access changed. Review it again. Existing skills were kept."


def fingerprint(*values):
    encoded = json.dumps(values, ensure_ascii=True, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def validate(data):
    if set(data) != {"handle", "description", "instructions", "destinations"}:
        raise HTTPException(400, "Provide just the skill text and destinations.")
    handle, desc, body, targets = (data[k] for k in ("handle", "description", "instructions", "destinations"))
    if not isinstance(handle, str) or len(handle) > 64 or not HANDLE.fullmatch(handle):
        raise HTTPException(400, "Use a handle like my-study-guide with lowercase letters, numbers and hyphens.")
    if not isinstance(targets, list) or not targets or targets != [e for e in ENGINES if e in targets]:
        raise HTTPException(400, "Choose Chat, Classroom or both.")
    if not isinstance(desc, str) or not isinstance(body, str):
        raise HTTPException(400, "Add a description and instructions.")
    desc = " ".join(desc.split())
    body = body.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not 0 < len(desc) <= 500 or re.search(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]", desc):
        raise HTTPException(400, "Use a one-line description up to 500 characters.")
    if (not body or re.search(r"[\x00\ud800-\udfff]", desc + body) or
            len(body.encode()) > 65536 or re.match(r"^---[ \t]*(\n|$)", body)):
        raise HTTPException(400, "Write up to 64 KiB of plain instructions without a file header.")
    return handle, desc, body, targets


def preferences(library):
    return SkillPreferences(library.config.state_dir / "skill-preferences")


def personal_state(store, owner):
    try:
        state = store.get(owner, SCOPE)
        if (type(state["revision"]) is not int or not isinstance(state["rules"], list) or
                not all(isinstance(r, dict) and {"subject", "ruleId", "skillId", "versionRef"} <= r.keys()
                        and all(isinstance(r[k], str) for k in ("ruleId", "skillId", "versionRef"))
                        for r in state["rules"])):
            raise ValueError
        return state
    except (AttributeError, OSError, TypeError, ValueError, KeyError):
        raise HTTPException(409, "Couldn’t read your saved versions. Reopen Skills to check installed versions.") from None


def pin(row, version):
    # A classroom reinstallation receives a new stable native ID.
    return fingerprint(row["id"], version)


def handle_of(row):
    native = row.get("native") or {}
    return row.get("handle") if row["origin"] == "classroom" else native.get("id")


def client_for(library, principal, engine):
    try:
        if engine == "tutor":
            token = library.app.state.gateway_sessions.native_token_for_session(principal)
            return DeepTutorClient(library.config.deeptutor_api_origin, token, transport=library.transport).http()
        if library.config.openmaic_api_origin:
            assertion = library.app.state.gateway_assertions.sign(principal)
            return httpx.AsyncClient(base_url=library.config.openmaic_api_origin, timeout=15,
                trust_env=False, follow_redirects=False, transport=library.transport,
                headers={"Authorization": "Bearer " + assertion})
    except (RuntimeError, ValueError, PermissionError, TutorUnavailable):
        pass
    raise HTTPException(503, LABEL[engine] + " skills are unavailable.")


async def inspect_copy(library, client, row):
    engine = row["origin"]
    native = row["native"]
    handle = handle_of(row)
    if engine == "tutor" and native["layer"] == "account" and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", handle):
        detail = await library.read_native(client, "/api/skills/" + handle, params={"dt_workspace": ""})
        if (not isinstance(detail, dict) or detail.get("source") != "user" or detail.get("name") != handle
                or detail.get("description") != row["description"] or not isinstance(detail.get("content"), str)):
            raise HTTPException(409, CONFLICT)
        try:
            body = prompt_body(detail["content"])
        except TutorUnavailable:
            raise HTTPException(409, CONFLICT) from None
    elif (engine == "classroom" and native["layer"] == "user"
          and re.fullmatch(r"usk_[a-zA-Z0-9_-]{1,160}", native["id"])):
        detail = await library.read_native(client, "/api/agent/skills/" + native["id"])
        if (not isinstance(detail, dict) or detail.get("id") != native["id"]
                or detail.get("name", handle) != handle or detail.get("description", row["description"]) != row["description"]
                or (detail.get("title") or row["name"]) != row["name"]
                or not isinstance(detail.get("content"), str)):
            raise HTTPException(409, CONFLICT)
        body = detail["content"].strip()
    else:
        raise HTTPException(409, CONFLICT)
    if row["name"] != handle:
        return fingerprint(handle, row["name"], row["description"], body), body
    return fingerprint(handle, row["description"], body), body


async def version_of(library, client, row):
    version, _ = await inspect_copy(library, client, row)
    return version


def individual(row):
    native = row.get("native") or {}
    return (native.get("layer") in ("account", "user") and
            row["origin"] in ENGINES and bool(HANDLE.fullmatch(handle_of(row))))


async def review_copy(library, principal, action, data, check):
    """Review one native identity. Other destinations are strictly create-only."""
    engine = data.get("engine")
    if (engine not in ENGINES or set(data) != {"engine", "id", "review"} or
            not isinstance(data["id"], str) or not data["id"].startswith("native:")):
        raise HTTPException(400, "Choose one personal skill.")
    store = preferences(library)
    owner = principal.owner_id
    state = personal_state(store, owner)

    async def original():
        check()
        rows = await (library.tutor(principal, "") if engine == "tutor" else library.classroom(principal))
        matches = [r for r in rows if r["id"] == data["id"] and individual(r)]
        if len(matches) != 1 or matches[0]["availability"].get(engine) != "available":
            raise HTTPException(409, CONFLICT)
        row = matches[0]
        async with client_for(library, principal, engine) as client:
            version, body = await inspect_copy(library, client, row)
        check()
        if personal_state(store, owner)["revision"] != state["revision"]:
            raise HTTPException(409, CONFLICT)
        return row, version, body

    row, version, body = await original()
    handle = handle_of(row)
    if action == "export":
        rules = [r for r in state["rules"] if r["subject"] is None and r["ruleId"] == RULE + engine
                 and r["skillId"] == handle]
        if (len(rules) != 1 or rules[0]["versionRef"] != pin(row, version)
                or data["review"] != version or row["name"] != handle):
            raise HTTPException(409, CONFLICT)
        text = dict(handle=handle, description=row["description"], instructions=body)
        _, desc, content, _ = validate(dict(text, destinations=[engine]))
        if (desc, content) != (row["description"], body):
            raise HTTPException(409, CONFLICT)
        return text
    other = "tutor" if engine == "classroom" else "classroom"
    # An edited destination is never a copy target. A missing service must
    # not block review of the available original.
    target = None
    if action != "keep-copy":
        try:
            _, desc, text, _ = validate(dict(handle=handle, description=row["description"],
                                             instructions=body, destinations=[other]))
            if desc == row["description"] and text == body:
                target_version = fingerprint(handle, desc, text)
                snapshot = await inspect_targets(library, principal, handle, target_version, [other], check)
                if snapshot[other] is None:
                    target = other
        except HTTPException as error:
            if error.status_code == 401:
                raise
        check()
    ticket = fingerprint("copy", principal.session_hash, state["revision"], row["id"], version)
    share = fingerprint(ticket, target) if target else None
    if action == "review-copy":
        return dict(review=ticket, share=share, destination=target, versionRef=version,
                    handle=handle, title=row["name"], description=row["description"], instructions=body)
    pins = {RULE + engine: pin(row, version)}
    if action == "share-copy":
        if not share or data["review"] != share:
            raise HTTPException(409, CONFLICT)
        if (await original())[1] != version:
            raise HTTPException(409, CONFLICT)
        await publish(library, principal, other, handle, desc, text)
        final = await inspect_targets(library, principal, handle, target_version, [other], check)
        if not final[other] or (await original())[1] != version:
            raise HTTPException(409, CONFLICT)
        pins[RULE + other] = pin(final[other], target_version)
    elif data["review"] != ticket:
        raise HTTPException(409, CONFLICT)
    check()
    try:
        store.pin_personal(owner, SCOPE, state["revision"], handle, pins)
    except (PreferencesConflict, OSError, ValueError):
        raise HTTPException(409, CONFLICT) from None
    return dict(versionRef=version, destinations=[e for e in ENGINES if RULE + e in pins])


async def reconcile(library, principal, rows, check):
    """Collapse only explicitly linked projections, checking both live bodies."""
    store = preferences(library)
    state = personal_state(store, principal.owner_id)
    rows = [dict(row) for row in rows]
    rules = {(r["skillId"], r["ruleId"]): r["versionRef"] for r in state["rules"]
             if r["subject"] is None and r["ruleId"] in (RULE + "tutor", RULE + "classroom")}
    for row in rows:
        if individual(row):
            row["canReviewCopy"] = True
    if not rules:
        return rows
    grouped = {}
    for row in rows:
        engine, handle = row["origin"], handle_of(row)
        if ((handle, RULE + engine) not in rules or not HANDLE.fullmatch(handle)
                or row["native"]["layer"] not in ("account", "user")):
            continue
        grouped.setdefault(handle, {}).setdefault(engine, []).append(row)
    # Never hide a native row while a target is missing or ambiguous.
    verified = {}
    for engine in ENGINES:
        todo = [(h, pair[engine][0]) for h, pair in grouped.items() if len(pair.get(engine, [])) == 1]
        if not todo:
            continue
        async with client_for(library, principal, engine) as client:
            for handle, row in todo:
                check()
                try:
                    version = await version_of(library, client, row)
                except HTTPException:
                    row["review"] = "check-unavailable"
                    continue
                if rules[handle, RULE + engine] != pin(row, version):
                    row["review"] = "changed"
                    continue
                row.update(versionRef=version, review="personal-instructions")
                verified.setdefault(handle, {})[engine] = row
    if personal_state(store, principal.owner_id)["revision"] != state["revision"]:
        raise HTTPException(409, CONFLICT)
    result = list(rows)
    for handle, pair in verified.items():
        if len(pair) != 2 or pair["tutor"]["versionRef"] != pair["classroom"]["versionRef"]:
            continue
        left, right = pair["tutor"], pair["classroom"]
        # Retain both handles for the original controls, including workspace limits.
        result[result.index(left)] = {**left, "nativeRowId": left["id"], "id": "personal:" + handle, "origin": "personal",
            "handle": handle, "targets": {e: pair[e]["native"] for e in ENGINES},
            "availability": {**left["availability"], **right["availability"]}}
        result.remove(right)
    return result


async def local_matches(library, principal, engine, handle, check):
    check()
    if engine == "tutor":
        limits = {}
        rows = await library.tutor(principal, "", limits)
        if limits["skills"] is not None and handle not in limits["skills"]:
            raise HTTPException(403, "Chat skills are restricted here. Check the workspace selection.")
    else:
        rows = await library.classroom(principal)
    check()
    return [r for r in rows if handle_of(r) == handle]


async def compare_transfer(library, principal, data, check):
    """Read only matching personal text. The imported draft stays in the browser."""
    handle = data.get("handle")
    if set(data) != {"handle"} or not isinstance(handle, str) or len(handle) > 64 or not HANDLE.fullmatch(handle):
        raise HTTPException(400, "Choose a personal skill handle.")
    store, owner = preferences(library), principal.owner_id
    revision = personal_state(store, owner)["revision"]

    async def read(engine):
        try:
            rows = await local_matches(library, principal, engine, handle, check)
            if not rows:
                return {"status": "absent"}
            if len(rows) != 1 or not individual(rows[0]) or rows[0]["availability"].get(engine) != "available":
                return {"status": "unavailable"}
            row = rows[0]
            async with client_for(library, principal, engine) as client:
                version, body = await inspect_copy(library, client, row)
            if len(body.encode()) > 65536 or len(row["description"]) > 500:
                return {"status": "unavailable"}
            return dict(status="present", title=row["name"], description=row["description"],
                        instructions=body, versionRef=version)
        except HTTPException as error:
            if error.status_code == 401:
                raise
            return {"status": "unavailable"}

    results = await asyncio.gather(*(read(engine) for engine in ENGINES))
    check()
    if personal_state(store, owner)["revision"] != revision:
        raise HTTPException(409, CONFLICT)
    return dict(zip(ENGINES, results))


async def inspect_targets(library, principal, handle, version, targets, check):
    snapshots = {}
    for engine in targets:
        matches = await local_matches(library, principal, engine, handle, check)
        if not matches:
            snapshots[engine] = None
            continue
        if len(matches) == 1:
            async with client_for(library, principal, engine) as client:
                if await version_of(library, client, matches[0]) == version:
                    snapshots[engine] = matches[0]
                    continue
        raise HTTPException(409, LABEL[engine] + " already has a different skill with this handle. Choose another handle.")
    return snapshots


async def publish(library, principal, engine, handle, desc, body):
    async with client_for(library, principal, engine) as client:
        try:
            if engine == "tutor":
                response = await client.post("/api/skills/create", params={"dt_workspace": ""},
                    json=dict(name=handle, description=desc, content=body, tags=[]))
            else:
                meta = dict(name=handle, title=handle, description=desc)
                header = "\n".join(f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in meta.items())
                markdown = f"---\n{header}\n---\n{body}\n"
                response = await client.post("/api/agent/skills",
                    files={"file": ("SKILL.md", markdown.encode(), "text/markdown")})
            if response.status_code in (200, 201):
                return
        except httpx.HTTPError:
            pass
    raise HTTPException(409, LABEL[engine] + " couldn’t confirm the install. Review again to resume. Saved skills were kept.")


async def instructions(request, limit=160 * 1024):
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
        raise HTTPException(415, "Use application/json")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > limit:
            raise HTTPException(413, "The skill is too large.")
        raw.extend(chunk)
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except (ValueError, RecursionError):
        pass
    raise HTTPException(400, "Invalid skill request.")


async def select(library, principal, data, check):
    """Check one original picker option. Never select by title or expand a grant."""
    if set(data) != {"engine", "workspace", "id", "layer", "confirm"}:
        raise HTTPException(400, "Choose one available skill.")
    engine, workspace, native_id, layer, confirm = (data[key] for key in
        ("engine", "workspace", "id", "layer", "confirm"))
    if (engine not in ENGINES or not isinstance(workspace, str) or len(workspace) > 4096
            or not isinstance(native_id, str) or not native_id or len(native_id) > 512
            or not isinstance(layer, str) or (confirm is not None and not isinstance(confirm, str))):
        raise HTTPException(400, "Invalid skill selection.")
    limits = {}
    if engine == "classroom":
        if workspace:
            raise HTTPException(400, "Classroom uses the personal library.")
        rows = await library.classroom(principal)
    else:
        rows = await library.tutor(principal, workspace, limits)
    check()
    if layer == "package":
        from skill_guidance import select as choose
        try:
            return choose(library.config, principal, engine, workspace, native_id, confirm, rows, limits)
        except (ValueError, KeyError, OSError, LookupError):
            raise HTTPException(409, "Check the selected instructions in Skills.") from None
    matches = [r for r in rows if r["native"]["id"] == native_id and r["native"]["layer"] == layer]
    if len(matches) != 1 or matches[0]["availability"][engine] != "available":
        raise HTTPException(409, "This skill changed or is no longer available. Reopen the picker.")
    row = matches[0]
    handle = handle_of(row)
    result = dict(id=native_id, versionRef=None, review="native")
    retained = engine == "tutor" and layer == "account" and handle == SOCRATIC_NATIVE
    if individual(row) or retained:
        store = preferences(library)
        state = personal_state(store, principal.owner_id)
        bound = [r for r in state["rules"] if r["skillId"] == handle and
                 r["ruleId"] == RULE + engine and r["subject"] is None]
        async with client_for(library, principal, engine) as client:
            version = await version_of(library, client, row)
        check()
        if personal_state(store, principal.owner_id)["revision"] != state["revision"]:
            raise HTTPException(409, CONFLICT)
        result.update(versionRef=version, review="personal-instructions")
        if retained or len(bound) != 1 or pin(row, version) != bound[0]["versionRef"]:
            # Selecting one copy does not relink two independent versions.
            choice = fingerprint(principal.session_hash, state["revision"], workspace, row["id"], version,
                                 limits.get("historyContext"))
            result["review"] = "changed" if bound else "independent"
            if confirm != choice:
                result["confirm"] = choice
    elif engine == "tutor" and layer != "builtin":
        # Native packages may have front matter or an assignment with the
        # same name as a builtin. Only the active runtime can identify it.
        async with client_for(library, principal, engine) as client:
            try:
                reply = await client.post("/internal/camus/skill-choice",
                    headers={"X-Gateway-Internal-Secret": library.config.internal_secret},
                    params={"dt_workspace": workspace}, json={"id": native_id, "layer": layer})
                if reply.status_code in (403, 409):
                    raise HTTPException(409, CONFLICT)
                reply.raise_for_status()
                version = reply.json().get("versionRef")
                if not isinstance(version, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", version):
                    raise ValueError
            except (httpx.HTTPError, AttributeError, ValueError):
                raise HTTPException(503, "Chat could not verify this skill. Reopen Skills and try again.") from None
        check()
        result["versionRef"] = version
    if workspace and result["versionRef"]:
        # A native version read can overlap a registration edit, revocation
        # or a different copy taking precedence in the same workspace.
        latest = {}
        current = await library.tutor(principal, workspace, latest)
        check()
        if (not latest.get("historyContext") or latest["historyContext"] != limits.get("historyContext")
                or not any(r["id"] == row["id"] and r["availability"][engine] == "available" for r in current)):
            raise HTTPException(409, CONFLICT)
    if (individual(row) or retained) and (confirm or result["review"] == "personal-instructions"):
        # A concurrent native editor can change the selected text independently
        # of the preference revision. Verify again before accepting a choice.
        async with client_for(library, principal, engine) as client:
            latest_version = await version_of(library, client, row)
        check()
        if (latest_version != version or
                personal_state(store, principal.owner_id)["revision"] != state["revision"]):
            raise HTTPException(409, CONFLICT)
    if confirm and result["review"] not in ("changed", "independent"):
        raise HTTPException(409, CONFLICT)
    return result


def register_personal_skills(app, library, csrf, current):
    lock = asyncio.Lock()

    @app.post("/gateway/skill-library/{action}")
    async def write(action: str, request: Request, response: Response, principal=Depends(csrf)):
        response.headers["Cache-Control"] = "private, no-store"
        copies = ("review-copy", "keep-copy", "share-copy", "export")
        if action not in ("review", "install", "select", "compare-transfer", *copies) or not library.config.continuous_frontend:
            raise HTTPException(404, "Not found")
        if request.query_params or principal.origin != library.config.authority_origin:
            raise HTTPException(403, "Use the personal Skills page.")
        data = await instructions(request)

        def check():
            if current(request).session_hash != principal.session_hash:
                raise HTTPException(401, "Session changed. Reopen Skills.")

        if action == "compare-transfer":
            return await compare_transfer(library, principal, data, check)
        if action in copies:
            async with lock:
                return await review_copy(library, principal, action, data, check)
        if action == "select":
            return await select(library, principal, data, check)
        proof = data.pop("review", None) if action == "install" else None
        handle, desc, body, targets = validate(data)
        version = fingerprint(handle, desc, body)
        store = preferences(library)
        owner = principal.owner_id
        async with lock:
            state = personal_state(store, owner)
            snapshot = await inspect_targets(library, principal, handle, version, targets, check)
            check()
            ticket = fingerprint(principal.session_hash, state["revision"], version,
                                 [(e, r and r["id"]) for e, r in snapshot.items()])
            if action == "review":
                return dict(review=ticket, versionRef=version,
                            destinations={e: "existing" if r else "new" for e, r in snapshot.items()})
            if proof != ticket:
                raise HTTPException(409, CONFLICT)
            for engine in targets:
                if not snapshot[engine]:
                    check()
                    if personal_state(store, owner)["revision"] != state["revision"]:
                        raise HTTPException(409, CONFLICT)
                    await publish(library, principal, engine, handle, desc, body)
            final = await inspect_targets(library, principal, handle, version, targets, check)
            check()
            if any(not row or (snapshot[e] and snapshot[e]["id"] != row["id"]) for e, row in final.items()):
                raise HTTPException(409, CONFLICT)
            try:
                store.pin_personal(owner, SCOPE, state["revision"], handle,
                                   {RULE + e: pin(row, version) for e, row in final.items()})
            except (PreferencesConflict, OSError, ValueError):
                raise HTTPException(409, CONFLICT) from None
            return dict(versionRef=version, destinations=targets)
