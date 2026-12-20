"""Private, explicitly bound ordinary Chat. Optional encrypted locators, no separate transcript."""
from collections import OrderedDict
import hmac
import re
import secrets

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

import chat_collection
from material_resolution import digest
from merge_contracts.study_context import ContextError, NativePointer
from source_access import permission, remember, remove, restore
from source_turn import GenerationGuard, checked_generation, route
from study_evidence import require


def literal(value):
    # The normal Chat renderer understands Markdown. Keep source instructions,
    # links and inline HTML inert, including quotes containing a code fence.
    fence = "`" * (3+max((len(x) for x in re.findall(r"`+",value)),default=0))
    return fence+"text\n"+value+"\n"+fence


class BoundChats:
    def __init__(self, service):
        self.service = service
        self.grants = OrderedDict()

    async def native(self, principal, recipient, **change):
        require(recipient.reference.engine=="tutor" and recipient.reference.kind=="conversation"
                and recipient.workspace and recipient.workspace.engine=="tutor"
                and recipient.workspace.kind=="workspace",400)
        resolver = self.service.resolver
        async with resolver.tutor_client(principal) as client:
            response = await client.post("/internal/camus/source-chat",
                headers={"X-Gateway-Internal-Secret":resolver.config.internal_secret},
                json=dict(session=recipient.reference.id,workspace=recipient.workspace.id,**change))
            if response.status_code!=200:
                raise HTTPException(409,"Finish the current turn and reopen the saved conversation.")
            return response.json()["handle"]

    async def bind(self, principal, recipient, snapshot, row, options, model, prior, selection):
        handle = secrets.token_hex(32)
        previous = permission(self.service,principal,recipient)
        result = await self.native(principal,recipient,handle=handle,expected=prior)
        require(result==handle)
        self.grants.pop(prior,None)
        if options.get("remember"):
            remember(self.service,principal,recipient,snapshot,selection,options,model,handle,previous)
        else:
            remove(self.service,principal,recipient,previous)
        self.grants[handle] = (principal, recipient, snapshot, row,
            {k:options[k] for k in ("mode","first","last","sha256","citation")},model["stamp"], selection)
        while len(self.grants)>256:
            self.grants.popitem(last=False)
        return {"bound":True}

    async def resume(self,principal,recipient,handle,request,still_current):
        saved = permission(self.service,principal,recipient)
        if not saved or saved["marker"]!=digest(handle):
            return False
        previous = self.grants.get(handle)
        if previous and previous[0].session_hash==principal.session_hash and previous[1]==recipient:
            return True

        async def guard():
            still_current(request,principal)
            require(not await request.is_disconnected())
            require(await self.native(principal,recipient)==handle)
            await self.service.resolver.context(principal,recipient,{})

        try:
            if "items" in saved:
                await chat_collection.resolve(self.service,principal,saved,guard,status=True)
                grant = chat_collection.Collection(principal,recipient,saved)
            else:
                snapshot,row,options,model,selection,_ = await restore(self.service,principal,recipient,handle,guard)
                grant = (principal,recipient,snapshot,row,options,model["stamp"],selection)
        except (HTTPException,httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
            return False
        still_current(request,principal)
        require(permission(self.service,principal,recipient)==saved)
        self.grants[handle] = grant
        while len(self.grants)>256:
            self.grants.popitem(last=False)
        return True

    async def answer(self, request, handle, sid, question):
        from document_jobs import dispatch
        service = self.service
        grant = self.grants.get(handle)
        require(grant is not None)
        principal, recipient = grant[:2]
        require(recipient.reference.id==sid)
        require(isinstance(question,str) and question.strip() and len(question)<=1000,400)
        sessions = service.app.state.gateway_sessions

        def active():
            require(self.grants.get(handle) is grant)
            require(sessions.native_token_for_session(principal),401)

        async def authorized():
            active()
            require(not await request.is_disconnected())
            require(await self.native(principal,recipient)==handle)
            await service.resolver.context(principal,recipient,{})
            active()

        if isinstance(grant,chat_collection.Collection):
            return await chat_collection.answer(self,grant,question,authorized)
        _, _, saved, row, options, stamp, selection = grant
        context = NativePointer.from_payload(saved["context"])

        async def current():
            await authorized()
            # Changing tabs can update the global resume revision. Reacquire
            # the exact same workspace source, never the new resume selection.
            revision = (service.context.record(principal) or {}).get("revision",0)
            fresh = await service.turn_capture(principal,revision,context,selection,metadata=True)
            require(fresh==dict(saved,revision=revision))
            active()

        async def original():
            await current()
            citation = options["citation"]
            params = {**citation,**{k:options[k] for k in ("first","last","sha256")}}
            result = await dispatch(service,principal,row,selection.references[0],"verify",params,current)
            await current()
            require(result.get("sha256")==options["sha256"])
            require(all(result["citation"].get(k)==v for k,v in params.items() if k!="sha256"))
            offset = citation["start"]
            require(result["text"][offset:offset+len(citation["quote"])]==citation["quote"])
            return citation

        citation = await original()
        model = await route(service,principal,"tutor")
        require(model["stamp"]==stamp)
        guarded = GenerationGuard(current)
        answer = await checked_generation(service,principal,"tutor",model,dict(options,question=question),
                                          citation,guarded, recipient=recipient)
        await original()
        require(await route(service,principal,"tutor")==model)
        # Reopening the exact citation and checking the route both yield.
        # Discard stale work before returning text or publishing a citation.
        guarded.check_settings()
        active()
        if answer.get("unsupported"):
            return "This passage does not answer that question. Choose another passage or ask a different question."
        text = literal(answer["excerpt"])
        text += ("\n\nSelected passage · unit "+str(citation["page"])+" · character "+
                 str(answer["start"]+1)+" · edition "+options["sha256"][:12])
        from study_citations import chat_link
        item = dict(options, pointer=selection.references[0].to_payload(),
                    identity=digest(dict(saved,revision=0)))
        text += chat_link(service, principal, recipient, saved["context"], item, citation, answer)
        if "outsideExplanation" in answer:
            text += "\n\n**Outside explanation**\n\n"+literal(answer["outsideExplanation"])
        return text


def register(app, service, write_dependency, enabled, still_current):
    chats = app.state.bound_chats = BoundChats(service)

    @app.post("/gateway/study-context/materials/chat/{action}")
    async def control(request: Request, action: str, principal=Depends(write_dependency)):
        enabled(principal)
        require(action in {"status","disconnect"},404)
        data = await request.json()
        try:
            recipient = NativePointer.from_payload(data["recipient"])
        except (ContextError,TypeError,KeyError):
            raise HTTPException(400,"Choose a saved chat.") from None
        await service.resolver.context(principal,recipient,{})
        handle = await chats.native(principal,recipient)
        still_current(request,principal)
        if action=="disconnect":
            require(handle and data.get("revision")==digest(handle))
            saved = permission(service,principal,recipient)
            require(await chats.native(principal,recipient,expected=handle,handle=None) is None)
            remove(service,principal,recipient,saved)
            chats.grants.pop(handle,None)
            handle = None
        remembered = bool(handle and await chats.resume(principal,recipient,handle,request,still_current))
        still_current(request,principal)
        grant = chats.grants.get(handle)
        valid = grant and grant[0].session_hash==principal.session_hash and grant[1]==recipient
        value = dict(bound=handle is not None,revision=digest(handle),remembered=remembered,mode=None)
        if valid and isinstance(grant,chat_collection.Collection):
            value.update(mode=grant.record["mode"],collection=chat_collection.describe(grant.record))
        elif valid:
            value["mode"]=grant[4]["mode"]
        return JSONResponse(value,headers={"Cache-Control":"no-store"})

    @app.post("/internal/study/question",include_in_schema=False)
    async def question(request: Request):
        secret = service.resolver.config.internal_secret
        require(len(secret)>=32 and hmac.compare_digest(secret.encode(),
                request.headers.get("x-gateway-internal-secret","").encode()),404)
        data = await request.json()
        require(isinstance(data,dict) and set(data)=={"handle","session","question"}
                and all(isinstance(s,str) for s in data.values()),400)
        try:
            text = await chats.answer(request,data["handle"],data["session"],data["question"])
        except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
            raise HTTPException(409,"Review this conversation's source.") from None
        return JSONResponse({"text":text},headers={"Cache-Control":"no-store"})
