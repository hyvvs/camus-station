"""Portable, private handles to original claims, never portable access grants."""
import re

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from credential_vault import RevisionConflict
from material_resolution import digest, metadata
from merge_contracts.study_context import ContextError, NativePointer
from source_access import vault
from study_evidence import require

KIND = "study-reference"


def remember(service, principal, fields, *, chat_key=None):
    store = vault(service)
    key = chat_key or digest(["reference-v1", principal.owner_id, fields])[:24]
    try:
        store.put(principal.owner_id, KIND, key, fields, 0)
    except RevisionConflict:
        old = store.get(principal.owner_id, KIND, key)
        require(old and old == dict(fields, id=key, revision=old["revision"]))
    return key


def discussion(service, principal, recipient, marker, member, offset, length):
    from study_citations import span
    origin = {k: member[k] for k in ("context", "source", "identity", "sha256", "first",
                                     "last", "location", "length", "quoteHash")}
    return remember(service, principal, dict(stage=recipient.to_payload(), marker=marker,
                                             claim=span(origin, offset, length)))


def recent(service, principal, recipient, rows=None):
    """Bound the lesson shortcuts. Older handles remain independently resolvable."""
    store = vault(service)
    address = principal.owner_id, "discussion-sources", digest(recipient.to_payload())
    for _ in range(3):
        value = store.get(*address) or {"revision": 0, "rows": []}
        if rows is None:
            return value["rows"]
        updated = {row["code"]: row for row in rows + value["rows"]}
        latest = list(updated.values())[:8]
        if latest == value["rows"]:
            return
        try:
            store.put(*address, {"rows": latest}, value["revision"])
            return
        except RevisionConflict:
            continue
    # A busy index must never prevent an already verified inline citation.


async def reopen(service, principal, key, guard, reading=None):
    from source_discussion import stage_marker
    from study_citations import lookup, original
    require(isinstance(key, str) and re.fullmatch("(?:[a-f0-9]{24}|[a-f0-9]{64})", key))
    saved = vault(service).get(principal.owner_id, KIND, key)
    require(saved)
    if "target" in saved:
        # Only the original conversation + claim or stage + index. No chains.
        require("recipient" in saved["target"])
        return await lookup(service, principal, saved["target"], guard, reading)
    recipient = NativePointer.from_payload(saved["stage"])
    marker = await stage_marker(service, principal, recipient)
    value = await original(service, principal, saved["claim"], guard, reading)
    require(await stage_marker(service, principal, recipient) == marker)
    return dict(value, discussion=True, changed=marker != saved["marker"])


def media_label(page):
    location = page.get("location") or {}
    kind = {"transcript":"Transcribed audio", "captions":"Captions", "subtitles":"Subtitles",
            "marker":"Chapter marker (no speech)", "segment":"Media segment"}.get(location.get("cue"))
    if not kind:
        return None
    seconds = location.get("startSeconds")
    if type(seconds) not in (int, float) or not 0 <= seconds < 1_000_000_000:
        return kind + " · No timestamp"
    # Preserve the precision of the original media fragment in all exports.
    def clock(value):
        whole = int(value)
        fraction = f"{value:.6f}".split(".")[1].rstrip("0")
        stamp = f"{whole//3600}:{whole//60%60:02}:{whole%60:02}"
        return stamp + ("." + fraction if fraction else "")

    end = location.get("endSeconds")
    suffix = " to " + clock(end) if type(end) in (int, float) and seconds < end < 1_000_000_000 else ""
    return kind + " · " + clock(seconds) + suffix


def label(value, *, printing=False):
    page = value["page"]
    location = page.get("location") or {}
    seconds = location.get("startSeconds")
    # Native media fragments carry up to six decimal places, even after
    # hours of recording. Significant-digit formatting drops later digits.
    cue = None
    if type(seconds) in (int, float):
        cue = f"{seconds:.6f}".rstrip("0").rstrip(".") + " seconds"
    media = media_label(page)
    page_label = page.get("label")
    if printing and str(page_label) == str(page["page"]):
        page_label = None
    if printing and media:
        cue = None
    fields = [value["item"].get("name"), "Unit "+str(page["page"]), media or page_label, cue,
              None if media else page.get("heading"), "Character "+str(value["start"]+1)]
    return " · ".join(dict.fromkeys(" ".join(str(item).split())[:160] for item in fields if item))


