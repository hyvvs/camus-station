"""Short-lived access to connected Knowledge. No local index or saved passage."""
from collections import OrderedDict
import re
import secrets
from time import monotonic

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
import httpx

from knowledge_document import authorized_base
from material_resolution import digest, material_body
from material_selection import identity_of
from source_turn import checked_generation, route
from study_evidence import require


FIELDS = {
    "open": set(), "close": {"access"}, "check": {"access"},
    "search": {"access", "query"},
    "review": {"access", "query", "hit", "question", "engine"},
    "generate": {"access", "query", "hit", "question", "engine", "ticket"},
}
HEX = re.compile("[0-9a-f]{64}")
KINDS = {"obsidian", "marginnote4", "linked", "weknora", "ima", "kiwix", "lightrag_server"}


async def native(service, principal, pointer, **options):
    async with service.resolver.tutor_client(principal) as client:
        response = await client.post("/internal/camus/connected", timeout=42,
            headers={"X-Gateway-Internal-Secret": service.resolver.config.internal_secret},
            params={"dt_workspace": pointer.workspace.id},
            json=dict(ref=pointer.reference.id, **options))
    if response.status_code != 200:
        raise HTTPException(503 if response.status_code >= 500 else 409,
                            "Reopen the source and check its connection.")
    return response.json()


def project(data):
    rows = data.get("hits")
    require(isinstance(rows, list) and len(rows) <= 8)
    hits = []
    for row in rows:
        key, title, text = row["id"], row["title"], row["text"]
        require(HEX.fullmatch(key) and isinstance(title, str) and len(title) <= 140
                and isinstance(text, str) and text.strip() and len(text) <= 1400)
        hits.append(dict(id=key, title=title, text=text))
    require(len({hit["id"] for hit in hits}) == len(hits))
    return dict(hits=hits, referencesOnly=data.get("referencesOnly") is True)


class Connections:
    """Keep only digests, times and opaque identifiers. Losing a worker ends its grants."""
    def __init__(self):
        self.grants = OrderedDict()

    async def perform(self, service, principal, action, args, current):
        context, selection, revision, doc = args
        require(isinstance(doc, dict) and set(doc) == FIELDS[action]
                and all(isinstance(v, str) and 0 < len(v) <= 1000 for v in doc.values()), 400)
        require(context and len(selection.references) == 1, 400)
        pointer, = selection.references
        owner = digest([principal.session_hash, principal.owner_id, revision, context.to_payload(),
                        selection.mode, pointer.to_payload()])
        access = doc.get("access")
        lease = self.grants.get(access)
        if access:
            require(lease and lease["owner"] == owner)
            if action == "close":
                del self.grants[access]
                return {"closed": True}

        def active():
            require(lease and self.grants.get(access) is lease and lease["until"] > monotonic())
            service.context.begin(principal, revision)

        async def verify():
            await current()
            if access:
                active()
            service.context.begin(principal, revision)
            actor, scope = await service.context.resolver.resolve(principal, context.reference, None)
            service.context.check_actor(service.context.record(principal), actor)
            proof = await authorized_base(service, principal, context, selection)
            require(identity_of(proof["context"]) == identity_of(scope))
            info = await native(service, principal, pointer)
            require(HEX.fullmatch(info["revision"]))
            binding = digest([actor.native_id, proof, info])
            if access:
                active()
                require(lease["binding"] == binding)
            await current()
            return binding, info

        try:
            binding, info = await verify()
            if action == "open":
                if info["kind"] not in KINDS or info["searchable"] is not True:
                    return {"available": False, "agent": info["kind"] == "subagent"}
                while len(self.grants) >= 128:
                    self.grants.popitem(last=False)
                access = secrets.token_hex(32)
                self.grants[access] = dict(owner=owner, binding=binding, until=monotonic()+300)
                return dict(available=True, access=access, local=info["kind"] in {"obsidian","marginnote4"})
            if action == "check":
                return {"available": True}

            query = doc["query"].strip()
            require(0 < len(query) <= 500, 400)
            if action == "search":
                lease.pop("review", None)
                lease.pop("results", None)
                lease["sequence"] = secrets.token_hex(16)
            sequence = lease.get("sequence")

            async def guard():
                await verify()
                active()
                require(sequence and sequence == lease.get("sequence"))

            async def search():
                active()
                data = await native(service, principal, pointer, revision=info["revision"], query=query)
                require(all(data.get(key) == value for key, value in info.items()))
                await guard()
                return project(data)

            if action == "search":
                result = await search()
                lease["results"] = {hit["id"]: digest([query, hit]) for hit in result["hits"]}
                return result

            engine, question, key = doc["engine"], doc["question"].strip(), doc["hit"]
            require(engine in {"tutor", "classroom"} and question and HEX.fullmatch(key), 400)
            expected = lease.get("results", {}).get(key)
            require(expected)
            model = await route(service, principal, engine)
            await guard()
            intent = digest([sequence, expected, query, engine, question, model["stamp"]])
            if action == "review":
                ticket = secrets.token_hex(32)
                lease["review"] = digest([ticket, intent])
                return dict(ticket=ticket, model=model["model"], provider=model["provider"])
            require(lease.pop("review", None) == digest([doc["ticket"], intent]))

            async def reopen():
                found = await search()
                row = next((item for item in found["hits"] if item["id"] == key), None)
                require(row and digest([query, row]) == expected)
                return row["text"]

            quote = await reopen()
            result = await checked_generation(service, principal, engine, model,
                dict(question=question, mode="sources-only"), dict(start=0, quote=quote), guard)
            await reopen()
            await guard()
            return dict(result, hit=key)
        except Exception:
            if access and self.grants.get(access) is lease:
                self.grants.pop(access, None)
            raise


def register(app, service, write_dependency, enabled, still_current):
    connections = Connections()

    @app.post("/gateway/study-context/materials/library/connected/{action}")
    async def connected(request: Request, action: str, principal=Depends(write_dependency)):
        enabled(principal)
        require(action in FIELDS, 404)
        args = await material_body(request, with_revision=True, with_document=True)

        async def current():
            still_current(request, principal)
            require(not await request.is_disconnected())

        try:
            value = await connections.perform(service, principal, action, args, current)
            await current()
        except (ValueError, KeyError, TypeError, AttributeError, httpx.HTTPError):
            raise HTTPException(503, "Reconnect the Knowledge source and retry.") from None
        return JSONResponse(value, headers={"Cache-Control":"private, no-store"})
