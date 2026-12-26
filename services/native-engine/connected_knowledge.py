"""Read a registered connected source in place. No defaults or indexing."""
import asyncio
from contextlib import closing
import hmac
import json
import os
from pathlib import Path
import sqlite3

from fastapi import HTTPException

# These are the pinned engine names. Never dispatch an unknown engine or
# run a subagent through a document-search grant.
PIPELINES = {
    "weknora": {"weknora"}, "ima": {"ima"}, "kiwix": {"kiwix"},
    "lightrag_server": {"lightrag-server"},
    "linked": {"lightrag", "llamaindex", "graphrag"},
}
LOCAL = {"obsidian", "marginnote4"}


def stamp(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hmac.digest(os.environ["GATEWAY_INTERNAL_SECRET"].encode(), payload.encode(), "sha256").hex()


def binding(ref, *, audit=False):
    from deeptutor.multi_user.knowledge_access import resolve_kb, resolve_for_rag, manager_for_resource
    from deeptutor.knowledge.kb_types import is_connected_kb
    resource = resolve_for_rag(ref) if audit else resolve_kb(ref)
    if not resource or resource.id != ref:
        raise ValueError()
    manager = manager_for_resource(resource)
    entry = manager._load_config().get("knowledge_bases", {}).get(resource.name)
    if not isinstance(entry, dict):
        raise ValueError()
    kind = entry.get("type") if is_connected_kb(entry) else "managed"
    engine = entry.get("rag_provider")
    searchable = kind in LOCAL or engine in PIPELINES.get(kind, set())
    revision = stamp([ref, str(resource.base_dir), resource.assigned, resource.read_only, entry])
    return dict(kind=kind, searchable=searchable, revision=revision), resource, entry


def local_results(name, entry, query):
    if entry["type"] == "obsidian":
        from deeptutor.capabilities.obsidian.vault import _iter_markdown, _read_text, split_frontmatter
        root = Path(entry["vault_path"])
        if not root.is_absolute() or not root.is_dir():
            raise ValueError()
        results = []
        root = root.resolve(strict=True)
        for path in _iter_markdown(root):
            resolved = path.resolve(strict=True)
            if resolved != path or not resolved.is_file():
                continue
            _, body = split_frontmatter(_read_text(resolved))
            index = body.casefold().find(query.casefold())
            if index < 0 and query.casefold() not in path.stem.casefold():
                continue
            start = max(0, index-240)
            results.append(dict(id=str(path.relative_to(root)), title=path.stem,
                                content=body[start:start+1400], version=stamp(body)))
            if len(results) >= 8:
                break
        return results

    from deeptutor.capabilities.marginnote4.store import MarginNoteStore, resolve_db_path

    class ExistingStore(MarginNoteStore):
        # The native constructor performs a schema upgrade. A lookup must
        # only read an existing paired database and leave its schema intact.
        def __init__(self):
            self.db_path = resolve_db_path(name, metadata=entry)

        def _connect(self):
            db = sqlite3.connect(self.db_path.resolve(strict=True).as_uri()+"?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            return closing(db)

    return [dict(id=row["object_id"], title=row["title"] or row["document_title"],
                 content=row["snippet"], version=row["updated_at"])
            for row in ExistingStore().search(query, limit=8)]


async def retrieve(ref, resource, entry, query):
    if entry["type"] in LOCAL:
        return await asyncio.to_thread(local_results, resource.name, entry, query)
    from deeptutor.tools.rag_tool import rag_search
    provider = entry["rag_provider"]
    # resource was resolved and audited under the request workspace. Pin
    # both the native manager root and engine. Never retry another binding.
    result = await rag_search(query, resource.name, provider=provider,
                              kb_base_dir=str(resource.base_dir), rewrite=False, top_k=8)
    if result.get("provider") != provider or result.get("error_type") or result.get("needs_reindex"):
        raise ValueError()
    return result.get("sources") or []


def excerpts(rows):
    if not isinstance(rows, list):
        raise ValueError()
    seen, hits = set(), []
    for row in rows[:32]:
        if not isinstance(row, dict):
            continue
        text = row.get("content")
        origin = row.get("chunk_id") or row.get("id") or row.get("file_path") or row.get("source")
        if not isinstance(text, str) or not text.strip() or not origin:
            continue
        title = row.get("title")
        title = " ".join(title.split())[:140] if isinstance(title, str) else ""
        if "://" in title or "/" in title or "\\" in title:
            title = ""
        key = stamp([origin, row.get("version"), title, text])
        if key not in seen:
            hits.append(dict(id=key, title=title, text=text.strip()[:1400]))
            seen.add(key)
        if len(hits) == 8:
            break
    return dict(hits=hits, referencesOnly=bool(rows and not hits))


async def connected(body):
    """The enclosing route requires internal and native learning access."""
    try:
        if not isinstance(body, dict) or set(body) not in ({"ref"}, {"ref", "revision", "query"}):
            raise ValueError()
        ref = body["ref"]
        if not isinstance(ref, str) or not ref.strip() or len(ref) > 1024:
            raise ValueError()
        info, resource, entry = binding(ref, audit="query" in body)
        if "query" not in body:
            return info
        query = body["query"]
        if not info["searchable"] or info["revision"] != body["revision"]:
            raise ValueError()
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 500 or len(query) > 500:
            raise ValueError()
    except Exception:
        raise HTTPException(403, "Reopen the registered Knowledge source.") from None
    try:
        async with asyncio.timeout(35):
            rows = await retrieve(ref, resource, entry, query.strip())
            result = excerpts(rows)
    except Exception:
        raise HTTPException(503, "This connection could not return passages.") from None
    try:
        if binding(ref)[0] != info:
            raise ValueError()
    except Exception:
        raise HTTPException(409, "Access or connection changed during the search.") from None
    return dict(info, **result)
