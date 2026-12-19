"""Source-bound ordinary turns. Keep the engine's turn, store and cancellation lifecycle."""
import asyncio
import hmac
import os
import re

import httpx
from fastapi import Depends, HTTPException, Request

KEY = "camus_passage"
CHANGED = "Review the source in Study a passage or disconnect it before continuing."


def restrict(payload, handle):
    if (not isinstance(handle,str) or not re.fullmatch("[a-f0-9]{64}",handle)
            or payload.get("regenerate") or payload.get("persist_user_message") is False
            or payload.get("capability","chat") not in ("chat",None,"")
            or any(payload.get(k) for k in ("attachments","attachment_ids","reading_material_id",
                    "side_chat_context","mastery_path_id","parent_session_id","tool_choice"))):
        raise RuntimeError("This chat is using one passage. Send a new text question or disconnect the passage first.")
    content = payload.get("content")
    if not isinstance(content,str) or not content.strip() or len(content)>1000:
        raise RuntimeError("Ask a text question of up to 1,000 characters about the selected passage.")
    # Allowlist the learner text and native submission identity, never nested
    # tools, agent instructions, history, file references or capability options.
    keep = {k:payload[k] for k in ("session_id","workspace_id","client_submission_id","content") if k in payload}
    return dict(keep,capability="chat",config={},knowledge_bases=[],skills=[],mcp=[],
                tools=[],auto_route=False,preserve_session_preferences=True)


def restrict_turn(payload, handle, replacement):
    # The native preparer already extracted task links before reading the session.
    # Refuse attempts to attach tasks or replace an earlier answer at admission.
    if replacement is not None or (payload.get("config") or {}).get("linked_task_ids") is not None:
        raise RuntimeError("Disconnect the passage before linking tasks or regenerating a reply.")
    request = restrict(payload, handle)
    request["_camus_passage"] = handle
    return request, {}, False


async def ask(handle,sid,question):
    try:
        async with httpx.AsyncClient(base_url="http://gateway:8000",trust_env=False,
                                     timeout=120,follow_redirects=False) as client:
            response = await client.post("/internal/study/question",
                headers={"X-Gateway-Internal-Secret":os.environ["GATEWAY_INTERNAL_SECRET"]},
                json={"handle":handle,"session":sid,"question":question})
            if response.status_code==200:
                data = response.json()
                if isinstance(data.get("text"),str) and data["text"]:
                    return data["text"]
    except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
        pass
    raise RuntimeError(CHANGED)


async def execute(manager, execution):
    from deeptutor.core.stream import StreamEvent, StreamEventType
    sid, payload = execution.session_id, execution.payload
    handle = payload.get("_camus_passage")

    async def current():
        session = await manager.store.get_session(sid)
        if not session or (session.get("preferences") or {}).get(KEY) != handle:
            raise RuntimeError(CHANGED)

    await current()
    if handle is None:
        return False
    if execution.capability!="chat" or payload.get("regenerate"):
        raise RuntimeError(CHANGED)
    question = payload["content"]
    text = await ask(handle,sid,question)
    await current()
    if execution.lease_lost:
        raise asyncio.CancelledError
    # The source answer is literal text, never an executable tool or skill event.
    user = await manager.store.add_message(sid,role="user",content=question,capability="chat",
                                            metadata={"camus_source_turn":True})
    assistant = await manager.store.add_message(sid,role="assistant",content=text,capability="chat",
                                                 parent_message_id=user,metadata={"camus_source_turn":True})
    await manager.store.link_turn_message(execution.turn_id,assistant)
    await manager._publish_live_event(execution,StreamEvent(type=StreamEventType.CONTENT,
                                                           source="chat",content=text))
    await manager._flush_buffered_events(execution)
    if not await manager._transition_execution(execution,"completed"):
        execution.lease_lost = True
        raise asyncio.CancelledError
    await manager._publish_live_event(execution,StreamEvent(type=StreamEventType.DONE,source="chat",
        metadata={"status":"completed","user_message_id":user,"assistant_message_id":assistant}))
    await manager._flush_buffered_events(execution)
    return True


