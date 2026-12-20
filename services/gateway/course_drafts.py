"""Resume the same native job only after a new review. No stored model response."""
import asyncio
import secrets
from time import monotonic

import httpx
from fastapi import HTTPException

from credential_vault import RevisionConflict
from material_resolution import digest
from source_access import locator, permission, reopen, vault
from source_course import course_plan
from study_evidence import require

KIND = "study-draft"


def record(service, principal, run, key, answer, plan, snapshot, selection, options, model):
    # The worker already has the random ticket. Retain only its digest and
    # positions in the original passage, never the ticket, question or text.
    spans = []
    for i, item in enumerate(answer["sections"]):
        source = options["items"][i] if "items" in options else options
        start = item["start"] - source["citation"]["start"]
        spans.append([start, len(item["excerpt"]), item["excerpt"].index(item["gap"]), len(item["gap"])])
    values = locator(snapshot, selection, options, model, plan)
    if "relation" in answer:
        values["relation"] = answer["relation"]
    values.update(origin=options["recipient"]["reference"]["id"], key=key, spans=spans)
    try:
        return vault(service).put(principal.owner_id, KIND, run, values, 0)
    except RevisionConflict:
        raise HTTPException(409, "Check Classroom for the existing draft.") from None


def forget(service, principal, draft):
    try:
        vault(service).delete(principal.owner_id, KIND, draft["id"], draft["revision"])
    except RevisionConflict:
        raise HTTPException(409, "Check the saved lesson in Classroom.") from None


def drafts(service, principal, stage):
    active = service.app.state.source_courses.pending
    def summary(x):
        if "members" in x:
            return dict(units=[m["location"]["page"] for m in x["members"]],
                        editions=[m["sha256"][:12] for m in x["members"]])
        return dict(unit=x["location"]["page"], edition=x["sha256"][:12])

    return [dict(run=x["id"], revision=digest(x), **summary(x))
            for x in vault(service).list(principal.owner_id, KIND)
            if x["origin"] == stage and x["key"] not in active]


def reconstruct(saved, options):
    citation = options["citation"]
    sections = []
    if isinstance(citation, tuple):
        require(len(saved["spans"]) == len(citation))
    for i, (start, size, offset, length) in enumerate(saved["spans"]):
        hit = citation[i] if isinstance(citation, tuple) else citation
        excerpt = hit["quote"][start:start+size]
        sections.append(dict(excerpt=excerpt, gap=excerpt[offset:offset+length], start=hit["start"]+start))
    plan = course_plan(sections, options, citation)
    require(digest(plan) == saved["marker"])
    return plan


async def renew(service, principal, recipient, action, data, request, still_current):
    from source_discussion import pointer
    db, owner = vault(service), principal.owner_id
    courses = service.app.state.source_courses
    run = data["run"]
    require(isinstance(run, str) and len(run) <= 128, 400)
    saved = db.get(owner, KIND, run)
    require(saved and saved["origin"] == recipient.reference.id and digest(saved) == data["revision"])
    key = saved["key"]
    require(key not in courses.pending)
    # Only the current review is disposable. A new review can still rebuild
    # the identical source plan without reopening a profile or charging a model.
    settings = service.app.state.teaching_settings
    version = settings.revision(principal)

    def check_review():
        if settings.revision(principal) != version:
            raise HTTPException(409, "Teaching settings changed. Review the saved draft again.")

    lease, holder = "renew:"+run, secrets.token_hex(16)
    require(db.acquire(owner, lease, holder, seconds=160))
    try:
        async def guard():
            still_current(request, principal)
            require(not await request.is_disconnected())
            require(db.get(owner, KIND, run) == saved)
            if action != "dismiss":
                check_review()

        await guard()
        if action == "dismiss":
            forget(service, principal, saved)
            return {"dismissed": True}
        async with asyncio.timeout(135), service.resolver.classroom_client(principal) as client:
            await service.resolver.context(principal, recipient, {})
            snapshot, _, options, model, selection, verify = await reopen(
                service, principal, recipient, saved, guard)
            options["recipient"] = recipient.to_payload()
            plan = reconstruct(saved, options)
            path = "/api/generation-runs/"+run
            result = await client.get(path)
            require(result.status_code == 200)
            state = result.json()["run"]
            require(state["id"] == run)
            if state["state"] not in {"paused", "completed"}:
                raise HTTPException(409, "Classroom is still recovering. Check this draft again shortly.")
            stage = state.get("stageId")
            if stage:
                require(stage != saved["origin"] and not permission(service, principal, pointer(stage)))
                doc = await client.get("/api/stages/"+stage)
                require(doc.status_code == 200)
                scenes = doc.json()["scenes"]
                require(len(scenes) <= len(plan["chapters"]))
                for scene, chapter in zip(scenes, plan["chapters"]):
                    require(scene["id"] == "scene-"+chapter["outline"]["id"] and
                            scene["content"] == chapter["content"])
            else:
                scenes = []
            binding = digest([principal.session_hash, version, saved, state, scenes])
            if action == "review-draft":
                await guard()
                token = secrets.token_hex(24)
                courses.reviews[token] = (binding, monotonic()+300)
                if len(courses.reviews)>128:
                    courses.reviews.pop(next(iter(courses.reviews)))
                quotes = (dict(quotes=[hit["quote"] for hit in options["citation"]])
                          if "members" in saved else dict(quote=options["citation"]["quote"]))
                return dict(scope=token, **quotes, count=len(scenes),
                            provider=model["provider"], model=model["model"])
            require(action == "resume" and isinstance(data["scope"], str), 400)
            expected, expires = courses.reviews.pop(data["scope"], (None, 0))
            require(expected == binding and monotonic() < expires)
            async def current():
                check_review()
                await verify()
                check_review()

            await current()
            require(key not in courses.pending and len(courses.pending)<32)
            grant = courses.pending[key] = dict(owner="user:"+principal.subject, run=run,
                plan=plan, lock=asyncio.Lock(), guard=current, draft=saved)
            try:
                if state["state"] == "paused":
                    retry = await client.post(path+"/retry", json={"commandId": holder})
                    require(retry.status_code == 200)
                return await courses.finish(client, grant, service, principal, snapshot, selection, options, model)
            finally:
                courses.pending.pop(key, None)
    except (TimeoutError, httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(409, "Reopen the original lesson and review the draft again.") from None
    finally:
        db.release(owner, lease, holder)
