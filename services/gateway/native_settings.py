"""Reviewed, scoped native model defaults. Existing native formats remain native.

The encrypted review stores no provider secret from the native views. Native
revision checks and immediate rereads detect drift; rollback touches defaults
only and refuses to overwrite a later native choice.
"""
from __future__ import annotations
import copy
import hashlib
import json
import secrets
import time
import httpx
from fastapi import Depends, Request
from chatgpt import ConnectionError, PLAN_SCOPE
from connections import connection_body

BRIDGE_URL = "http://gateway:8000/internal/providers/v1"

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def llm_slot(view):
    return next((x for x in view.get("slots",[]) if x.get("slot")=="llm"),{})

def default(view, engine):
    if engine=="classroom":
        slot=llm_slot(view)
        return {"set":"assignment" in slot,"assignment":slot.get("assignment")}
    bucket=view["services"]["llm"]
    return {"profile":bucket.get("active_profile_id"),"model":bucket.get("active_model_id")}

class NativeSettings:
    def __init__(self,app,config):
        self.app,self.config=app,config
        self.vault=app.state.connection_vault
        self.transport=None

    async def request(self,principal,engine,method,path,body=None):
        origin=self.config.deeptutor_api_origin if engine=="tutor" else self.config.openmaic_api_origin
        if not origin:
            raise ConnectionError("engine_unavailable",f"The {engine} settings connection is not configured.",503)
        if engine=="tutor":
            token=self.app.state.gateway_sessions.native_token_for_session(principal)
            if not token:raise ConnectionError("native_sign_in", "Sign in again to authorize Tutor model settings.",401)
        else:
            token=self.app.state.gateway_assertions.sign(principal)
        try:
            async with httpx.AsyncClient(timeout=35,trust_env=False,follow_redirects=False,transport=self.transport) as client:
                response=await client.request(method,origin+path,headers={"Authorization":"Bearer "+token},json=body)
            if response.status_code==409:
                raise ConnectionError("native_conflict",f"The {engine} settings changed. Review the model again.",409)
            if response.status_code in {401,403}:
                raise ConnectionError("native_permission",f"The {engine} did not authorize this settings change. Check your native model controls.",403)
            if not 200<=response.status_code<300:
                raise ConnectionError("native_rejected",f"The {engine} could not apply this model setting. Check its native controls.",502)
            return response.json()
        except (httpx.HTTPError,ValueError) as error:
            if isinstance(error,ConnectionError):raise
            raise ConnectionError("engine_unavailable",f"The {engine} settings connection is unavailable.",503) from None

    async def view(self,principal,engine):
        value=await self.request(principal,engine,"GET","/api/settings/catalog" if engine=="tutor" else "/api/model-config")
        try:
            value=value["catalog"] if engine=="tutor" else value
            if engine=="tutor":value["services"]["llm"]["profiles"]
            elif not llm_slot(value):raise KeyError("llm")
            return value
        except (KeyError,TypeError):
            raise ConnectionError("native_contract",f"The {engine} settings response was incomplete.",502) from None

    async def connection(self,owner,kind,id,model):
        record=self.vault.get(owner,kind,id)
        if not record:raise ConnectionError("not_found","The selected connection is unavailable.",404)
        if kind=="chatgpt":
            models=await self.app.state.chatgpt.models(owner,id)
            if model not in {x["id"] for x in models}:raise ConnectionError("model_unavailable","Choose an available ChatGPT model.")
            stamp=fingerprint({k:record.get(k) for k in ("client_id","subject","scopes")})
            name="ChatGPT"
        else:
            if "chat" not in record.get("capabilities",[]) or model not in record.get("models",[]):
                raise ConnectionError("model_unavailable","Choose a saved chat model.")
            stamp=str(record["revision"]);name=record["name"]
        return record,stamp,name

    async def preview(self,principal,raw):
        if set(raw)-{"account","provider","model","targets"} or bool(raw.get("account"))==bool(raw.get("provider")):
            raise ConnectionError("invalid_request","Choose one model connection.")
        kind="chatgpt" if raw.get("account") else "provider"
        id=raw.get("account") or raw.get("provider");model=raw.get("model");targets=raw.get("targets")
        if not isinstance(id,str) or not isinstance(model,str) or not 1<=len(model)<=256 or targets not in (["tutor"],["classroom"],["tutor","classroom"]):
            raise ConnectionError("invalid_request","Choose a model and its learning engines.")
        record,stamp,name=await self.connection(principal.owner_id,kind,id,model)
        before={};hashes={};changes=[]
        for engine in targets:
            view=await self.view(principal,engine)
            if engine=="classroom" and (llm_slot(view).get("locked") or not view.get("allowUserKeys")):
                raise ConnectionError("native_locked","The classroom model is controlled by its administrator. Use its native controls.",409)
            before[engine]=default(view,engine);hashes[engine]=fingerprint(view)
            changes.append(("Tutor default" if engine=="tutor" else "Classroom default")+": "+model)
        id_review="review-"+secrets.token_hex(16)
        generated="camus-"+hashlib.sha256((kind+":"+id+":"+model).encode()).hexdigest()[:24]
        value={"kind":kind,"connection":id,"model":model,"name":name,"stamp":stamp,"targets":targets,
               "before":before,"hashes":hashes,"learning_before":self.vault.get(principal.owner_id,"preferences","learning"),"generated":generated,"expires":time.time()+600,"phase":"ready","applied":[]}
        self.vault.put(principal.owner_id,"review",id_review,value,0)
        return {"review":id_review,"summary":f"Use {model} through {name} for learning.","changes":changes}

    async def write_default(self,principal,engine,review):
        id=review["generated"];model=review["model"]
        key=self.app.state.provider_bridge.capability(principal.owner_id,review["connection"],review["kind"],engine)
        if engine=="tutor":
            view=await self.view(principal,engine)
            existing=next((p for p in view["services"]["llm"]["profiles"] if p.get("id")==id),{})
            profile={**existing,"id":id,"name":self.app.state.chatgpt.app_name+" / "+review["name"],"binding":"openai","base_url":BRIDGE_URL,
                     "api_key":key,"api_format":"openai_responses" if review["kind"]=="chatgpt" else "openai_chat","wire_api":"responses" if review["kind"]=="chatgpt" else "chat_completions","extra_headers":{},
                     "owner_bound":review["kind"]=="chatgpt"}
            # Keep every existing model and extension on a generated profile too.
            models=copy.deepcopy(existing.get("models",[]))
            if not any(m.get("id")==id for m in models):
                models.append({"id":id,"name":model,"model":model})
            profile["models"]=models
            await self.request(principal,engine,"POST","/api/settings/apply/provider",{"service":"llm","profile":profile,"active_model_id":id,"activate":True})
        else:
            view=await self.view(principal,engine)
            # This probes the actual private engine-to-gateway connection before
            # modifying either native setting. A model catalogue is not inference.
            await self.request(principal,engine,"POST","/api/provider/probe-models",{"baseUrl":BRIDGE_URL,"apiKey":key})
            view=await self.request(principal,engine,"PUT","/api/model-config",{"revision":view["revision"],"change":{"kind":"provider","id":id,"preset":"openai-compatible","apiKey":key,"baseUrl":BRIDGE_URL,"models":[model]}})
            await self.request(principal,engine,"PUT","/api/model-config",{"revision":view["revision"],"change":{"kind":"slots","set":{"llm":id+":"+model}}})
        view=await self.view(principal,engine)
        expected={"profile":id,"model":id} if engine=="tutor" else {"set":True,"assignment":id+":"+model}
        if default(view,engine)!=expected:
            raise ConnectionError("native_verification",f"The {engine} did not retain the selected model.",502)

    async def restore_engine(self,principal,engine,review):
        view=await self.view(principal,engine);id=review["generated"];previous=review["before"][engine]
        expected={"profile":id,"model":id} if engine=="tutor" else {"set":True,"assignment":id+":"+review["model"]}
        current=default(view,engine)
        if current==previous:return
        if current!=expected:
            raise ConnectionError("native_drift",f"The {engine} model was changed elsewhere; restoration kept that newer choice.",409)
        if engine=="classroom":
            change={"kind":"slots",**({"set":{"llm":previous["assignment"]}} if previous["set"] else {"clear":["llm"]})}
            await self.request(principal,engine,"PUT","/api/model-config",{"revision":view["revision"],"change":change})
        elif previous["profile"]:
            await self.request(principal,engine,"POST","/api/settings/apply/registry",{"kind":"default","service":"llm","profile_id":previous["profile"],"model_id":previous["model"]})
        else:
            # Native normalization chooses the first remaining model when the
            # old catalogue had no default: remove only our newly added profile.
            if id in json.dumps({k:v for k,v in view["services"].items() if k!="llm"}):
                raise ConnectionError("native_drift","This model is now used by a native task. Restore it in Tutor model controls.",409)
            bucket=copy.deepcopy(view["services"]["llm"])
            bucket["profiles"]=[p for p in bucket["profiles"] if p.get("id")!=id]
            bucket["active_profile_id"]=None;bucket["active_model_id"]=None
            await self.request(principal,engine,"POST","/api/settings/apply/service",{"service":"llm","config":bucket})
        fresh=await self.view(principal,engine)
        if default(fresh,engine)!=previous:raise ConnectionError("native_verification",f"Check the restored {engine} default in native controls.",502)

    async def activate(self,principal,id,restore=False):
        if not isinstance(id,str) or not id.startswith("review-"):raise ConnectionError("invalid_request","Review the model before applying it.")
        owner=principal.owner_id;holder=secrets.token_hex(16)
        if not self.vault.acquire(owner,"native-settings",holder,seconds=240):raise ConnectionError("settings_busy","Another model change is in progress.",409)
        try:
            value=self.vault.get(owner,"review",id)
            if not value:raise ConnectionError("not_found","The model review is unavailable.",404)
            if restore:
                if value["phase"] not in {"applied","partial","applying"}:raise ConnectionError("invalid_review","This model change has no defaults to restore.",409)
                failures=[]
                for engine in reversed(value["applied"]):
                    try:await self.restore_engine(principal,engine,value)
                    except ConnectionError:failures.append(engine)
                value["phase"]="partial" if failures else "restored";value["applied"]=list(reversed(failures))
                self.vault.put(owner,"review",id,value,value["revision"])
                if failures:raise ConnectionError("partial_restore","Check "+", ".join(failures)+" model controls; a newer choice or engine error prevented restoration.",409)
                current=self.vault.get(owner,"preferences","learning")
                if current and current.get("review")==id:
                    previous=value.get("learning_before")
                    if previous:self.vault.put(owner,"preferences","learning",previous,current["revision"])
                    else:self.vault.delete(owner,"preferences","learning",current["revision"])
                return {"message":"Previous learning defaults restored.","review":id}
            if value["phase"]=="applied":return {"message":"This learning model is already applied.","review":id}
            if value["phase"]!="ready" or value["expires"]<time.time():raise ConnectionError("expired_review","Review this model again before applying it.",409)
            _,stamp,_=await self.connection(owner,value["kind"],value["connection"],value["model"])
            if stamp!=value["stamp"]:raise ConnectionError("connection_changed","This connection changed. Review the model again.",409)
            for engine in value["targets"]:
                if fingerprint(await self.view(principal,engine))!=value["hashes"][engine]:raise ConnectionError("native_conflict",f"The {engine} settings changed. Review the model again.",409)
            # Preflight the private classroom route before writing Tutor.
            if "classroom" in value["targets"]:
                key=self.app.state.provider_bridge.capability(owner,value["connection"],value["kind"],"classroom")
                await self.request(principal,"classroom","POST","/api/provider/probe-models",{"baseUrl":BRIDGE_URL,"apiKey":key})
            value["phase"]="applying";value=self.vault.put(owner,"review",id,value,value["revision"])
            try:
                for engine in value["targets"]:
                    # Record before a write: a lost response may still have committed.
                    value["applied"].append(engine);value=self.vault.put(owner,"review",id,value,value["revision"])
                    await self.write_default(principal,engine,value)
            except ConnectionError as error:
                failures=[]
                for engine in reversed(value["applied"]):
                    try:await self.restore_engine(principal,engine,value)
                    except ConnectionError:failures.append(engine)
                value["phase"]="partial" if failures else "failed";value["applied"]=list(reversed(failures))
                self.vault.put(owner,"review",id,value,value["revision"])
                if failures:raise ConnectionError("partial_apply","The model change did not finish. Check "+", ".join(failures)+" controls or restore this change.",409) from None
                raise ConnectionError(error.code,str(error)+" Previous defaults were retained.",error.status) from None
            value["phase"]="applied";self.vault.put(owner,"review",id,value,value["revision"])
            preferences=self.vault.get(owner,"preferences","learning") or {"revision":0}
            self.vault.put(owner,"preferences","learning",{"review":id,"connection":value["connection"],"kind":value["kind"],"model":value["model"]},preferences["revision"])
            return {"message":"Learning defaults updated in "+" and ".join(value["targets"])+".","review":id}
        finally:self.vault.release(owner,"native-settings",holder)


def register_native_settings(app,config,session_dependency,write_dependency):
    service=NativeSettings(app,config);app.state.native_settings=service
    @app.post("/gateway/connections/preview")
    async def preview(request:Request,principal=Depends(write_dependency)):
        return await service.preview(principal,await connection_body(request))
    @app.post("/gateway/connections/activate")
    async def activate(request:Request,principal=Depends(write_dependency)):
        raw=await connection_body(request)
        if set(raw)!={"review"}:raise ConnectionError("invalid_request","Choose a reviewed model.")
        return await service.activate(principal,raw["review"])
    @app.post("/gateway/connections/restore")
    async def restore(request:Request,principal=Depends(write_dependency)):
        raw=await connection_body(request)
        if set(raw)!={"review"}:raise ConnectionError("invalid_request","Choose a model change to restore.")
        return await service.activate(principal,raw["review"],restore=True)
