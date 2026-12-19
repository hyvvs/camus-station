"""Read only explicitly selected originals in registered Knowledge bases."""
import math
import re

from fastapi import HTTPException
from material_resolution import digest, document_format, metadata, segment


def safe_part(value):
    return (isinstance(value, str) and 0 < len(value) <= 4096 and value == value.strip()
            and value not in (".", "..") and not re.search(r"[/\\\x00-\x1f\x7f]", value))


def unique(rows):
    if not rows:
        raise HTTPException(404, "This Knowledge source is no longer available")
    if len(rows) != 1:
        raise HTTPException(409, "This Knowledge source is ambiguous")
    return rows[0]


def member_key(base, name):
    return digest(base) + "." + digest(name)


async def members(resolver, principal, workspace, base):
    if not safe_part(base):
        raise HTTPException(404, "Choose a registered Knowledge base")
    async with resolver.tutor_client(principal) as client:
        value = await metadata(client, "/api/knowledge-bases/" + segment(base) + "/files",
                               {"dt_workspace": workspace.id})
    files = value.get("files")
    if not isinstance(files, list) or not all(isinstance(row, dict) for row in files):
        raise HTTPException(502, "The Knowledge file list was incomplete")
    return [row for row in files if row.get("type") == "file" and isinstance(row.get("name"), str)
            and all(safe_part(part) for part in row["name"].split("/"))]


async def resolve_member(resolver, principal, pointer, cache, *, download=False):
    """Only build download routes from names returned by the authorized native listing."""
    from tutor_material_catalog import catalog_rows
    workspace = await resolver.tutor_scope(principal, pointer.workspace, cache)
    ref = pointer.reference
    if not re.fullmatch(r"[a-f0-9]{64}\.[a-f0-9]{64}", ref.id):
        raise HTTPException(404, "Choose a Knowledge document")
    rows = await catalog_rows(resolver, principal, pointer.workspace, "knowledge-base", cache)
    base = unique([row for row in rows if digest(row.get("id")) == ref.id[:64]])
    if base.get("available") is not True:
        raise HTTPException(403, "Check access to this Knowledge base")
    base_id = base["id"]
    key = ("knowledge-files", pointer.workspace.key, base_id)
    if key not in cache:
        import asyncio
        cache[key] = asyncio.create_task(members(resolver, principal, pointer.workspace, base_id))
    file = unique([f for f in await cache[key] if member_key(base_id, f["name"]) == ref.id])
    name, size, modified = file["name"], file.get("size"), file.get("modified")
    if type(size) is not int or size < 0 or type(modified) not in (int, float) or not math.isfinite(modified):
        raise HTTPException(502, "The Knowledge document metadata was incomplete")
    # Other documents in this base may change without replacing the selected original.
    version = digest(["knowledge-file-v1", ref.id, size, modified])
    if download:
        return ("/api/knowledge-bases/" + segment(base_id) + "/files/" +
                "/".join(segment(part) for part in name.split("/")), version)
    return {**pointer.to_payload(), "resolvedReference": ref.to_payload(), "resolvedWorkspace": workspace,
            "version": {"kind": "native-metadata", "value": version},
            "metadata": {"bytes": size, **document_format({"filename": name})}, "availability": "registered"}


async def authorized_base(service, principal, context, selection):
    if (context is None or context.workspace is not None or
            (context.reference.engine, context.reference.kind) != ("tutor", "workspace") or
            selection.mode != "selected" or len(selection.references) != 1):
        raise HTTPException(400, "Choose one Knowledge base in this workspace")
    pointer = selection.references[0]
    ref = pointer.reference
    if pointer.workspace != context.reference or (ref.engine, ref.kind) != ("tutor", "knowledge-base"):
        raise HTTPException(400, "Choose one Knowledge base in this workspace")

    result = await service.resolver.resolve(principal, context, selection)
    base = result["references"][0]
    if (base["metadata"]["available"] is not True or
            result["context"]["resolvedWorkspace"] != base["resolvedWorkspace"]):
        raise HTTPException(403, "Check access to this Knowledge base")
    return result


async def list_originals(service, principal, context, selection):
    async def current():
        return await authorized_base(service, principal, context, selection)

    before = await current()
    pointer = selection.references[0]
    ref = pointer.reference
    files = await members(service.resolver, principal, pointer.workspace, ref.id)
    if await current() != before:
        raise HTTPException(409, "Reopen the updated Knowledge base")
    result = [{"id": member_key(ref.id, f["name"]), "name": f["name"]} for f in files]
    if len({f["id"] for f in result}) != len(result):
        raise HTTPException(409, "The Knowledge file list was ambiguous")
    return {"files": result}
