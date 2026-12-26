"""Speak the native Classroom event protocol for restricted course questions."""
import json
import secrets

from fastapi import Depends, HTTPException, Request, Response

from material_resolution import digest, segment
from merge_contracts.study_context import NativePointer
from source_access import permission, remove, restore
from source_turn import GenerationGuard, checked_generation
from study_evidence import require


def pointer(stage):
    return NativePointer.from_payload({"reference":{"engine":"classroom","kind":"stage","id":stage},"workspace":None})


def course_marker(doc):
    # A rename or opening the document can bump its timestamp. Those changes
    # do not change who teaches, what they teach, or which run they came from.
    stage, outline = doc.get("stage"), doc.get("outline")
    require(isinstance(stage, dict) and isinstance(outline, dict)
            and outline.get("generationComplete") is True
            and isinstance(doc.get("scenes"), list))
    return digest([stage.get("agentIds"), stage.get("generatedAgentConfigs"),
                   outline.get("producerRef"), outline.get("outlines"), doc["scenes"]])


async def stage_marker(service, principal, recipient):
    async with service.resolver.classroom_client(principal) as client:
        response = await client.get("/api/stages/"+segment(recipient.reference.id))
        require(response.status_code==200)
        doc = response.json()
        require(isinstance(doc, dict))
        marker = course_marker(doc)
        require(doc["stage"].get("id")==recipient.reference.id)
        return marker


def events(lines):
    def event(kind, **data):
        return "data: "+json.dumps(dict(type=kind,data=data))+"\n\n"
    parts = []
    for agent,text in lines:
        identity = dict(messageId=secrets.token_hex(12),agentId="camus-"+agent)
        parts.append(event("agent_start",**identity,agentName=agent.title()))
        parts.append(event("text_delta",messageId=identity["messageId"],content=text))
        parts.append(event("agent_end",**identity))
    parts.append(event("cue_user",fromAgentId="camus-"+lines[-1][0]))
    parts.append(event("done",totalActions=0,totalAgents=len(lines),agentHadContent=True,
                       cueUserReceived=True,sessionClosed=False))
    return Response("".join(parts),media_type="text/event-stream",headers={"Cache-Control":"no-store"})


def register(app,service,write_dependency,enabled,still_current):
    @app.post("/gateway/study-context/materials/course/{action}")
    async def course(request: Request, action: str, principal=Depends(write_dependency)):
        enabled(principal)
        data = await request.json()
        fields = {"discuss":{"question","agents"},"status":set(),"revoke":{"revision"}}
        fields.update({"review-draft":{"run","revision"}, "resume":{"run","revision","scope"},
                       "dismiss":{"run","revision"}})
        require(action in fields,404)
        require(isinstance(data,dict) and set(data)=={"stage"}|fields[action]
                and isinstance(data["stage"],str) and data["stage"].startswith("stage-"),400)
        recipient = pointer(data["stage"])
        from course_drafts import drafts, renew
        if action in {"review-draft","resume","dismiss"}:
            return await renew(service,principal,recipient,action,data,request,still_current)
        saved = permission(service,principal,recipient)
        if action!="discuss":
            still_current(request,principal)
            if action=="revoke":
                require(saved and digest(saved)==data["revision"])
                remove(service,principal,recipient,saved)
                saved = None
            result = {"bound":bool(saved),"revision":digest(saved)}
            from study_citations import KIND, lesson_key, vault
            if action=="status" and vault(service).get(principal.owner_id, KIND, lesson_key(recipient)):
                result["hasSources"] = True
            if saved and "members" in saved:
                result["paired"] = True
            if action=="status" and (pending:=drafts(service,principal,data["stage"])):
                result["drafts"]=pending
            return result

        question = data["question"]
        agents = data["agents"]
        require(isinstance(question,str) and question.strip() and len(question)<=1000,400)
        require(isinstance(agents,list) and 1<=len(agents)<=2 and
                all(x in ("camus-guide","camus-reader") for x in agents)
                and len(set(agents))==len(agents),400)
        if not saved:
            raise HTTPException(409,"This course no longer has access to its source. Open Study a passage to start again.")

        marker = await stage_marker(service,principal,recipient)
        async def current():
            still_current(request,principal)
            require(not await request.is_disconnected())
            require(await stage_marker(service,principal,recipient)==marker)

        _,_,options,model,_,verify = await restore(service,principal,recipient,marker,current)
        require(options["mode"]=="sources-only")
        citation = options["citation"]
        guarded = GenerationGuard(verify)
        answer = await checked_generation(service,principal,"classroom",model,
            dict(options,question=question),citation,guarded,lesson=isinstance(citation, tuple), recipient=recipient)
        await guarded()
        if answer.get("unsupported"):
            return events([(agents[0][6:],"I couldn’t find support for that in the selected passage.")])
        # These roles can run just two local operations: form a cloze from the
        # checked sentence and locate its original. No model-supplied commands.
        paired = isinstance(citation, tuple)
        sections = answer["sections"] if paired else [answer]
        from study_trace import discussion, recent
        references = []
        require(saved == permission(service, principal, recipient))
        members = saved["members"] if paired else [saved]
        require(len(members) == len(sections))
        questions, readings = [], []
        for i, part in enumerate(sections):
            excerpt = part["excerpt"]
            hit, source = (citation[i], options["items"][i]) if paired else (citation, options)
            prefix = f"Source {i+1} · " if paired else ""
            locator = (f"{prefix}Unit {hit['page']} · Character {part['start']+1} · "
                       f"Edition {source['sha256'][:12]}")
            key = discussion(service, principal, recipient, marker, members[i],
                             part["start"]-hit["start"], len(excerpt))
            references.append(dict(unit=hit["page"], code=key))
            locator += f" · Camus ref {key}"
            cloze = excerpt.replace(part["gap"], "▢")
            questions.append(f"Which term completes this sentence? {cloze}\n{locator}")
            readings.append(f"{excerpt}\n{locator}")
        if paired and answer.get("relation"):
            from source_comparison import RELATIONS
            interpretation = RELATIONS[answer["relation"]] + " · Model interpretation of these excerpts"
            if "camus-reader" in agents:
                readings.append(interpretation)
            else:
                questions.append(interpretation)
        lines = []
        if "camus-guide" in agents:
            # The roundtable and discussion transcript render React text nodes.
            # Markdown fences would be read aloud and shown as part of the exercise.
            lines.append(("guide", "\n\n".join(questions)))
        if "camus-reader" in agents:
            lines.append(("reader", "\n\n".join(readings)))
        recent(service, principal, recipient, references)
        return events(lines)