def notices(value):
    annotations = []
    lesson = value.get("lesson")
    if lesson and (lesson.get("changed") or lesson["quiz"] != "unchanged" or
                   any(item != "unchanged" for item in lesson["passages"])):
        annotations.append("Original lesson evidence. The lesson has changed.")
    if value.get("discussion"):
        annotations.append("Discussion evidence." + (" The lesson has changed." if value["changed"] else ""))
    if value["page"].get("method") == "ocr":
        annotations.append("OCR text. Check the original scan.")
    return annotations


def locator(value, key):
    return "\n".join([label(value), "Edition "+value["edition"], *notices(value),
                      "Camus ref "+key, "Reopen in Search & compare with access to the original."])


async def notebooks(service, principal, workspace):
    pointer = NativePointer.from_payload({"reference":{"engine":"tutor", "kind":"workspace", "id":workspace},
                                          "workspace":None})
    await service.resolver.tutor_scope(principal, pointer.reference, {})
    async with service.resolver.tutor_client(principal) as client:
        value = await metadata(client, "/api/notebooks", {"dt_workspace":workspace})
    rows = [dict(id=row["id"], name=(row.get("name") or "Untitled notebook")[:256])
            for row in value["notebooks"] if row.get("id") and not row.get("unreadable")]
    require(len({row["id"] for row in rows}) == len(rows))
    return rows


async def export_sources(service, principal, data, guard):
    """Project only unchanged scene claims requested by this native export."""
    from source_discussion import pointer
    from study_citations import KIND as LESSONS, lesson_key, lesson_state, original

    require(set(data) == {"stage", "scenes"} and isinstance(data["stage"], str)
            and isinstance(data["scenes"], list) and 1 <= len(data["scenes"]) <= 5)
    recipient = pointer(data["stage"])
    saved = vault(service).get(principal.owner_id, LESSONS, lesson_key(recipient))
    require(saved)
    selected = {}
    for item in data["scenes"]:
        require(isinstance(item, dict) and set(item) == {"id", "stamp"}
                and isinstance(item["id"], str) and item["id"] not in selected
                and re.fullmatch("[a-f0-9]{64}", item["stamp"]))
        selected[item["id"]] = item["stamp"]

    state = await lesson_state(service, principal, recipient, saved, native_export=True)
    pending = []
    for index, claim in enumerate(saved["claims"]):
        if (claim["scene"] not in selected or selected[claim["scene"]] not in
                (claim["stamp"], state["hydrated"].get(claim["scene"]))
                or state["passages"][index] != "unchanged"):
            continue
        try:
            value = await original(service, principal, claim, guard)
        except HTTPException:
            # One inaccessible original doesn't authorize substitutes or
            # suppress an independent, still-accessible second passage.
            continue
        pending.append((index, claim, value))
    await guard()
    rows = []
    for index, claim, value in pending:
        # Recheck earlier claims after other sources have been read.
        if len(pending) > 1:
            try:
                require(await original(service, principal, claim, guard) == value)
            except HTTPException:
                continue
        target = dict(recipient=recipient.to_payload(), index=index)
        key = remember(service, principal, dict(target=target))
        timing = media_label(value["page"])
        rows.append(dict(id=claim["scene"], stamp=selected[claim["scene"]], reference=key,
                         **({"timing":timing} if timing else {}),
                         edition=value["edition"], unit=value["page"]["page"],
                         character=value["start"]+1, excerpt=value["excerpt"],
                         ocr=value["page"].get("method") == "ocr"))
    require(await lesson_state(service, principal, recipient, saved, native_export=True) == state)
    return dict(sources=rows)


def print_row(service, principal, target, value):
    """Render only checked text. A locator grants no access to the original."""
    require(value.get("excerpt"))
    code = target.get("reference") or remember(service, principal, dict(target=target))
    return dict(reference=code, edition=value["edition"], location=label(value, printing=True),
                notices=notices(value), excerpt=value["excerpt"])


