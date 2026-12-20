"""Owner-private citation locators. Opening a citation never renews model access."""
import re
from urllib.parse import unquote

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from credential_vault import RevisionConflict
from material_resolution import digest, segment
from merge_contracts.study_context import ContextError, NativePointer
from source_access import inspect_source, reference, vault
from study_evidence import require

KIND = "study-citation"


def span(origin, start, length):
    require(type(start) is int and type(length) is int and length > 0
            and 0 <= start and start + length <= origin["length"])
    return dict(origin=origin, offset=start, length=length)


def save(service, principal, key, value):
    store = vault(service)
    try:
        store.put(principal.owner_id, KIND, key, value, 0)
    except RevisionConflict:
        # Repeated claims share one record. Never reassign an old address.
        old = store.get(principal.owner_id, KIND, key)
        require(old and old == dict(value, id=key, revision=old["revision"]))


def chat_link(service, principal, recipient, context, item, hit, claim):
    origin = reference(context, item["pointer"], item["identity"], item, hit)
    entry = span(origin, claim["start"] - hit["start"], len(claim["excerpt"]))
    value = dict(target=digest(recipient.to_payload()), claim=entry)
    key = digest(["chat-citation-v1", principal.owner_id, value])
    save(service, principal, key, value)
    # Native Markdown exports preserve the fragment, but lose the current
    # conversation. Keep that mapping owner-private and recheck both ends.
    from study_trace import remember
    target = dict(recipient=recipient.to_payload(), key=key)
    remember(service, principal, dict(target=target), chat_key=key)
    return f" · [View source](#camus-source-{key})"


def lesson_key(recipient):
    return digest(["lesson-citations-v1", recipient.to_payload()])


def scene_stamp(scene):
    # Opening, reordering or renaming a lesson can update native timestamps.
    return digest([scene.get(k) for k in ("id", "type", "content", "actions", "title")])


def lesson_stamp(doc):
    stage, outline = doc["stage"], doc.get("outline") or {}
    return digest([stage.get("description"), outline.get("producerRef"), outline.get("outlines"),
                   sorted(scene["id"] for scene in doc["scenes"])])


def save_lesson_sources(service, principal, doc, snapshot, selection, options, spans, relation=None):
    from source_discussion import pointer
    recipient = pointer(doc["stage"]["id"])
    paired = isinstance(snapshot, tuple)
    sources = []
    scenes = doc["scenes"]
    require(len(scenes) == len(spans) + 1 and scenes[-1]["type"] == "quiz")
    for i, (start, length, *_) in enumerate(spans):
        # A section lesson may cite the same edition on several slides.
        index = options["synthesis"][i]["source"] if "synthesis" in options else (i if paired else 0)
        proof = snapshot[index] if paired else snapshot
        ref = selection.references[index]
        item = options["items"][i] if paired else options
        origin = reference(proof["context"], ref.to_payload(), digest(dict(proof, revision=0)),
                           item, item["citation"])
        sources.append(dict(span(origin, start, length), scene=scenes[i]["id"],
                            stamp=scene_stamp(scenes[i])))
    save(service, principal, lesson_key(recipient),
         dict(claims=sources, quiz=scenes[-1]["id"], quizStamp=scene_stamp(scenes[-1]),
              stamp=lesson_stamp(doc), relation=relation))


