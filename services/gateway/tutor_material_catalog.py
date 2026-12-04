"""Original grant-filtered catalog metadata, without opening/resuming a Book.

The native stores remain authorities. These projections do not fetch payloads,
index documents, resume generation, change selection or strengthen a metadata
fingerprint into a content hash. List APIs retain their original side effects.
"""
import asyncio
from fastapi import HTTPException
from material_resolution import metadata, digest


CATALOGS = {
    "reading-material": ("/api/reading/materials", "material_id"),
    "book": ("/api/books", "id"),
    "knowledge-base": ("/api/knowledge-bases", "id"),
}


def count(row, key):
    value = row.get(key)
    if type(value) is not int or value < 0:
        raise HTTPException(502, "The original material metadata was incomplete")
    return value


async def resolve_catalog_material(service, principal, pointer, cache):
    ref = pointer.reference
    workspace = await service.tutor_scope(principal, pointer.workspace, cache)
    path, id_field = CATALOGS[ref.kind]
    key = ("tutor-catalog", ref.kind, pointer.workspace.key)

    async def read_catalog():
        async with service.tutor_client(principal) as client:
            value = await metadata(client, path, {"dt_workspace": pointer.workspace.id}, shape=dict if ref.kind == "book" else list)
        rows = value.get("books") if ref.kind == "book" else value
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise HTTPException(502, "The original material catalogue was incomplete")
        return rows

    if key not in cache:
        cache[key] = asyncio.create_task(read_catalog())
    rows = await cache[key]
    matches = [row for row in rows if row.get(id_field) == ref.id]
    if not matches:
        raise HTTPException(404, "This native reference is unavailable")
    if len(matches) != 1:
        raise HTTPException(502, "The original material identity was ambiguous")
    row = matches[0]
    if ref.kind in ("reading-material", "book"):
        revision = count(row, "revision")
        if revision < 1:
            raise HTTPException(502, "The native material revision was incomplete")
        version = {"kind": "native-revision", "value": revision}
        if ref.kind == "reading-material":
            mime = row.get("mime")
            if not isinstance(mime, str) or len(mime) > 256:
                raise HTTPException(502, "The native media metadata was incomplete")
            detail = {"bytes": count(row, "byte_size"), "units": count(row, "unit_count"), "mediaType": mime}
        else:
            state = row.get("status")
            if not isinstance(state, str) or not 1 <= len(state) <= 64:
                raise HTTPException(502, "The native Book state was incomplete")
            detail = {"pages": count(row, "page_count"), "chapters": count(row, "chapter_count"), "state": state}
    else:
        if type(row.get("available")) is not bool or not isinstance(row.get("statistics"), dict):
            raise HTTPException(502, "The native Knowledge metadata was incomplete")
        state = row.get("status")
        if state is not None and (not isinstance(state, str) or len(state) > 64):
            raise HTTPException(502, "The native Knowledge state was incomplete")
        # Original structured ID is the authority, never a guessed name/role.
        fields = {key: row.get(key) for key in ("id", "status", "available", "statistics", "metadata")}
        version = {"kind": "native-metadata", "value": digest(fields)}
        detail = {"available": row["available"], "state": state}
    return {**pointer.to_payload(), "resolvedReference": ref.to_payload(), "resolvedWorkspace": workspace,
            "version": version, "metadata": detail, "availability": "registered"}
