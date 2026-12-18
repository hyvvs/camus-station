"""Explicit material working selection in the existing encrypted context record.

One authority/CAS revision; original stores/grants/content stay native. Reads
re-prove references, never repair snapshots. Navigation preserves the captured
selection but cannot silently attach it to a different conversation/workspace.
"""
import json
from fastapi import Depends, HTTPException, Request
from credential_vault import RevisionConflict
from material_resolution import digest, material_body
from merge_contracts.study_context import ContextError, NativePointer, ScopedResourceSelection
from study_context import KIND, RECORD


def pointer_of(proof):
    return {"reference": proof["reference"], "workspace": proof["workspace"]}


def identity_of(proof):
    return proof["resolvedReference"], proof["resolvedWorkspace"]


def equivalent(first, second):
    return json.dumps(first, sort_keys=True, separators=(",", ":")) == json.dumps(second, sort_keys=True, separators=(",", ":"))


class MaterialSelection:
    def __init__(self, app):
        self.app = app
        self.context = app.state.study_context
        self.resolver = app.state.material_resolution

    def stored(self, record):
        value = record.get("materials") if record else None
        if value is None:
            return None
        if not isinstance(value, dict) or set(value) != {"context", "selection", "snapshot"}:
            raise HTTPException(502, "The saved material selection is incomplete")
        try:
            context = NativePointer.from_payload(value["context"])
            selection = ScopedResourceSelection.from_payload(value["selection"])
        except ContextError:
            raise HTTPException(502, "The saved material selection is incomplete") from None
        snapshot = value["snapshot"]
        if not isinstance(snapshot, dict) or set(snapshot) != {"mode", "context", "references", "policy"}:
            raise HTTPException(502, "The saved material snapshot is incomplete")
        return context, selection, snapshot

    async def current(self, principal):
        # Reuses the existing verified owner-bound native context, including its
        # account-drift guard. A material error never becomes a General fallback.
        current = await self.context.read(principal)
        record = self.context.record(principal)
        if (record["revision"] if record else 0) != current["revision"]:
            raise HTTPException(409, "Study context changed. Reload before continuing")
        return current, record

    async def read(self, principal):
        current, record = await self.current(principal)
        stored = self.stored(record)
        result = {"revision": current["revision"], "materials": None}
        if stored is None:
            return result
        context, selection, snapshot = stored
        result["materials"] = {"context": context.to_payload(), "selection": selection.to_payload(), "appliesToCurrentContext": False}
        try:
            proof = await self.resolver.resolve(principal, context, selection)
            result["materials"]["appliesToCurrentContext"] = bool(current["selection"] and identity_of(proof["context"]) == identity_of(current["selection"]))
            result["materials"].update(status="changed" if not equivalent(proof, snapshot) else "verified", resolution=proof)
        except HTTPException as error:
            result["materials"].update(status="unavailable", code=error.status_code)
        latest = self.context.record(principal)
        if (latest["revision"] if latest else 0) != current["revision"]:
            raise HTTPException(409, "Study context changed. Reload before continuing")
        return result

    async def capture(self, principal, expected, context, selection):
        """Revalidate the exact tab intent before a consumer schedules a unit.

        The result identifies the source. It is neither a grant nor evidence of
        retrieval. Consumers must repeat the check before retry or delivery.
        """
        self.context.begin(principal, expected)
        current, record = await self.current(principal)
        if current["revision"] != expected:
            raise HTTPException(409, "The study view changed. Review materials before continuing")
        stored = self.stored(record)
        if not stored or not current["selection"] or context is None:
            raise HTTPException(409, "Choose materials for the current study view first")
        saved_context, saved_selection, snapshot = stored
        if context != saved_context or selection != saved_selection:
            raise HTTPException(409, "Review the selected materials for this study view")
        proof = await self.resolver.resolve(principal, context, selection)
        self.context.begin(principal, expected)
        if identity_of(proof["context"]) != identity_of(current["selection"]):
            raise HTTPException(409, "The materials belong to a different study view")
        if not equivalent(proof, snapshot):
            raise HTTPException(409, "A selected source changed. Review this edition before continuing")
        sources = []
        for source in proof["references"]:
            # Partition by the authenticated owner and the resolved native
            # identity. A name or byte digest alone must never join two grants.
            reference, workspace = identity_of(source)
            source_id = digest(["source-v1", principal.subject, record["nativeActor"], reference, workspace])
            version = source["version"]
            sources.append({
                "sourceId": source_id,
                "reference": reference,
                "workspace": workspace,
                "version": version,
                "versionId": digest(["edition-v1", source_id, version]),
                "versionStrength": {"native-metadata": "metadata-only", "native-revision": "revision",
                                    "sha256": "content-hash"}[version["kind"]],
            })
        return {"revision": expected, "context": context.to_payload(), "policy": proof["policy"],
                "sources": sources, "contentTransferred": False}

    async def prepare(self, principal, expected, context, selection):
        self.context.begin(principal, expected)
        current, record = await self.current(principal)
        if current["revision"] != expected:
            raise HTTPException(409, "Study context changed. Reload before saving")
        self.stored(record)  # An older writer cannot discard unknown material structure.
        if context is None or current["selection"] is None:
            raise HTTPException(409, "Choose the native study context before selecting materials")
        proof = await self.resolver.resolve(principal, context, selection)
        if identity_of(proof["context"]) != identity_of(current["selection"]):
            raise HTTPException(409, "The selected materials belong to a different study view")
        return {"context": context.to_payload(), "selection": selection.to_payload(), "snapshot": proof}

    def save(self, principal, expected, prepared):
        self.context.begin(principal, expected)
        record = self.context.record(principal)
        if record is None:
            raise HTTPException(409, "Choose the native study context before selecting materials")
        value = {key: item for key, item in record.items() if key not in ("id", "revision")}
        value["materials"] = prepared
        # Retain the vault limit and room for subsequent native navigation.
        if len(json.dumps(value, separators=(",", ":")).encode()) > 2 * 1024 * 1024 - 16384:
            raise HTTPException(413, "This material selection is too large to save. Choose fewer references")
        try:
            saved = self.context.vault.put(principal.subject, KIND, RECORD, value, expected)
        except RevisionConflict:
            raise HTTPException(409, "Study context changed. Reload before saving") from None
        return {"revision": saved["revision"], "materials": {"context": prepared["context"], "selection": prepared["selection"], "status": "verified", "appliesToCurrentContext": True, "resolution": prepared["snapshot"]}}


def register_material_selection(app, read_dependency, write_dependency, enabled, still_current):
    service = MaterialSelection(app)
    app.state.material_selection = service

    @app.get("/gateway/study-context/materials")
    async def read_materials(request: Request, principal=Depends(read_dependency)):
        enabled(principal)
        result = await service.read(principal)
        still_current(request, principal)
        return result

    @app.post("/gateway/study-context/materials/capture")
    async def capture_materials(request: Request, principal=Depends(write_dependency)):
        enabled(principal)
        context, selection, revision = await material_body(request, with_revision=True)
        result = await service.capture(principal, revision, context, selection)
        still_current(request, principal)
        return result

    @app.post("/gateway/study-context/materials/select")
    async def select_materials(request: Request, principal=Depends(write_dependency)):
        enabled(principal)
        context, selection, revision = await material_body(request, with_revision=True)
        prepared = await service.prepare(principal, revision, context, selection)
        still_current(request, principal)
        return service.save(principal, revision, prepared)
