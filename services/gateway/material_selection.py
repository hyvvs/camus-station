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

    async def capture(self, principal, expected, context, selection, *, metadata=False):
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
        return self.describe(principal, record["nativeActor"], expected, context, proof, metadata)

    async def library_capture(self, principal, expected, context, selection, *, metadata=False):
        """One explicitly opened library item, independent of chat attachments.

        No implicit resources, transcript access or mutation of the resume target.
        Only the document reader can consume this proof.
        """
        return await self.single_source(principal, expected, context, selection, metadata)

    async def turn_capture(self, principal, expected, context, selection, *, metadata=False):
        """One deliberately submitted source. Do not copy or overwrite a chat's saved selection."""
        proof = await self.single_source(principal, expected, context, selection, metadata)
        return {**proof, "intent":"single-turn"}

    async def single_source(self, principal, expected, context, selection, metadata):
        if (context is None or context.workspace is not None or
                (context.reference.engine, context.reference.kind) != ("tutor", "workspace") or
                selection.mode != "selected" or len(selection.references) != 1):
            raise HTTPException(400, "Choose one source within a library workspace")
        pointer = selection.references[0]
        pair = pointer.reference.engine, pointer.reference.kind
        if not ((pair in {("tutor", "file"), ("tutor", "reading-material"), ("tutor", "book"), ("tutor", "notebook"),
                           ("tutor", "knowledge-document")} and pointer.workspace == context.reference)
                or (pair in {("classroom", "material"), ("classroom", "stage")} and pointer.workspace is None)):
            raise HTTPException(400, "The original must be available in this library")
        self.context.begin(principal, expected)
        actor, scope = await self.context.resolver.resolve(principal, context.reference, None)
        self.context.check_actor(self.context.record(principal), actor)
        proof = await self.resolver.resolve(principal, context, selection)
        self.context.begin(principal, expected)
        if (identity_of(scope) != identity_of(proof["context"]) or
                (pair[0] == "tutor" and proof["references"][0]["resolvedWorkspace"] != scope["resolvedWorkspace"])):
            raise HTTPException(409, "Your library workspace changed")
        binding = {"engine": "tutor", "id": actor.native_id}
        return self.describe(principal, binding, expected, context, proof, metadata)

    @staticmethod
    def describe(principal, actor, expected, context, proof, metadata):
        sources = []
        for source in proof["references"]:
            # Partition by the authenticated owner and the resolved native
            # identity. A name or byte digest alone must never join two grants.
            reference, workspace = identity_of(source)
            source_id = digest(["source-v1", principal.subject, actor, reference, workspace])
            version = source["version"]
            sources.append({
                **({"metadata": source.get("metadata", {})} if metadata else {}),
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
    from document_jobs import register_documents
    register_documents(app, service, write_dependency, enabled, still_current)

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
