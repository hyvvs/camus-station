"""Authenticated first real skill-chat slice; native DeepTutor owns transcripts."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import hmac
import re
from urllib.parse import quote
from typing import Literal
import io
import json
import zipfile
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
import httpx
from pydantic import BaseModel, ConfigDict, Field
from websockets.exceptions import WebSocketException

from deeptutor_client import (
    DeepTutorClient, MANIFEST, SOCRATIC_BLOB, SOCRATIC_COMMIT, LICENSE_BLOB,
    SOCRATIC_DESCRIPTION, TutorUnavailable, fetch_socratic, git_blob, prompt_body,
)
from skill_archives import inspect_zip
from skill_chats import ChatNotFound, RevisionConflict, SkillChats
from skill_registry import ReviewedImport, SkillRegistry, SkillNotFound
from skill_access import check_launch
from skill_permissions import ReviewedSkill, SkillPermissions
from skill_preferences import SkillPreferences
from skill_turns import ReviewedManifest, SkillTurns, SelectionError, SkillDispatch

WORKSPACE = "personal"
SKILL = "socratic-tutor"


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=16000)


class NativeOpen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chatId: str | None = Field(default=None,pattern=r"^[a-f0-9-]{36}$")
    start: bool = False
    nativeSessionId: str | None = Field(default=None,pattern=r"^[A-Za-z0-9_-]{1,160}$")

class BindingChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=1)
    action: Literal["pause","resume","end","attach"]


def make_chat_router(require_session, require_csrf):
    router = APIRouter(prefix="/gateway/skill-chats")
    locks = {}
    install_lock = asyncio.Lock()

    def stores(request):
        root = request.app.state.gateway_config.state_dir
        registry = SkillRegistry(root / "skills")
        chats = SkillChats(root / "skill-chats")
        permissions = SkillPermissions(root / "skill-permissions")
        prefs = SkillPreferences(root / "skill-preferences")
        return registry, chats, permissions, prefs

    def native(request, principal):
        token = request.app.state.gateway_sessions.native_token_for_session(principal)
        origin = request.app.state.gateway_config.deeptutor_api_origin
        if not token or not origin:
            raise HTTPException(409, "Sign in with your connected tutor account first.")
        return DeepTutorClient(origin, token)

    def row_public(row):
        return {"chatId": row["chatId"], "revision": row["revision"],
                "bindings": row["bindings"], "nativeSessionId": row.get("nativeSessionId")}

    def verified(registry, owner, version):
        try:
            source = registry.read(owner, SKILL, version_ref=version)
            notice = registry.read(owner, SKILL, "LICENSE.md", version_ref=version, inherited_notice=True)
        except (SkillNotFound, FileNotFoundError, ValueError):
            raise HTTPException(409, "The reviewed skill package is unavailable.") from None
        if git_blob(source) != SOCRATIC_BLOB or git_blob(notice) != LICENSE_BLOB:
            raise HTTPException(409, "The installed skill differs from its reviewed source.")
        return prompt_body(source.decode("utf-8"))

    async def ensure_installed(registry, owner, tutor, policy, chat_id="workspace"):
        async with install_lock:
            created = False
            try:
                row = registry.detail(owner, SKILL, workspace=WORKSPACE)
            except SkillNotFound:
                source, notice = await fetch_socratic()
                out = io.BytesIO()
                with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                    archive.writestr("socratic-tutor/SKILL.md", source)
                    archive.writestr("LICENSE.md", notice)
                payload = out.getvalue()
                review = ReviewedImport(
                    archive_sha256=inspect_zip(payload).sha256,
                    selected_skill_file="socratic-tutor/SKILL.md", skill_id=SKILL,
                    display_name="Socratic tutor", license_ids=("MIT",),
                    reviewed_license_files=("LICENSE.md",), reviewed_by="owner-vertical-slice",
                    decision_ref="OWNER-2026-11-29-SOCRATIC", approved=True)
                registry.install(owner, payload, review)
                created = True
                row = registry.detail(owner, SKILL, workspace=WORKSPACE)
            version = row["versionRef"]
            if not created and not row["enabled"]:
                raise HTTPException(409, "Enable Socratic tutor in Skills before starting a new session.")
            body = verified(registry, owner, version)
            check_launch(policy, owner, chat_id, version)
            await tutor.ensure_starter(body)
            check_launch(policy, owner, chat_id, version)
            if registry.detail(owner, SKILL, workspace=WORKSPACE) != row:
                raise HTTPException(409, "This installation changed. Review it in Skills.")
            if not row["enabled"]:
                registry.set_enabled(owner, WORKSPACE, SKILL, True,
                                     expected_revision=row["enablementRevision"])
            return version

    @router.get("")
    def list_chats(request: Request, principal=Depends(require_session)):
        _, chats, _, _ = stores(request)
        return {"chats": [row_public(row) for row in chats.list(principal.owner_id, WORKSPACE)]}

    @router.post("/socratic")
    async def create_chat(request: Request, principal=Depends(require_csrf)):
        registry, chats, permissions, prefs = stores(request)
        owner = principal.owner_id
        tutor = native(request, principal)
        try:
            version = await ensure_installed(registry, owner, tutor, permissions)
        except (httpx.HTTPError, TutorUnavailable, ValueError):
            raise HTTPException(503, "The tutor or reviewed starter is unavailable.") from None
        # A local archive digest identifies the stored exact bytes; the
        # independently verified Git blob/commit remains starter provenance.
        resolver = lambda o, s, v: ReviewedManifest(MANIFEST, ReviewedSkill(s, v, frozenset(), starter_pack=True)) if (
            o == owner and s == SKILL and v == version) else None
        turns = SkillTurns(registry, chats, permissions, prefs, resolver)
        return row_public(turns.create_chat(owner, WORKSPACE, skill_id=SKILL))

    def href(request,sid):
        if request.app.state.gateway_config.continuous_frontend:
            return "/chat/"+sid+"?dt_workspace="
        origin=request.app.state.gateway_config.target_origins["tutor"]
        return origin+"/gateway/auth/sso/start?target=tutor&dest="+quote("chat/"+sid,safe="")

    def projected(registry,owner,row,policy):
        result, receipts = [], []
        for binding in row["bindings"]:
            if binding["skillId"]!=SKILL:raise HTTPException(409,"This conversation skill needs its native adapter")
            if binding["status"] == "active":
                current = registry.detail(owner, SKILL, workspace=WORKSPACE)
                if not current["enabled"] or current["versionRef"] != binding["versionRef"]:
                    raise HTTPException(409, "This conversation’s skill is no longer enabled at its saved version.")
                skill = ReviewedSkill(SKILL, binding["versionRef"], frozenset(), starter_pack=True)
                decision, stamps = policy.job_decision(owner, WORKSPACE, row["chatId"], skill)
                if decision.status != "approved":
                    raise HTTPException(409, "Socratic tutor is blocked. Review skill permissions to continue.")
                receipts.append((current["installationId"], current["enablementRevision"], stamps))
                body=verified(registry,owner,binding["versionRef"])
            else:
                # A paused projection never loads a body. Keep pause and detach
                # available even after removal of the local package.
                body=""
            from deeptutor_client import SOCRATIC_NATIVE
            result.append({**binding,"nativeName":SOCRATIC_NATIVE,"bodySha256":hashlib.sha256(body.encode()).hexdigest()})
        return result, receipts

    async def project(request,principal,row,previous=None):
        registry,chats,policy,_=stores(request)
        tutor=native(request,principal)
        secret = request.app.state.gateway_config.internal_secret
        def snapshot():
            if require_session(request).session_hash != principal.session_hash:
                raise HTTPException(401, "Session changed. Reopen the conversation.")
            try:
                return projected(registry, principal.owner_id, row, policy)
            except (SkillNotFound, OSError, ValueError):
                raise HTTPException(409, "Review the installed skill in Skills. Your conversation is saved.") from None

        bindings, receipts = snapshot()
        sid = await tutor.open_native(row, bindings, secret)
        try:
            # Reapproval during the native call must not revive the older
            # request. Compare withdrawal stamps and activation, not just IDs.
            if snapshot() != (bindings, receipts):
                raise HTTPException(409, "Skill access changed. Reopen this conversation.")
        except HTTPException as error:
            if (error.status_code == 409 and previous and previous.get("nativeSessionId") == sid
                    and all(item["status"] == "paused" for item in previous["bindings"])):
                # A failed resume/attach must not leave the native projection
                # active while the original saved selection is still inactive.
                passive, _ = projected(registry, principal.owner_id, previous, policy)
                await tutor.open_native(previous, passive, secret)
            raise
        chats.bind_upstream_session(principal.owner_id,WORKSPACE,row["chatId"],sid)
        return {**row_public(chats.get(principal.owner_id,WORKSPACE,row["chatId"])),"href":href(request,sid)}

    @router.post("/open-native")
    async def open_native(value:NativeOpen,request:Request,principal=Depends(require_csrf)):
        registry,chats,_,_=stores(request)
        owner=principal.owner_id
        try:
            if value.chatId:
                if value.start or value.nativeSessionId:raise HTTPException(400,"Choose one conversation")
                row=chats.get(owner,WORKSPACE,value.chatId)
            elif value.start:
                if value.nativeSessionId:
                    existing=next((row for row in chats.list(owner,WORKSPACE) if row.get("nativeSessionId")==value.nativeSessionId),None)
                    if existing:
                        async with locks.setdefault((owner,existing["chatId"]),asyncio.Lock()):
                            # A queued reopen must not undo a pause or removal
                            # committed while another device held the lock.
                            return await project(request,principal,chats.get(owner,WORKSPACE,existing["chatId"]))
                tutor=native(request,principal)
                # A browser cannot bind another account's session: native auth
                # must first confirm this exact session via metadata-only GET.
                if value.nativeSessionId:
                    async with tutor.http() as client:
                        await tutor.verify(client)
                        response=await client.get("/api/sessions/"+value.nativeSessionId+"/organization")
                        if response.status_code!=200:raise HTTPException(404,"Conversation not found")
                created=await create_chat(request,principal)
                row=chats.get(owner,WORKSPACE,created["chatId"])
                if value.nativeSessionId:row={**row,"nativeSessionId":value.nativeSessionId}
            else:raise HTTPException(400,"Choose a conversation or a skill")
            lock=locks.setdefault((owner,row["chatId"]),asyncio.Lock())
            async with lock:
                current=chats.get(owner,WORKSPACE,row["chatId"])
                row={**current,"nativeSessionId":row["nativeSessionId"]} if row.get("nativeSessionId") else current
                return await project(request,principal,row)
        except (ChatNotFound,ValueError):raise HTTPException(404,"Conversation not found") from None
        except (TutorUnavailable,httpx.HTTPError):raise HTTPException(503,"The native conversation could not open. Your saved chat is retained; retry opening it.") from None

    @router.get("/native/{session_id}")
    def native_binding(session_id:str,request:Request,principal=Depends(require_session)):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,160}",session_id):raise HTTPException(400,"Invalid conversation")
        registry,chats,policy,_=stores(request)
        rows=[row for row in chats.list(principal.owner_id,WORKSPACE) if row.get("nativeSessionId")==session_id]
        if not rows:
            return {"chat":None}
        result = row_public(rows[0])
        for item in rows[0]["bindings"]:
            if item["skillId"] == SKILL:
                try:
                    active = registry.detail(principal.owner_id, SKILL, workspace=WORKSPACE)
                    if not active["enabled"] or active["versionRef"] != item["versionRef"]:
                        raise ValueError
                    verified(registry, principal.owner_id, item["versionRef"])
                except (SkillNotFound, HTTPException, OSError, ValueError):
                    result.update(blocked=True, unavailable=True)
                    continue
                try:
                    check_launch(policy, principal.owner_id, result["chatId"], item["versionRef"])
                except (HTTPException, OSError, ValueError):
                    result["blocked"] = True
        return {"chat":result}

    @router.post("/{chat_id}/binding")
    async def change_binding(chat_id:str,value:BindingChange,request:Request,principal=Depends(require_csrf)):
        registry,chats,policy,_=stores(request);owner=principal.owner_id
        lock=locks.setdefault((owner,chat_id),asyncio.Lock())
        async with lock:
            try:
                row=chats.get(owner,WORKSPACE,chat_id)
                if row["revision"]!=value.revision:raise HTTPException(409,"Conversation changed. Reload its skill controls.")
                proposed=copy.deepcopy(row)
                if value.action=="attach":
                    if proposed["bindings"]:raise HTTPException(409,"A skill is already attached")
                    version=await ensure_installed(registry,owner,native(request,principal),policy,chat_id)
                    proposed["bindings"]=[{"skillId":SKILL,"versionRef":version,"status":"active"}]
                else:
                    binding=next((b for b in proposed["bindings"] if b["skillId"]==SKILL),None)
                    if not binding:raise HTTPException(409,"The skill is no longer attached")
                    if value.action=="end":proposed["bindings"].remove(binding)
                    else:binding["status"]="paused" if value.action=="pause" else "active"
                # Project first, then commit the canonical revision under the
                # same per-chat lock used by legacy sends/opening. No transcript
                # mutation or duplicate model turn is involved.
                await project(request,principal,proposed,previous=row)
                changed=chats.change(owner,WORKSPACE,chat_id,revision=row["revision"],action=value.action,skill_id=SKILL,
                    version_ref=proposed["bindings"][0]["versionRef"] if value.action=="attach" else None)
                return row_public(changed)
            except RevisionConflict:raise HTTPException(409,"Conversation changed. Reload its skill controls.") from None
            except (ChatNotFound,ValueError):raise HTTPException(404,"Conversation not found") from None
            except (TutorUnavailable,httpx.HTTPError):raise HTTPException(503,"The skill change could not be saved. Reload its controls and retry.") from None

    @router.get("/{chat_id}")
    async def detail(chat_id: str, request: Request, principal=Depends(require_session)):
        _, chats, _, _ = stores(request)
        try:
            row = chats.get(principal.owner_id, WORKSPACE, chat_id)
        except (ChatNotFound, ValueError):
            raise HTTPException(404, "Conversation not found.") from None
        messages = []
        if row.get("nativeSessionId"):
            tutor = native(request, principal)
            try:
                messages = await tutor.history(row["nativeSessionId"])
            except (httpx.HTTPError, TutorUnavailable):
                raise HTTPException(503, "The linked tutor conversation is unavailable.") from None
        return {**row_public(row), "messages": messages}

    @router.post("/{chat_id}/messages")
    async def send(chat_id: str, message: Message, request: Request, principal=Depends(require_csrf)):
        owner = principal.owner_id
        registry, chats, permissions, prefs = stores(request)
        tutor = native(request, principal)
        try:
            row = chats.get(owner, WORKSPACE, chat_id)
        except (ChatNotFound, ValueError):
            raise HTTPException(404, "Conversation not found.") from None
        lock = locks.setdefault((owner, chat_id), asyncio.Lock())
        if lock.locked():
            raise HTTPException(409, "A reply is already in progress.")
        await lock.acquire()
        try:
            row = chats.get(owner, WORKSPACE, chat_id)
            active = next((b for b in row["bindings"] if b["skillId"] == SKILL and b["status"] == "active"), None)
            if not active:
                raise HTTPException(409, "This conversation has no active Socratic skill.")
            version = active["versionRef"]
            body = verified(registry, owner, version)
            skill = registry.detail(owner, SKILL, workspace=WORKSPACE)

            def still_selected():
                # This channel only sends an explicit skill. It must not
                # inspect or depend on the learner profile.
                try:
                    latest = registry.detail(owner, SKILL, workspace=WORKSPACE)
                    current = chats.get(owner, WORKSPACE, chat_id)
                except (ChatNotFound, SkillNotFound, ValueError):
                    return False
                cookie = request.app.state.gateway_config.session_cookie
                live = request.app.state.gateway_sessions.principal(request.cookies.get(cookie), principal.origin)
                return (latest["enabled"] and latest["versionRef"] == version
                        and latest["enablementRevision"] == skill["enablementRevision"]
                        and current["revision"] == row["revision"]
                        and live is not None and live.session_hash == principal.session_hash)

            resolver = lambda o, s, v: ReviewedManifest(MANIFEST, ReviewedSkill(s, v, frozenset(), starter_pack=True)) if (
                o == owner and s == SKILL and v == version) else None
            turns = SkillTurns(registry, chats, permissions, prefs, resolver)
            args = (owner, WORKSPACE, chat_id, message.text)
            job = dict(engine="tutor", job_id=str(uuid.uuid4()))
            try:
                pin = turns.prepare_job(*args, **job)
            except (SelectionError, SkillNotFound, ValueError, OSError):
                raise HTTPException(409, "This skill needs review in Skills before continuing.") from None
            await tutor.ensure_starter(body)
            if not still_selected():
                raise HTTPException(409, "Conversation or skill changed. Reopen it before sending.")
        except HTTPException:
            lock.release()
            raise
        except (httpx.HTTPError, TutorUnavailable, SkillNotFound, SelectionError, ValueError):
            lock.release()
            raise HTTPException(503, "The tutor or reviewed skill is unavailable.") from None
        except BaseException:
            lock.release()
            raise

        def before_send():
            try:
                turns.resume_job(*args, **job, pin=pin)
            except (ChatNotFound, SkillNotFound, OSError, ValueError):
                raise RevisionConflict("Skill changed before dispatch.") from None
            if not still_selected():
                raise RevisionConflict("Skill selection changed before dispatch.")

        async def events():
            try:
                async for event in tutor.stream(text=message.text, active=True, before_send=before_send,
                                                native_session_id=row.get("nativeSessionId")):
                    if event["type"] == "session":
                        chats.bind_upstream_session(owner, WORKSPACE, chat_id, event["sessionId"])
                    yield json.dumps(event, ensure_ascii=False) + "\n"
            except RevisionConflict:
                yield json.dumps({"type": "error", "message": "Conversation or skill changed. Reopen it before sending."}) + "\n"
            except (httpx.HTTPError, TutorUnavailable, WebSocketException, TimeoutError, ValueError):
                yield json.dumps({"type": "error", "message": "The tutor connection ended. Check model settings and reload the conversation."}) + "\n"
            finally:
                lock.release()
        return StreamingResponse(events(), media_type="application/x-ndjson",
                                 headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"})

    return router


def register_skill_check(app):
    """Private native worker check. Never expose a chat, a file or a grant."""
    config = app.state.gateway_config
    root = config.state_dir
    registry = SkillRegistry(root / "skills")

    def reviewed(owner, skill, version):
        if (owner, skill) != (config.local_subject, SKILL):
            return None
        notice = registry.read(owner, SKILL, "LICENSE.md", version_ref=version, inherited_notice=True)
        if (git_blob(registry.read(owner, SKILL, version_ref=version)) != SOCRATIC_BLOB
                or git_blob(notice) != LICENSE_BLOB):
            return None
        return ReviewedManifest(MANIFEST, ReviewedSkill(SKILL, version, frozenset(), starter_pack=True))

    app.state.skill_dispatch = SkillTurns(
        registry, SkillChats(root / "skill-chats"), SkillPermissions(root / "skill-permissions"),
        SkillPreferences(root / "skill-preferences"), reviewed, review_store=app.state.connection_vault)

    @app.post("/internal/skills/check", include_in_schema=False)
    def check(request: Request, value: dict):
        config = request.app.state.gateway_config
        secret = config.internal_secret
        if not (config.local_workspace and len(secret) >= 32 and hmac.compare_digest(
                secret.encode(), request.headers.get("x-gateway-internal-secret", "").encode())):
            raise HTTPException(404, "Not found")
        owner = config.local_subject
        try:
            schedule = value.get("schedule")
            fields = {"chatId", "session", "bindings", "job", "pin"}
            if schedule is not None:
                if not isinstance(schedule, str) or not schedule.strip() or len(schedule) > 256:
                    raise ValueError
                fields.add("schedule")
            if set(value) != fields:
                raise ValueError
            chat_id = value["chatId"]
            sid = value["session"]
            if not sid or not isinstance(value["job"], str) or not value["job"] or len(value["job"]) > 256:
                raise ValueError
            root = config.state_dir
            chats = SkillChats(root / "skill-chats")
            row = chats.get(owner, WORKSPACE, chat_id)
            if row.get("nativeSessionId") != sid or len(row["bindings"]) != 1:
                raise ValueError
            binding, = row["bindings"]
            if binding["skillId"] != SKILL or binding["status"] != "active":
                raise ValueError
            registry = SkillRegistry(root / "skills")
            version = binding["versionRef"]
            from deeptutor_client import SOCRATIC_NATIVE
            body = prompt_body(registry.read(owner, SKILL, version_ref=version).decode())
            notice = registry.read(owner, SKILL, "LICENSE.md", version_ref=version, inherited_notice=True)
            expected = dict(binding, nativeName=SOCRATIC_NATIVE, bodySha256=hashlib.sha256(body.encode()).hexdigest())
            if (value["bindings"] != [expected] or git_blob(notice) != LICENSE_BLOB or
                    git_blob(registry.read(owner, SKILL, version_ref=version)) != SOCRATIC_BLOB):
                raise ValueError

            turns = app.state.skill_dispatch
            # No learner message crosses the worker boundary. The canonical
            # active binding, job and native session determine this selection.
            scope = owner, WORKSPACE, chat_id
            current = value["pin"]
            if schedule is not None:
                steps = (SkillDispatch(value["job"], "chat-reminder", SKILL, version, frozenset(), schedule),)
                if current is None:
                    current = turns.prepare_dispatch(*scope, engine="tutor", steps=steps)
                else:
                    turns.resume_dispatch(*scope, engine="tutor", steps=steps, pin=current)
            elif current is None:
                current = turns.prepare_job(*scope, "", engine="tutor", job_id=value["job"])
            else:
                turns.resume_job(*scope, "", engine="tutor", job_id=value["job"], pin=current)
            if ((value["pin"] is not None and value["pin"] != current)
                    or chats.get(owner, WORKSPACE, chat_id) != row):
                raise ValueError
        except (ChatNotFound, SkillNotFound, ValueError, TypeError, KeyError, OSError, TutorUnavailable):
            raise HTTPException(409, "Skill access changed. Reopen Skills.") from None
        return {"pin": current}