async def lesson_state(service, principal, recipient, saved, *, native_export=False, review_quiz=None):
    async with service.resolver.classroom_client(principal) as client:
        response = await client.get("/api/stages/" + segment(recipient.reference.id))
        require(response.status_code == 200)
        doc = response.json()
    require(doc["stage"]["id"] == recipient.reference.id and isinstance(doc["scenes"], list))
    by_id = {scene["id"]: scene_stamp(scene) for scene in doc["scenes"]}
    require(len(by_id) == len(doc["scenes"]))

    def status(key, stamp):
        if key not in by_id:
            return "removed"
        return "unchanged" if by_id[key] == stamp else "edited"

    state = dict(passages=[status(c["scene"], c["stamp"]) for c in saved["claims"]],
                 quiz=status(saved["quiz"], saved["quizStamp"]), relation=saved["relation"])
    if review_quiz is not None:
        require(state["quiz"] == "unchanged" and lesson_stamp(doc) == saved["stamp"]
                and all(v == "unchanged" for v in state["passages"]))
        scene = next(scene for scene in doc["scenes"] if scene["id"] == saved["quiz"])
        review_quiz(scene)
        return state
    from study_trace import recent
    discussions = recent(service, principal, recipient)
    if discussions:
        state["discussions"] = discussions
    if native_export:
        # The native editor hydrates legacy slides with schemaVersion 1.
        # Derive that single additional fingerprint from the authorized
        # document. Never trust a client-supplied migration or edit.
        stamps = {}
        for scene in doc["scenes"]:
            content = scene.get("content")
            if (scene.get("type") == "slide" and isinstance(content, dict)
                    and "schemaVersion" not in content):
                stamps[scene["id"]] = scene_stamp(dict(scene, content=dict(content, schemaVersion=1)))
        state["hydrated"] = stamps
    if lesson_stamp(doc) != saved["stamp"]:
        state["changed"] = True
    return state


def context_window(text, start, end, size=180):
    """Indicate clipped context without modifying either edge of the exact quote."""
    before, after = text[max(0,start-size):start], text[end:end+size]
    if start > len(before):
        before = "… " + re.sub(r"^\S{1,32}\s+", "", before)
    if end + len(after) < len(text):
        after = re.sub(r"\s+\S{1,32}$", "", after) + " …"
    return before, after


def reading_menu(page, options):
    """Expose only one-hop routes returned by the native verification."""
    links = page.get("reading", [])
    require(isinstance(links,list) and len(links) <= 6)
    routes = {}
    anchor = options["citation"]["page"]
    for entry in links:
        require(isinstance(entry,dict))
        n, kind = entry.get("page"), entry.get("kind")
        require(type(n) is int and options["first"] <= n <= options["last"] and n != anchor)
        if kind == "heading":
            label = entry.get("label")
            require(isinstance(label,str) and re.fullmatch(
                r"(?:Chapter|Part|Appendix|Section) (?:[A-Z]|[0-9]{1,6}(?:\.[0-9]{1,5}){0,5})",label))
            routes[n] = dict(page=n, kind=kind, label=label)
        else:
            require((kind,n-anchor) in (("previous",-1),("next",1)))
            routes.setdefault(n,dict(page=n,kind=kind))
    return list(routes.values())


def page_descriptor(page):
    return {k:page[k] for k in ("page","heading","label","method","location","unit") if k in page}


async def nearby(service, principal, row, pointer, options, routes, n, guard, verify):
    from document_jobs import dispatch
    link = next((route for route in routes if route["page"] == n), None)
    require(link)
    params = {k:options[k] for k in ("first","last","sha256")}
    result = await dispatch(service,principal,row,pointer,"page",dict(params,page=n),guard)
    require(result.get("sha256") == params["sha256"] and result.get("page")==n
            and isinstance(result.get("text"),str) and result["text"].strip())
    text = result["text"]
    start = max(0,len(text)-960) if link["kind"]=="previous" else 0
    end = min(start+960,len(text))
    # Revalidate the anchor and its specific link after reading the destination.
    links = await verify()
    require(link in reading_menu(dict(reading=links),options))
    return dict(page=page_descriptor(result), kind=link["kind"], start=start,
                text=text[start:end], clippedStart=start>0, clippedEnd=end<len(text))