# Background Memory builds its own account-wide SQLite projection independently
# of the turn's L1 trace. Keep the existing identity, workspace and stamp rules.
def memory_chats(adapters):
    import sqlite3
    from contextlib import closing

    result = []
    for qualifier, path in adapters._iter_chat_dbs():
        if not path.exists():
            continue
        try:
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
                db.execute("BEGIN")
                columns = {r[1] for r in db.execute("PRAGMA table_info(messages)")}
                # Older databases predate source messages. Never expose a malformed
                # metadata row to a model if its marker cannot be read.
                visible = "1" if "metadata_json" not in columns else """
                    CASE WHEN metadata_json IS NULL OR metadata_json='' THEN 1
                         WHEN json_valid(metadata_json) THEN
                             json_extract(metadata_json, '$.camus_source_turn') IS NULL
                         ELSE 0 END"""
                sessions = db.execute("SELECT id,title,updated_at FROM sessions ORDER BY updated_at DESC")
                for sid, title, updated in sessions:
                    blocks, count, last = [], 0, 0
                    rows = db.execute(f"""SELECT id, role, CASE WHEN {visible} THEN content END
                        FROM messages WHERE session_id=? ORDER BY created_at ASC, id ASC""", (sid,))
                    for last, role, body in rows:
                        if body is None:
                            continue
                        count += 1
                        if body.strip():
                            blocks.append(f"### {role}\n{body.strip()}")
                    meta = {"session_id":sid, "message_count":count}
                    if qualifier:
                        meta["workspace_id"] = qualifier.removeprefix("ws:").removesuffix(":")
                    result.append(adapters.Entity(id=qualifier+sid,label=title or sid,
                        ts=adapters._iso(updated),content="\n\n".join(blocks),metadata=meta,
                        fingerprint=adapters._sha1(last,updated)))
        except sqlite3.Error:
            adapters.logger.warning("Skipping an unavailable Chat memory snapshot")
    return result


def install_memory_filter():
    from deeptutor.services.memory.snapshot import adapters
    adapters._READERS["chat"] = lambda: memory_chats(adapters)


def supports_binding(preparer, executor, hints):
    # A checkout-mounted bridge can run against an older frozen personal
    # image. Never advertise binding unless all three native hooks are present.
    from inspect import unwrap

    def uses(function, marker):
        code = getattr(unwrap(function), "__code__", None)
        return bool(code and (marker in code.co_names or marker in code.co_consts))

    return (uses(getattr(preparer, "start_turn", None), "restrict_turn")
            and uses(getattr(executor, "_run_turn", None), "source_execution_extension")
            and uses(getattr(hints, "_collect", None), KEY))


def install_source_chat(app, require_learning, auth_enabled):
    if os.environ.get("CAMUS_LOCAL_WORKSPACE")!="1" or not auth_enabled():
        return
    from deeptutor.services.session import get_session_store
    from deeptutor.services.session.turns import TurnExecutor, TurnRequestPreparer

    from deeptutor.services import chat_hints
    if not supports_binding(TurnRequestPreparer, TurnExecutor, chat_hints):
        return

    install_memory_filter()
    TurnRequestPreparer.restrict_turn = staticmethod(restrict_turn)
    TurnExecutor.source_execution_extension = execute
    lock = asyncio.Lock()

    @app.post("/internal/camus/source-chat",include_in_schema=False,dependencies=[Depends(require_learning)])
    async def binding(request:Request):
        secret = os.environ.get("GATEWAY_INTERNAL_SECRET","")
        if len(secret)<32 or not hmac.compare_digest(secret.encode(),request.headers.get("x-gateway-internal-secret","").encode()):
            raise HTTPException(404)
        data = await request.json()
        sid = data["session"]
        store = get_session_store()
        async with lock:
            session = await store.get_session(sid)
            if not session:
                raise HTTPException(404)
            prefs = session.get("preferences") or {}
            if (prefs.get("workspace_id") or "") != data["workspace"]:
                raise HTTPException(409)
            handle = prefs.get(KEY)
            if "handle" in data:
                if data["expected"]!=handle or await store.get_active_turn(sid):
                    raise HTTPException(409)
                handle = data["handle"]
                if handle is not None and not re.fullmatch("[a-f0-9]{64}",handle):
                    raise HTTPException(400)
                if not await store.update_session_preferences(sid,{KEY:handle}):
                    raise HTTPException(409)
            return {"handle":handle}