async def print_sources(service, principal, target, guard):
    from study_citations import lookup

    value = await lookup(service, principal, target, guard)
    if "passages" not in value:
        await guard()
        return dict(rows=[print_row(service, principal, target, value)], omitted=0)
    # A lesson request covers the original reading slides only. Never pull
    # quiz answers, discussion history or learner edits into the printout.
    states = value["passages"]
    require(set(target) == {"recipient"} and 1 <= len(states) <= 5)
    pending = []
    for index, state in enumerate(states):
        if state != "unchanged":
            continue
        item = dict(target, index=index)
        try:
            verified = await lookup(service, principal, item, guard)
        except HTTPException:
            continue
        require(verified["lesson"] == value)
        pending.append((item, verified))
    rows = []
    for item, verified in pending:
        if len(pending) > 1:
            try:
                current = await lookup(service, principal, item, guard)
            except HTTPException:
                continue
            require(current == verified)
        await guard()
        row = print_row(service, principal, item, verified)
        rows.append(dict(row, passage=item["index"]+1))
    require(rows and await lookup(service, principal, target, guard) == value)
    return dict(rows=rows, omitted=len(states)-len(rows))


async def deliver(service, principal, data, action, guard):
    if action == "print" and isinstance(data, dict):
        require(set(data) == {"target"})
        return await print_sources(service, principal, data["target"], guard)
    if action == "bundle" and isinstance(data, dict):
        return await export_sources(service, principal, data, guard)
    from study_citations import lookup
    if action=="context":
        require(isinstance(data,dict) and set(data)=={"target","page","edition"}
                and type(data["page"]) is int and data["page"] > 0
                and isinstance(data["edition"],str))
        return await lookup(service,principal,data["target"],guard,data)
    fields = {"notebooks":{"workspace"}, "export":{"target"}, "note":{"target","workspace","notebook"}}
    require(isinstance(data, dict) and action in fields and set(data) == fields[action])
    if action == "notebooks":
        return dict(notebooks=await notebooks(service, principal, data["workspace"]))
    if action == "note":
        workspace, notebook = data["workspace"], data["notebook"]
        rows = await notebooks(service, principal, workspace)
        require(any(row["id"] == notebook for row in rows))
    target = data["target"]
    value = await lookup(service, principal, target, guard)
    require(value.get("excerpt"))
    if action == "note":
        # Appending to the cited notebook would itself replace its edition.
        pointer = value["item"]["pointer"]
        source = pointer["reference"]
        require(not (source["kind"] == "notebook" and source["id"] == notebook
                     and pointer["workspace"]["id"] == workspace))
    await guard()
    key = (target["reference"] if "reference" in target else
           remember(service, principal, dict(target=target)))
    source = locator(value, key)
    if action == "export":
        return dict(text=source+"\n\n"+value["excerpt"]+"\n", reference=key)

    # Keep untrusted excerpts and titles literal in the Markdown notebook.
    # An explicit summary also prevents the native summarizer calling a model.
    material = source+"\n\n"+value["excerpt"]
    fence = "`" * max(3, max((len(t)+1 for t in re.findall(r"`+", material)), default=0))
    title = "Camus · Unit "+str(value["page"]["page"])+" · "+key[:8]
    record = dict(notebook_ids=[notebook], record_type="reading", title=title,
                  summary="Camus ref "+key, user_query="Saved source passage",
                  output=f"{fence}text\n{material}\n{fence}", metadata={"camusReference":key})
    async with service.resolver.tutor_client(principal) as client:
        await guard()
        response = await client.post("/api/notebooks/actions/add-record",
            params={"dt_workspace":workspace}, json=record)
    require(response.status_code == 200)
    result = response.json()
    require(result["success"] is True and result["added_to_notebooks"] == [notebook])
    return dict(reference=key, record=result["record"]["id"])


def register(app, service, write_dependency, enabled, still_current):
    @app.post("/gateway/study-context/materials/citation/{action}")
    async def citation_action(request: Request, action: str, principal=Depends(write_dependency)):
        enabled(principal)

        async def guard():
            still_current(request, principal)
            require(not await request.is_disconnected())

        try:
            data = await request.json()
            await guard()
            result = await deliver(service, principal, data, action, guard)
            await guard()
        except (HTTPException, ContextError, ValueError, TypeError, KeyError, AttributeError, httpx.HTTPError):
            raise HTTPException(409, "Check access to the original and destination before retrying.",
                                headers={"Cache-Control":"no-store"}) from None
        return JSONResponse(result, headers={"Cache-Control":"no-store"})
