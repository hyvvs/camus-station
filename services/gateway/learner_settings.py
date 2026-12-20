"""Owner choices for source-bound study. Never ingest messages, scores or model output."""
import re
import secrets
import time
import unicodedata

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from credential_vault import RevisionConflict
from material_resolution import digest
from merge_contracts.study_context import ContextError, NativePointer


KIND = "study-teaching"
# Only these closed choices can become instructions. Never interpolate a
# subject label, a native identifier, an observation or the settings record.
CUES = {
    "approach": {
        "example": "Prefer a concrete example before a general rule.",
        "principle": "Prefer a definition or general principle before an example.",
        "question": "Prefer a passage that invites a prediction or a guiding question.",
    },
    "pace": {
        "step": "Focus on one manageable step at a time.",
        "concise": "Focus on the essential connection and avoid repetition.",
    },
    "support": {
        "hint": "Favor a useful clue before a complete explanation.",
        "worked": "Favor a worked demonstration with visible reasoning steps.",
    },
    "challenge": {
        "foundation": "Prioritize the underlying concepts and prerequisites.",
        "transfer": "Prioritize applying the concept to a different case.",
    },
}
CHANGED = "Teaching preferences changed. Reload them before trying again."


def valid(ok):
    if not ok:
        raise HTTPException(400, "Check the selected teaching options.")


def exact(data, *fields):
    valid(isinstance(data, dict) and set(data) == set(fields))


def choices(values):
    valid(isinstance(values, dict) and all(
        key in CUES and isinstance(value, str) and value in CUES[key]
        for key, value in values.items()))
    return dict(values)


def writable(data, access, profile=None):
    if type(data["accessRevision"]) is not int or data["accessRevision"] != access["revision"]:
        raise HTTPException(409, CHANGED)
    if profile is not None and (type(data["revision"]) is not int or data["revision"] != profile["revision"]):
        raise HTTPException(409, CHANGED)


def subject(profile, key):
    valid(isinstance(key, str))
    if key not in profile["subjects"]:
        raise HTTPException(409, CHANGED)
    return profile["subjects"][key]


def update(profile, action, data):
    common = ("revision", "accessRevision")
    subjects = profile["subjects"]
    now = int(time.time())
    if action == "clear":
        exact(data, *common, "confirm")
        valid(data["confirm"] == "clear teaching preferences")
        profile.update(general={}, subjects={}, assignments={}, updated=now)
        return ""
    if action == "move":
        exact(data, *common, "source", "target", "field")
        source, target, key = data["source"], data["target"], data["field"]
        valid(source != target and isinstance(key, str) and key in CUES)
        def scope(name):
            return subject(profile, name) if name != "" else profile
        old, new = scope(source), scope(target)
        a = old["values"] if source else old["general"]
        b = new["values"] if target else new["general"]
        valid(key in a and key not in b)
        b[key] = a.pop(key)
        new["updated"] = old["updated"] = now
        return target
    if action == "forget":
        exact(data, *common, "subject")
        key = data["subject"]
        subject(profile, key)
        del subjects[key]
        profile["assignments"] = {k: v for k, v in profile["assignments"].items() if v != key}
        return ""
    valid(action == "save")
    exact(data, *common, "subject", "values", "name")
    key, name, values = data["subject"], data["name"], choices(data["values"])
    if key == "":
        valid(name == "")
        profile.update(general=values, updated=now)
        return ""
    if key is None:
        valid(len(subjects) < 100)
        key = secrets.token_hex(12)
    else:
        subject(profile, key)
    valid(isinstance(name, str) and not any(unicodedata.category(c).startswith("C") for c in name))
    name = " ".join(unicodedata.normalize("NFC", name).split())
    valid(1 <= len(name) <= 64)
    if any(k != key and entry["name"].casefold() == name.casefold() for k, entry in subjects.items()):
        raise HTTPException(400, "A subject with this name already exists.")
    subjects[key] = {"name": name, "values": values, "updated": now}
    return key


def access_state(access, key=None):
    paused = key in access["paused"]
    return dict(enabled=access["enabled"], paused=paused, accessRevision=access["revision"])


def effective(profile, assignment):
    specific = profile["subjects"][assignment]["values"] if assignment else {}
    return {**choices(profile["general"]), **choices(specific)}


def describe(access, profile, key=None, focus=None):
    state = access_state(access, key)
    if key is None:
        # Only the explicit editor sees the details for every subject.
        return dict(state, general=profile["general"], updated=profile["updated"],
                    subjects=profile["subjects"], revision=profile["revision"], focus=focus)
    if state["enabled"] and not state["paused"]:
        selected = profile["assignments"].get(key, "")
        state.update(revision=profile["revision"], subject=selected,
                     subjects={k: v["name"] for k, v in profile["subjects"].items()},
                     values=effective(profile, selected))
    return state


