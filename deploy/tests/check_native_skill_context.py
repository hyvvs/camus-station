"""Offline real native SQLite + skill package contract; no credentials/network."""
import asyncio,hashlib,tempfile
from pathlib import Path
from unittest.mock import patch
from deeptutor.services.session.sqlite_store import SQLiteSessionStore
from deeptutor.services.skill.service import SkillService
from skill_chat_route import KEY,SOCRATIC,kept_skill_manifest

async def check():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp);store=SQLiteSessionStore(root/"sessions.sqlite3")
  session=await store.create_session(title="Public test",session_id="test-native-skill")
  package=root/"skills"/SOCRATIC;package.mkdir(parents=True)
  body="Ask one question at a time.";(package/"SKILL.md").write_text(body,encoding="utf-8")
  service=SkillService(root=root/"skills",builtin_root=None)
  binding={"skillId":"socratic-tutor","nativeName":SOCRATIC,"versionRef":"sha256:"+"a"*64,"status":"active","bodySha256":hashlib.sha256(body.encode()).hexdigest()}
  await store.update_session_preferences(session["id"],{"unrelated":{"preserve":True},KEY:{"chatId":"synthetic","bindings":[binding]}})
  with patch("deeptutor.services.skill.runtime.resolve_runtime_skill",return_value=service):
   active=await kept_skill_manifest(store,session["id"],"Original native manifest")
   assert active.startswith("Original native manifest") and body in active
   (package/"SKILL.md").write_text("Changed guidance",encoding="utf-8")
   try:await kept_skill_manifest(store,session["id"],"Original")
   except ValueError:pass
   else:raise AssertionError("Changed pin accepted")
  binding["status"]="paused";await store.update_session_preferences(session["id"],{KEY:{"bindings":[binding]}})
  with patch("deeptutor.services.skill.runtime.resolve_runtime_skill",side_effect=AssertionError("Paused skill loaded")):
   paused=await kept_skill_manifest(store,session["id"],"Original")
   assert "paused or ended" in paused and body not in paused
  binding["status"]="active";await store.update_session_preferences(session["id"],{KEY:{"bindings":[binding]}})
  with patch("deeptutor.services.skill.runtime.resolve_runtime_skill",side_effect=PermissionError("Native grant denied")):
   try:await kept_skill_manifest(store,session["id"],"Original")
   except PermissionError:pass
   else:raise AssertionError("Native scope bypassed")
  await store.update_session_preferences(session["id"],{KEY:{"bindings":[]}})
  assert "paused or ended" in await kept_skill_manifest(store,session["id"],"Original")
  assert (await store.get_session(session["id"]))["preferences"]["unrelated"]=={"preserve":True}
  assert await store.get_messages(session["id"])==[]
  from fastapi import FastAPI,Header,HTTPException
  from fastapi.testclient import TestClient
  from skill_chat_route import install_skill_chat_route
  from unittest.mock import patch as mock
  (package/"SKILL.md").write_text(body,encoding="utf-8");binding["status"]="active"
  app=FastAPI()
  async def guard(authorization:str=Header(default="")):
   if authorization!="Bearer synthetic-native":raise HTTPException(401)
  import os
  with mock.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":"1","GATEWAY_INTERNAL_SECRET":"s"*40}),mock("deeptutor.services.session.get_session_store",return_value=store),mock("deeptutor.services.skill.get_skill_service",return_value=service):
   install_skill_chat_route(app,guard,lambda:True)
   with TestClient(app) as client:
    payload={"chatId":"00000000-0000-0000-0000-000000000001","bindings":[binding]}
    assert client.post("/internal/camus/skill-chat",json=payload).status_code==404
    assert client.post("/internal/camus/skill-chat",json=payload,headers={"X-Gateway-Internal-Secret":"s"*40}).status_code==401
    headers={"X-Gateway-Internal-Secret":"s"*40,"Authorization":"Bearer synthetic-native"}
    response=client.post("/internal/camus/skill-chat",json=payload,headers=headers)
    assert response.status_code==200,response.status_code
    sid=response.json()["nativeSessionId"]
    assert client.post("/internal/camus/skill-chat",json=payload,headers=headers).json()["nativeSessionId"]==sid
    assert await store.get_messages(sid)==[]
 print("PASS private native projection requires internal secret plus native auth; idempotent native session creation; no user message submitted")
 print("PASS actual native SQLite preference persistence, original manifest retained, real playbook body loaded, changed pin/native grant denial, pause/end, unrelated preferences and empty transcript preserved")
asyncio.run(check())
