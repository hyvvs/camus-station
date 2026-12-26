"""Short-lived permission for one native course. The worker receives no session or model secrets."""
import asyncio
import re
import secrets

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from material_resolution import digest
from study_evidence import require
from study_lesson import prepare


def course_plan(sections, options, citation):
    contents = prepare(sections, options, citation)
    chapters = []
    for order, content in enumerate(contents, 1):
        title = "Recall" if content["type"] == "quiz" else f"Passage {order}"
        if isinstance(citation, tuple):
            points = [f"Source {i} · Unit {hit['page']} · Edition {row['sha256'][:12]} · {hit['citationId']}"
                      for i, (hit, row) in enumerate(zip(citation, options["items"]), 1)
                      if content["type"] == "quiz" or order == i]
            description = " / ".join(points)
        else:
            points = [f"Unit {citation['page']} · Edition {options['sha256'][:12]}"]
            description = f"{points[0]} · {citation['citationId']}"
        outline = dict(id=f"camus-passage-{order}", order=order, title=title, type=content["type"],
                       description=description, keyPoints=points)
        chapters.append(dict(outline=outline, content=content))
    if isinstance(citation, tuple):
        return dict(title=f"Paired reading · Units {citation[0]['page']} and {citation[1]['page']}", chapters=chapters)
    return dict(title=f"Passage study · Unit {citation['page']} · {options['sha256'][:8]}", chapters=chapters)


async def _read_job(client, path, grant):
    """Follow an accepted run through a brief restart. Never replay admission."""
    for delay in (0.25, 0.5, 1, 2, 3, 4, None):
        async with grant["lock"]:
            await grant["guard"]()
        try:
            result = await client.get(path)
        except (httpx.NetworkError, httpx.TimeoutException, httpx.RemoteProtocolError):
            if delay is None:
                raise
        else:
            if result.status_code not in (502, 503, 504) or delay is None:
                require(result.status_code == 200)
                return result.json()
        await asyncio.sleep(delay)


class Courses:
    def __init__(self):
        self.pending = {}
        self.reviews = {}

    async def read(self, data):
        require(isinstance(data, dict) and set(data) == {"owner","ticket","run","step"}
                and all(isinstance(x,str) for x in data.values()), 400)
        ticket, run, step = data["ticket"], data["run"], data["step"]
        key = digest(ticket)
        grant = self.pending.get(key)
        require(grant and data["owner"] == grant["owner"] and re.fullmatch(r"run-[A-Za-z0-9_-]+",run))
        require(step in {"start","claim","research","outline","agents","content","actions","narration"})
        if step == "start":
            require(grant["run"] is None)
            grant["run"] = run
        require(run == grant["run"])
        # Serialize checks against the request body and principal. Only return
        # material when the native service actually needs to construct a scene.
        async with grant["lock"]:
            require(self.pending.get(key) is grant)
            await grant["guard"]()
            require(self.pending.get(key) is grant)
            if step == "start":
                grant["record"](run)
            return grant["plan"] if step in {"content","actions"} else (
                dict(title=grant["plan"]["title"],chapters=[dict(outline=c["outline"])
                    for c in grant["plan"]["chapters"]]) if step == "outline" else {})

    async def ready(self, service, principal):
        async with service.resolver.classroom_client(principal) as client:
            response = await client.get("/api/camus-source")
            if response.status_code != 200 or response.json() != {"sourceCourse":1}:
                raise HTTPException(409,"This Classroom version cannot restrict a course. Save a slide lesson instead.")

    async def start(self, service, principal, answer, options, citation, guard, snapshot, selection, model):
        if answer.get("unsupported"):
            return {"answer":answer}
        plan = course_plan(answer["sections"],options,citation)
        await guard()
        ticket = secrets.token_hex(32)
        require(len(self.pending)<32,429)
        from course_drafts import record
        key = digest(ticket)
        grant = self.pending[key] = dict(owner="user:"+principal.subject,run=None,guard=guard,
                                        lock=asyncio.Lock(),plan=plan)
        def save(run):
            grant["draft"] = record(service, principal, run, key, answer, plan, snapshot, selection, options, model)
        grant["record"] = save
        try:
            async with asyncio.timeout(110), service.resolver.classroom_client(principal) as client:
                await guard()
                result = await client.post("/api/camus-source",headers={"X-Camus-Course":ticket})
                require(result.status_code==202)
                run = grant["run"]
                require(run and result.json()=={"id":run})
                return await self.finish(client, grant, service, principal, snapshot, selection, options, model)
        except (HTTPException,TimeoutError,httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
            raise HTTPException(409,"Course creation stopped. Reopen Study a passage to check for a saved draft.") from None
        finally:
            self.pending.pop(key,None)

    async def finish(self, client, grant, service, principal, snapshot, selection, options, model):
        from course_drafts import forget
        run, guard, plan = grant["run"], grant["guard"], grant["plan"]
        while True:
            state = (await _read_job(client, "/api/generation-runs/"+run, grant))["run"]
            require(state["id"]==run)
            if state["state"]=="completed":
                break
            require(state["state"] in {"preparing","outlining","generating","queued"})
            await asyncio.sleep(.5)
        stage = state["stageId"]
        require(isinstance(stage,str) and re.fullmatch(r"stage-[A-Za-z0-9_-]+",stage)
                and stage!=options["recipient"]["reference"]["id"])
        doc = await _read_job(client, "/api/stages/"+stage, grant)
        require(doc["stage"]["id"]==stage and doc["outline"]["generationComplete"]
                and len(doc["scenes"])==len(plan["chapters"]))
        for scene, chapter in zip(doc["scenes"],plan["chapters"]):
            outline = chapter["outline"]
            require(scene["id"]=="scene-"+outline["id"] and scene["type"]==outline["type"]
                    and scene["content"]==chapter["content"])
            actions = scene.get("actions",[])
            require(actions==([] if scene["type"]=="quiz" else [
                dict(type="spotlight",id="focus-"+outline["id"],elementId="passage-"+str(outline["order"]))]))
        await guard()
        from source_access import remember
        from source_discussion import course_marker, pointer
        require(doc["stage"]["agentIds"]==["camus-guide","camus-reader"])
        marker = course_marker(doc)
        from study_citations import save_lesson_sources
        draft = grant["draft"]
        save_lesson_sources(service, principal, doc, snapshot, selection, options,
                            draft["spans"], draft.get("relation"))
        remember(service,principal,pointer(stage),snapshot,selection,options,model,marker)
        forget(service, principal, grant["draft"])
        return {"lessonId":stage}


def register(app):
    courses = app.state.source_courses = Courses()

    @app.post("/internal/study/course",include_in_schema=False)
    async def checkpoint(request: Request):
        data = await request.json()
        return JSONResponse(await courses.read(data),headers={"Cache-Control":"no-store"})
