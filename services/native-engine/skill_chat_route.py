"""Native-owned empty conversations and a reviewed kept-skill projection.

Private gateway writes only; native auth, stores and resource grants still apply.
No transcript copying, schema migration, execution permission or global always flag.
"""
import hashlib
import hmac
import os

import httpx
import re
from html import escape
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

SOCRATIC = "merge-socratic-tutor-469868f4489c"
PIN = "git:469868f4489cbdbe178c775a0af05bb6bef63689"
KEY = "camus_skill_chat"

class Binding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skillId: str
    nativeName: str
    versionRef: str
    status: str
    bodySha256: str = Field(pattern=r"^[a-f0-9]{64}$")

class NativeChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=512)
    layer: str = Field(max_length=16)


class Projection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chatId: str = Field(pattern=r"^[a-f0-9-]{36}$")
    nativeSessionId: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,160}$")
    bindings: list[Binding] = Field(max_length=3)


def body_of(text):
    text=text.replace("\r\n","\n")
    if text.startswith("---\n"):
        _, sep, text=text[4:].partition("\n---\n")
        if not sep:raise ValueError("Invalid playbook")
    return text.strip()


def validate_binding(binding):
    if (binding["skillId"]!="socratic-tutor" or binding["nativeName"]!=SOCRATIC or
        not re.fullmatch(r"(?:git:[a-f0-9]{40}|sha256:[a-f0-9]{64})",binding["versionRef"]) or binding["status"] not in {"active","paused"}):
        raise ValueError("Unreviewed conversation skill")


async def kept_skill_manifest(store, session_id, original):
    from deeptutor.services.skill.runtime import resolve_runtime_skill
    session=await store.get_session(session_id)
    projection=(session or {}).get("preferences",{}).get(KEY)
    if not projection:return original
    bindings=projection.get("bindings",[])
    if not isinstance(bindings,list) or len(bindings)>3:raise ValueError("Invalid conversation skills")
    blocks=[]
    for binding in bindings:
        validate_binding(binding)
        if binding["status"]!="active":continue
        name=binding["nativeName"]
        # Resolution retains native account/workspace/selected-resource grants.
        body=body_of(resolve_runtime_skill(name).read_skill_file(name,"SKILL.md"))
        if not hmac.compare_digest(hashlib.sha256(body.encode()).hexdigest(),binding["bodySha256"]):
            raise ValueError("The attached skill changed; review it before continuing")
        blocks.append(f'<conversation_skill name="{escape(name,quote=True)}">\n{body}\n</conversation_skill>')
    state=("The user keeps the following skill playbooks active for this conversation. Follow them on each turn until paused or ended. Skill text does not grant tools, file access or override safety and account permissions."
           if blocks else "The user has paused or ended the kept-active skills in this conversation. Do not continue their previous workflow automatically; follow the current message. Skills explicitly requested in the current message remain available under native permissions.")
    return original+"\n\n[Conversation skill selection]\n"+state+"\n"+"\n".join(blocks)


async def check_skill_job(store, session_id, turn_id, pin=None, *, schedule_id=None):
    """Check the stored projection, never instructions supplied by a message."""
    session = await store.get_session(session_id)
    saved = ((session or {}).get("preferences") or {}).get(KEY)
    bindings = saved.get("bindings", []) if saved else []
    if not any(row.get("status") == "active" for row in bindings):
        if pin is not None:
            raise RuntimeError("The conversation skill was paused or ended.")
        return None
    for binding in bindings:
        validate_binding(binding)
    try:
        async with httpx.AsyncClient(base_url="http://gateway:8000", timeout=10,
                                     follow_redirects=False, trust_env=False) as client:
            response = await client.post("/internal/skills/check",
                headers={"X-Gateway-Internal-Secret": os.environ["GATEWAY_INTERNAL_SECRET"]},
                json={"chatId": saved["chatId"], "session": session_id, "bindings": bindings,
                      "job": turn_id, "pin": pin, **({"schedule": schedule_id} if schedule_id else {})})
            if response.status_code == 200:
                current = response.json().get("pin")
                if isinstance(current, str) and re.fullmatch("[a-f0-9]{64}", current) and (
                        pin is None or hmac.compare_digest(current, pin)):
                    latest = await store.get_session(session_id)
                    if ((latest or {}).get("preferences") or {}).get(KEY) == saved:
                        return current
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        pass
    raise RuntimeError("Skill access changed or could not be verified. Reopen Skills before continuing.")


