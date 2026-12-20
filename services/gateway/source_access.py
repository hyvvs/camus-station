"""Owner-scoped source permissions. Persist locators, never document text or model keys."""
from credential_vault import RevisionConflict
from fastapi import HTTPException
from material_resolution import digest
from merge_contracts.study_context import NativePointer, ScopedResourceSelection
from source_turn import route
from study_evidence import require


def vault(service):
    return service.app.state.connection_vault


def tag(recipient):
    return digest(["study-permission-v1", recipient.to_payload()])


def permission(service, principal, recipient):
    return vault(service).get(principal.owner_id, "study-permission", tag(recipient))


def remove(service, principal, recipient, grant):
    if grant:
        try:
            vault(service).delete(principal.owner_id,"study-permission",tag(recipient),grant["revision"])
        except RevisionConflict:
            raise HTTPException(409,"The saved passage changed. Review access again.") from None


def remember(service,principal,recipient,snapshot,selection,options,model,marker,prior=None):
    values = locator(snapshot, selection, options, model, marker)
    try:
        return vault(service).put(principal.owner_id,"study-permission",tag(recipient),values,
                                  prior["revision"] if prior else 0)
    except RevisionConflict:
        raise HTTPException(409,"The saved passage changed. Review access again.") from None


async def restore(service,principal,recipient,marker,guard):
    """Reacquire native access for this login. The stored record alone grants nothing."""
    saved = permission(service,principal,recipient)
    require(saved and saved["marker"]==digest(marker))
    async def current():
        await guard()
        require(permission(service,principal,recipient)==saved)

    return await reopen(service, principal, recipient, saved, current)


def locator(snapshot, selection, options, model, marker):
    if isinstance(snapshot, tuple):
        require(len(snapshot) == len(selection.references) == len(options["items"]) == 2)
        members = []
        for proof, pointer, item in zip(snapshot, selection.references, options["items"]):
            single = ScopedResourceSelection.from_payload({"mode":"selected","references":[pointer.to_payload()]})
            members.append(locator(proof, single, dict(item, mode="sources-only"), model, marker))
        return dict(marker=digest(marker), stamp=model["stamp"], members=members)
    return dict(reference(snapshot["context"],selection.references[0].to_payload(),
                          digest(dict(snapshot,revision=0)),options,options["citation"]),
                marker=digest(marker),stamp=model["stamp"],mode=options["mode"])


def reference(context, source, identity, options, citation):
    """The location alone grants neither read nor inference access."""
    return dict(context=context,source=source,identity=identity,
                sha256=options["sha256"],first=options["first"],last=options["last"],
                location={k:citation[k] for k in ("citationId","page","start")},
                length=len(citation["quote"]),quoteHash=digest(citation["quote"]))


async def reopen(service, principal, recipient, saved, guard):
    if "members" in saved:
        members = saved["members"]
        require(recipient.reference.engine == "classroom" and len(members) == 2 and
                all("members" not in m and m["mode"] == "sources-only" and
                    m["stamp"] == saved["stamp"] and m["marker"] == saved["marker"] for m in members))
        parts = [await reopen(service, principal, recipient, m, guard) for m in members]
        snapshots, rows, items, models, _, checks = zip(*parts)
        require(models[0] == models[1] and snapshots[0]["context"] == snapshots[1]["context"]
                and rows[0]["sourceId"] != rows[1]["sourceId"])
        selection = ScopedResourceSelection.from_payload({"mode":"selected","references":[m["source"] for m in members]})
        options = dict(mode="sources-only", items=items, citation=tuple(item["citation"] for item in items))

        async def verify_pair():
            for check in checks:
                await check()
            await guard()

        await verify_pair()
        return snapshots, rows, options, models[0], selection, verify_pair

    target = recipient.reference.engine
    model = await route(service,principal,target)
    require(model["stamp"]==saved["stamp"])
    snapshot,row,options,_,selection,check = await inspect_source(service,principal,saved,guard)

    async def verify():
        await check()
        require(await route(service,principal,target)==model)
        await guard()

    require(await route(service,principal,target)==model)
    await guard()
    return snapshot,row,dict(options,mode=saved["mode"]),model,selection,verify


async def inspect_source(service, principal, saved, guard):
    """Reacquire a verified edition without selecting a model or renewing a grant."""
    from document_jobs import dispatch
    context = NativePointer.from_payload(saved["context"])
    selection = ScopedResourceSelection.from_payload({"mode":"selected","references":[saved["source"]]})
    revision = (service.context.record(principal) or {}).get("revision",0)

    async def current():
        await guard()
        fresh = await service.turn_capture(principal,revision,context,selection,metadata=True)
        require(digest(dict(fresh,revision=0))==saved["identity"])
        await guard()
        return fresh

    snapshot = await current()
    row = snapshot["sources"][0]
    params = {k:saved[k] for k in ("first","last","sha256")}
    async def read(action,**where):
        result = await dispatch(service,principal,row,selection.references[0],action,
                                {**params,**where},current)
        require(result.get("sha256")==params["sha256"])
        return result

    location = saved["location"]
    page = await read("page",page=location["page"])
    start = location["start"]
    require(isinstance(page.get("text"),str) and page.get("page")==location["page"])
    quote = page["text"][start:start+saved["length"]]
    require(digest(quote)==saved["quoteHash"])
    citation = dict(location,quote=quote)
    async def verify():
        await current()
        result = await read("verify",**citation)
        require(result.get("text")==page["text"])
        # Optional locators only. A second verification must still see
        # the same route when the learner opens surrounding text.
        return_links = result.get("reading", [])
        if (page.get("location") or {}).get("cue"):
            require(result.get("location") == page["location"])
        require(all(result["citation"].get(k)==v for k,v in {**citation,**params}.items() if k!="sha256"))
        await current()

        return return_links

    links = await verify()
    if links:
        page = dict(page,reading=links)
    return snapshot,row,dict(params,citation=citation),page,selection,verify
