"""Owner-bound current-reference metadata; original learning records stay native."""
from fastapi import HTTPException
from credential_vault import RevisionConflict
from merge_contracts.study_context import ContextError, NativeReference


KIND = "study-context"
RECORD = "current"


def parse_pointer(value):
    if not isinstance(value, dict) or set(value) != {"reference", "workspace"}:
        raise HTTPException(400, "Use only a native reference and its explicit workspace")
    try:
        reference = NativeReference.from_payload(value["reference"])
        workspace = NativeReference.from_payload(value["workspace"]) if value["workspace"] is not None else None
    except ContextError:
        raise HTTPException(400, "Invalid native reference") from None
    return reference, workspace


class StudyContext:
    def __init__(self, app, resolver):
        self.app, self.resolver = app, resolver

    @property
    def vault(self):
        return self.app.state.connection_vault

    def record(self, principal):
        value = self.vault.get(principal.subject, KIND, RECORD)
        if value is not None and (type(value.get("schemaVersion")) is not int or value["schemaVersion"] != 1):
            raise HTTPException(409, "This saved study context requires a newer app version")
        return value

    def check_actor(self, record, actor):
        if record and record.get("nativeActor") != {"engine": "tutor", "id": actor.native_id}:
            raise HTTPException(409, "The native account changed. Review the saved study context before continuing")

    async def read(self, principal):
        record = self.record(principal)
        if record is None:
            return {"revision": 0, "selection": None}
        saved = record.get("selection")
        try:
            reference, workspace = parse_pointer({"reference": saved["reference"], "workspace": saved["workspace"]})
        except (TypeError, KeyError, HTTPException):
            raise HTTPException(502, "The saved study context is incomplete") from None
        actor, resolved = await self.resolver.resolve(principal, reference, workspace)
        self.check_actor(record, actor)
        if (saved.get("resolvedReference"), saved.get("resolvedWorkspace")) != (resolved["resolvedReference"], resolved["resolvedWorkspace"]):
            raise HTTPException(409, "The native reference changed. Choose the study context again")
        return {"revision": record["revision"], "selection": resolved}

    def begin(self, principal, expected):
        if type(expected) is not int or expected < 0:
            raise HTTPException(400, "Use a valid study context revision")
        record = self.record(principal)
        if (record["revision"] if record else 0) != expected:
            raise HTTPException(409, "Study context changed in another window. Reload before saving")

    def save(self, principal, expected, actor, resolved):
        current = self.record(principal)
        self.check_actor(current, actor)
        value = {key: item for key, item in (current or {}).items() if key not in ("id", "revision")}
        value.update(schemaVersion=1, nativeActor={"engine": "tutor", "id": actor.native_id}, selection=resolved)
        try:
            saved = self.vault.put(principal.subject, KIND, RECORD, value, expected)
        except RevisionConflict:
            raise HTTPException(409, "Study context changed in another window. Reload before saving") from None
        return {"revision": saved["revision"], "selection": resolved}