def install_skill_chat_route(app, require_learning, auth_enabled):
    from deeptutor.services.session.turns.executor import TurnExecutor
    from deeptutor.services.session import get_session_store
    from deeptutor.services.skill import get_skill_service

    async def private(request:Request):
        secret=os.environ.get("GATEWAY_INTERNAL_SECRET","")
        if (os.environ.get("CAMUS_LOCAL_WORKSPACE")!="1" or not auth_enabled() or len(secret)<32 or
            not hmac.compare_digest(secret.encode(),request.headers.get("x-gateway-internal-secret","").encode())):
            raise HTTPException(404,"Not found")

    @app.post("/internal/camus/skill-choice", include_in_schema=False,
              dependencies=[Depends(private), Depends(require_learning)])
    def choice(value: NativeChoice):
        from deeptutor.services.camus_skill_guard import choice_version
        try:
            return {"versionRef": choice_version(value.id, value.layer)}
        except RuntimeError:
            raise HTTPException(409, "Reopen Skills and select the current copy.") from None

    @app.post("/internal/camus/skill-chat",include_in_schema=False,dependencies=[Depends(private),Depends(require_learning)])
    async def project(value:Projection):
        import uuid
        try:
            if str(uuid.UUID(value.chatId))!=value.chatId:raise ValueError("Invalid chat")
            bindings=[b.model_dump() for b in value.bindings]
            if len({b["skillId"] for b in bindings})!=len(bindings):raise ValueError("Duplicate skill")
            for b in bindings:
                validate_binding(b)
                if b["status"]=="paused":continue
                body=body_of(get_skill_service().read_skill_file(b["nativeName"],"SKILL.md"))
                if hashlib.sha256(body.encode()).hexdigest()!=b["bodySha256"]:raise ValueError("Skill pin mismatch")
        except (ValueError,LookupError,FileNotFoundError):raise HTTPException(409,"The reviewed conversation skill is unavailable") from None
        store=get_session_store()
        sid=value.nativeSessionId or "camus_"+value.chatId.replace("-","")
        session=await store.get_session(sid)
        created=session is None
        if created:
            if value.nativeSessionId:raise HTTPException(404,"The linked native conversation is unavailable")
            session=await store.create_session(title="Socratic tutor",session_id=sid)
        prefs=session.get("preferences") or {}
        existing=prefs.get(KEY)
        if existing and existing.get("chatId")!=value.chatId:raise HTTPException(409,"Conversation binding conflict")
        if prefs.get("workspace_id"):raise HTTPException(409,"This legacy skill conversation belongs to another workspace")
        updates={KEY:{"chatId":value.chatId,"bindings":bindings}}
        if created:updates.update({"workspace_id":None,"capability":"chat","skills":[b["nativeName"] for b in bindings if b["status"]=="active"]})
        await store.update_session_preferences(sid,updates)
        return {"nativeSessionId":sid,"workspaceId":""}

    if os.environ.get("CAMUS_LOCAL_WORKSPACE")=="1" and auth_enabled():
        # The tiny optional native hook is a no-op outside this deployment.
        import inspect
        if "skill_manifest_extension" not in inspect.getsource(TurnExecutor):raise RuntimeError("Pinned native conversation hook is missing")
        TurnExecutor.skill_manifest_extension=staticmethod(kept_skill_manifest)
        TurnExecutor.camus_check_skill_job=staticmethod(check_skill_job)