class TeachingSettings:
    def __init__(self, app):
        self.app = app

    @property
    def vault(self):
        return self.app.state.connection_vault

    async def owner(self, principal):
        resolver = self.app.state.native_context_resolver
        async with resolver.owner_client(principal).http() as client:
            return await resolver.verify_owner(client, principal)

    def access(self, principal):
        return self.vault.get(principal.subject, KIND, "access") or dict(
            enabled=False, paused=[], revision=0)

    def profile(self, principal, actor):
        profile = self.vault.get(principal.subject, KIND, "choices")
        self.app.state.study_context.check_actor(profile, actor)
        return profile or dict(general={}, subjects={}, assignments={}, revision=0, updated=None)

    async def scope(self, principal, recipient):
        pair = recipient.reference.engine, recipient.reference.kind
        valid(pair in {("tutor", "conversation"), ("classroom", "stage")})
        proof = await self.app.state.material_resolution.context(principal, recipient, {})
        return digest(["teaching", principal.subject, proof["resolvedReference"], proof["resolvedWorkspace"]])

    def store(self, principal, actor, record, value, requires=None):
        value["nativeActor"] = {"engine": "tutor", "id": actor.native_id}
        try:
            return self.vault.put(principal.subject, KIND, record, value, value["revision"], requires=requires)
        except RevisionConflict:
            raise HTTPException(409, CHANGED) from None

    async def edit(self, principal, action, data, check):
        valid(isinstance(data, dict))
        key = None
        if action in ("state", "pause", "select"):
            try:
                recipient = NativePointer.from_payload(data.pop("recipient", None))
            except (ContextError, TypeError, AttributeError):
                raise HTTPException(400, "Choose an existing chat or lesson.") from None
            key = await self.scope(principal, recipient)
        actor = await self.owner(principal)
        check()
        access = self.access(principal)
        if access["revision"]:
            self.app.state.study_context.check_actor(access, actor)
        if action in ("enable", "pause"):
            field = "enabled" if action == "enable" else "paused"
            exact(data, "accessRevision", field)
            writable(data, access)
            valid(type(data[field]) is bool)
            if action == "enable":
                access["enabled"] = data[field]
            else:
                paused = set(access["paused"])
                if data[field]:
                    paused.add(key)
                else:
                    paused.discard(key)
                access["paused"] = sorted(paused)
            saved = self.store(principal, actor, "access", access)
            return access_state(saved, key)
        if action in ("state", "inspect"):
            exact(data)
        if key and (not access["enabled"] or key in access["paused"]):
            if action == "select":
                raise HTTPException(409, CHANGED)
            return access_state(access, key)
        profile = self.profile(principal, actor)
        focus = None
        if action not in ("inspect", "state"):
            writable_fields = ("revision", "accessRevision")
            valid(all(k in data for k in writable_fields))
            writable(data, access, profile)
            if action == "select":
                exact(data, *writable_fields, "subject")
                if data["subject"] == "":
                    profile["assignments"].pop(key, None)
                else:
                    subject(profile, data["subject"])
                    profile["assignments"][key] = data["subject"]
            else:
                focus = update(profile, action, data)
            profile = self.store(principal, actor, "choices", profile, ("access", access["revision"]))
        return describe(access, profile, key, focus)

    async def guidance(self, principal, recipient):
        """Keep the request snapshot local. Never add choices to persisted source options."""
        if recipient is None or recipient.reference.kind == "workspace":
            return "", lambda: None
        access = self.access(principal)
        if not access["enabled"]:
            return "", lambda: None
        actor = await self.owner(principal)
        self.app.state.study_context.check_actor(access, actor)
        key = await self.scope(principal, recipient)
        if key in access["paused"]:
            return "", lambda: None

        def check_access():
            if self.vault.revision(principal.subject, KIND, "access") != access["revision"]:
                raise HTTPException(409, CHANGED)

        check_access()
        profile = self.profile(principal, actor)
        values = effective(profile, profile["assignments"].get(key, ""))
        if not values:
            return "", lambda: None

        def current():
            if self.vault.revision(principal.subject, KIND, "choices") != profile["revision"]:
                raise HTTPException(409, CHANGED)
            check_access()

        hints = " ".join(CUES[field][values[field]] for field in CUES if field in values)
        return ("\nWhen choosing evidence or a recall target, apply these preferences only if "
                "consistent with the current request, evidence and output constraints. "
                "Do not describe the preferences. " + hints), current


def register_learner_settings(app, write_dependency, json_body, enabled, still_current):
    service = TeachingSettings(app)
    app.state.teaching_settings = service

    @app.post("/gateway/study-context/teaching/{action}")
    async def teaching(action: str, request: Request, principal=Depends(write_dependency)):
        enabled(principal)
        if action not in {"inspect", "state", "pause", "enable", "select", "save", "move", "forget", "clear"}:
            raise HTTPException(404, "Not found")
        data = await json_body(request)
        result = await service.edit(principal, action, data, lambda: still_current(request, principal))
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