async def original(service, principal, claim, guard, reading=None):
    origin = claim["origin"]
    _, row, options, page, selection, verify = await inspect_source(service, principal, origin, guard)
    hit = options["citation"]
    start, length = claim["offset"], claim["length"]
    span(origin, start, length)
    excerpt = hit["quote"][start:start + length]
    offset = hit["start"] + start
    end = offset + length
    pointer = selection.references[0]
    meta = row["metadata"]
    pdf = (meta.get("mediaType", "").split(";")[0].lower() == "application/pdf"
           if pointer.reference.kind == "reading-material" else not meta.get("documentFormat"))
    item = dict(pointer=pointer.to_payload(), type="PDF" if pdf else "document", raw=True)
    if pointer.reference.kind in ("book", "reading-material"):
        from tutor_material_catalog import CATALOGS, catalog_rows
        kind = pointer.reference.kind
        rows = await catalog_rows(service.resolver, principal, pointer.workspace, kind, {})
        matches = [r for r in rows if r.get(CATALOGS[kind][1]) == pointer.reference.id]
        require(len(matches) == 1 and matches[0].get("revision") == row["version"]["value"])
        material = matches[0]
        name = material.get("title") or material.get("filename")
        if isinstance(name, str):
            item["name"] = name[:512]
        if material.get("extractor") == "configured-stt":
            item["recording"] = True
        item["raw"] = bool(material.get("has_raw_view") or item.get("recording"))
    if pointer.reference.kind == "knowledge-document":
        from knowledge_document import resolve_member
        path, version = await resolve_member(service.resolver, principal, pointer, {}, download=True)
        require(version == row["version"]["value"])
        base, _, name = path.removeprefix("/api/knowledge-bases/").partition("/files/")
        item.update(base=unquote(base), name=unquote(name))
    # Limit the preview to the approved unit. Never expose the entire native response.
    routes = reading_menu(page, options)
    expanded = reading is not None
    if expanded:
        require(reading["edition"]==options["sha256"])
    before, after = context_window(page["text"],offset,end,960 if expanded else 180)
    value = dict(item=item, page=page_descriptor(page), edition=options["sha256"], start=offset,
                 before=before, excerpt=excerpt, after=after)
    if routes:
        value["reading"] = routes
    if offset>180 or end+180<len(page["text"]):
        value["expandable"] = True
    if expanded and reading["page"] != hit["page"]:
        value["nearby"] = await nearby(service,principal,row,pointer,options,routes,
                                      reading["page"],guard,verify)
    return value


async def lookup(service, principal, data, guard, reading=None):
    if isinstance(data, dict) and set(data) == {"reference"}:
        from study_trace import reopen
        await guard()
        return await reopen(service, principal, data["reference"], guard, reading)
    require(isinstance(data, dict) and "recipient" in data, 400)
    recipient = NativePointer.from_payload(data["recipient"])
    kind = (recipient.reference.engine, recipient.reference.kind)
    store = vault(service)
    await guard()
    if kind == ("tutor", "conversation"):
        key = data.get("key")
        require(set(data) == {"recipient", "key"} and isinstance(key, str)
                and re.fullmatch("[a-f0-9]{64}", key), 400)
        saved = store.get(principal.owner_id, KIND, key)
        require(saved and saved["target"] == digest(recipient.to_payload()), 404)
        destination = await service.resolver.context(principal, recipient, {})
        value = await original(service, principal, saved["claim"], guard, reading)
        require(await service.resolver.context(principal, recipient, {}) == destination)
        return value

    require(kind == ("classroom", "stage") and recipient.workspace is None
            and set(data) in ({"recipient"}, {"recipient", "index"}), 400)
    saved = store.get(principal.owner_id, KIND, lesson_key(recipient))
    require(saved, 404)
    state = await lesson_state(service, principal, recipient, saved)
    if "index" not in data:
        require(reading is None)
        return state
    index = data["index"]
    require(type(index) is int and 0 <= index < len(saved["claims"]), 400)
    value = await original(service, principal, saved["claims"][index], guard, reading)
    require(await lesson_state(service, principal, recipient, saved) == state)
    return dict(value, lesson=state)


def register(app, service, write_dependency, enabled, still_current):
    from study_trace import register as register_trace
    register_trace(app, service, write_dependency, enabled, still_current)

    @app.post("/gateway/study-context/materials/citation")
    async def open_citation(request: Request, principal=Depends(write_dependency)):
        enabled(principal)

        async def guard():
            still_current(request, principal)
            require(not await request.is_disconnected())

        try:
            result = await lookup(service, principal, await request.json(), guard)
            await guard()
        except (HTTPException, ContextError, ValueError, TypeError, KeyError, AttributeError, httpx.HTTPError):
            raise HTTPException(409, "Check access to the saved work and its original edition, then retry.",
                                headers={"Cache-Control":"no-store"}) from None
        return JSONResponse(result, headers={"Cache-Control":"no-store"})
