"""Rehearse the reviewed starter in the disposable private restore fixture only."""
import base64
import hashlib
import json
from pathlib import Path
import re


def verify_starter(project, compose, request, csrf, check_permissions=None, *, paired=False, upgrade=False):
    if not re.fullmatch("camus-runtime-smoke-[0-9a-f]{10}", project):
        raise ValueError("An isolated rehearsal is required")
    root = Path(__file__).resolve().parents[2] / ".phase0-artifacts/ui-reviewed-socratic"

    def verified(file, pin):
        value = (root / file).read_bytes()
        assert hashlib.sha1(b"blob " + str(len(value)).encode() + b"\0" + value).hexdigest() == pin
        return base64.b64encode(value).decode("ascii")

    source = verified("SKILL.md", "93bb7befeb73c41b4354175f9ef765547d4f3506")
    notice = verified("LICENSE.md", "cb7afe58fa6a98b61f7a572e3318b98c28f91955")
    compose("exec", "-T", "-w", "/tmp/gateway", "gateway", "python", "-B", "-c", """
import base64,io,json,sys,zipfile
from identity import GatewayConfig
from skill_registry import SkillRegistry,ReviewedImport
from skill_archives import inspect_zip
from deeptutor_client import git_blob, SOCRATIC_BLOB, LICENSE_BLOB
cfg=GatewayConfig.from_env()
owner=cfg.local_subject
registry=SkillRegistry(cfg.state_dir / 'skills')
assert cfg.local_workspace and [s['skillId'] for s in registry.list(owner)]==['study-package']
source,notice=map(base64.b64decode,json.load(sys.stdin))
assert git_blob(source)==SOCRATIC_BLOB and git_blob(notice)==LICENSE_BLOB
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w') as archive:
    archive.writestr('socratic-tutor/SKILL.md',source)
    archive.writestr('LICENSE.md',notice)
data=buf.getvalue()
registry.install(owner,data,ReviewedImport(inspect_zip(data).sha256,'socratic-tutor/SKILL.md',
    'socratic-tutor','Socratic tutor',('MIT',),('LICENSE.md',),'owner-vertical-slice',
    'OWNER-2026-11-29-SOCRATIC',True))
registry.set_enabled(owner,'personal','socratic-tutor',True,expected_revision=0)
""", input=json.dumps([source,notice]).encode())
    status, body = request("POST", "/gateway/skill-chats/open-native", json.dumps({"start":True}),
                           {"X-CSRF-Token":csrf})
    assert status == 200, ("native starter", status)
    chat = json.loads(body)
    sid = chat["nativeSessionId"]
    assert sid == "camus_" + chat["chatId"].replace("-", "")

    def verify_job(job, expected=None, allowed=True, *, schedule=None):
        # Read the projection saved by the native service through its own
        # session API. A new process then calls the packaged worker against
        # the live private gateway without ever asking for a model turn.
        status, body = request("GET", "/native/tutor/api/sessions/" + sid + "/organization?dt_workspace=")
        assert status == 200, ("session", status)
        saved = json.loads(body)["session"]["preferences"]["camus_skill_chat"]
        assert saved["chatId"] == chat["chatId"]
        result = compose("exec","-T","tutor-core-api","python","-B","-c","""
import asyncio, json, sys
sys.path.insert(0,"/bridge")
from skill_chat_route import check_skill_job
sid,saved,job,expected,allowed,schedule=json.load(sys.stdin)
class Projection:
    async def get_session(self, key):
        assert key==sid
        return {"preferences":{"camus_skill_chat":saved}}
try:
    pin=asyncio.run(check_skill_job(Projection(),sid,job,expected,schedule_id=schedule))
except RuntimeError:
    assert not allowed
    print("refused")
else:
    assert allowed and pin and (not expected or pin==expected)
    print(pin)
""", input=json.dumps([sid,saved,job,expected,allowed,schedule]).encode())
        answer = result.stdout.decode().strip().splitlines()[-1]
        assert (re.fullmatch("[a-f0-9]{64}",answer) if allowed else answer=="refused")
        return answer

    if check_permissions:
        before = verify_job("before-permission-review")
        check_permissions(sid)
        verify_job("before-permission-review", before, False)
    pin = verify_job("saved-turn")
    reminder = verify_job("cron-saved", schedule="weekly")
    verify_job("cron-saved", reminder, False, schedule="another")
    verify_job("cron-saved", reminder, False)

    # Separate, disposable package decisions. Both must survive service
    # replacement, including the absence of a grant on the pending package.
    def hub(route, data, headers, expected=200):
        status, body = request("POST", "/gateway/skill-library/"+route, json.dumps(data), headers)
        assert status == expected, (route, status)
        return json.loads(body)

    def packages(headers):
        review = hub("permissions/review", {"chatId": None}, headers)
        return {r["skillId"]: r["status"] for r in review["packages"] if r.get("guidance")}, review["review"]

    def picker(engine):
        status, body = request("GET", "/gateway/skill-library/guidance/"+engine)
        assert status == 200 and b"illustrated example" not in body
        return json.loads(body)

    if check_permissions:
        import io, zipfile
        before_headers = {"X-CSRF-Token": csrf}
        for name in ("saved-method", "pending-method"):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                archive.writestr("demo/SKILL.md", "---\nname: " + name + "\n---\nUse an illustrated example.")
                archive.writestr("LICENSE", "SPDX-License-Identifier: MIT")
                if name == "pending-method" and not upgrade:
                    archive.writestr("unfinished/SKILL.md", "---\nname: unfinished-method\n---\nAsk another question.")
            payload = {"archive": base64.b64encode(data.getvalue()).decode()}
            if name == "saved-method":
                saved_payload = payload
            ticket = hub("imports/preview", payload, before_headers)
            package = dict(token=ticket["token"], selected="demo/SKILL.md")
            review = hub("imports/details", package, before_headers)
            decision = dict(package, confirmed=True, licenses=["MIT"], review=review["review"])
            if name == "pending-method" and not upgrade:
                pending_payload = payload
                left = hub("imports/install", dict(decision, continueCollection=True), before_headers)["remaining"]
                pending_ref = left["previewRef"]
                assert left["paths"] == ["unfinished/SKILL.md"]
            else:
                hub("imports/install", decision, before_headers)
            status, body = request("GET", "/gateway/skill-library?dt_workspace=")
            assert status == 200
            row, = [r["package"] for r in json.loads(body)["skills"] if r["id"]=="installed:"+name]
            identity = {k: row[k] for k in ("skillId","installationId","revision","scopeRevision")}
            hub("packages/manage", dict(identity, action="enable", target=None), before_headers)
        hub("permissions/decide", dict(skillId="saved-method", chatId=None,
            decision="always-allow", review=packages(before_headers)[1]), before_headers)
        saved_method, = picker("tutor")
        assert saved_method["title"] == "saved-method"
        expected_classroom = [saved_method] if paired else []
        assert picker("classroom") == ([] if upgrade else expected_classroom)

    def change_grant(headers, worker, choice):
        state = hub("permissions/review", {"chatId":None}, headers)
        row, = [r for r in state["workers"] if r["worker"] == worker]
        result = hub("permissions/decide", {"chatId":None, "skillId":row["token"],
                     "decision":choice, "review":state["review"]}, headers)
        value, = [r for r in result["workers"] if r["worker"] == worker]
        assert value["approved"] == (choice == "always-allow")
        return value.get("id")

    def pause_saving(headers, paused):
        state = hub("permissions/review", {"chatId": None}, headers)
        assert state["pausedOperations"] == ([] if paused else ["workspace-write"])
        result = hub("permissions/decide", {"chatId": None, "skillId": "workspace-write",
                     "decision": "pause-operation" if paused else "resume-operation",
                     "review": state["review"]}, headers)
        assert result["pausedOperations"] == (["workspace-write"] if paused else [])
        return {r["worker"]: r["id"] for r in result["workers"] if r["approved"]}

    def readers(grants, allowed, *, save=True):
        # Use the actual packaged clients with their own reader identities.
        # Neither the instruction text nor any credential leaves the stack.
        username = compose("exec","-T","gateway","printenv","GATEWAY_LOCAL_USERNAME").stdout.decode().strip()
        assert username and len(username) <= 128
        compose("exec","-T","tutor-core-api","python","-B","-c","""
import httpx, json, sys
from deeptutor.services.camus_skill_guard import _read_coach
name, selections, ok, save = json.load(sys.stdin)
with httpx.Client(base_url='http://gateway:8000', timeout=5, trust_env=False) as client:
    for alias in selections:
        try:
            answer = _read_coach(client, name, alias)
        except RuntimeError:
            assert not ok
        else:
            assert ok and len(answer)>100
        if save and not alias.startswith("cs-coach-"):
            import os
            result = client.post("/internal/skills/partner-answer",
                headers={"X-Camus-Reader":os.environ["GATEWAY_INTERNAL_SECRET"]},
                json=dict(owner=name,id=alias,run="8"*64,text="One reviewed answer"))
            assert result.status_code == (200 if ok and alias.startswith("cs-save-") else 409)
""", input=json.dumps([username, [v for k,v in grants.items() if k != "classroom"], allowed, save]).encode())
        if "classroom" in grants:
            compose("exec","-T","classroom","node","-e","""
const [id,expected]=process.argv.slice(1);
fetch("http://gateway:8000/internal/skills/instructions/classroom",{
 method:"POST", headers:{"Content-Type":"application/json","X-Camus-Reader":process.env.CAMUS_CLASSROOM_SKILLS_KEY},
 body:JSON.stringify({owner:"user:"+process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT,ids:[id]})
}).then(async res=>{
 if(expected==="deny"){if(res.status!==409)process.exitCode=1;return;}
 const rows=await res.json();
 if(!res.ok || rows.length!==1 || rows[0].id!==id || rows[0].body.length<100)process.exitCode=1;
}).catch(()=>{process.exitCode=1;});
""",grants["classroom"],"allow" if allowed else "deny")

    grants = {}
    if check_permissions:
        for actor in (["partner","classroom"] if paired and not upgrade else ["partner"]):
            grants[actor] = change_grant(before_headers, actor, "always-allow")
        copies = []
        if not upgrade:
            channels = ("telegram","slack","mattermost","feishu","napcat","whatsapp","zulip","msteams","wecom","qq","dingtalk")
            for actor in ("save", *channels, *("save-"+ch for ch in channels),
                          "save-card", *("save-card-"+ch for ch in channels)):
                grants[actor] = change_grant(before_headers, actor, "always-allow")
            for data in [dict(kind="version",handle="my-restored",description="Test",instructions="Study one."),
                         dict(kind="version",handle="my-restored",description="Test",instructions="Study two."),
                         dict(kind="page",sourceId="chat_1",artifactId="b"*64),
                         dict(kind="file",sourceId="chat_1",artifactId="c"*64),
                         dict(kind="sessions",sourceId="run-1"),
                         dict(kind="trial",engine="classroom",model="Offline",provider="Simulated",
                              instructions="Study one.",question="How?",text="One step."),
                         dict(kind="classroom",text="Simulated Classroom result.")]:
                ref = hub("saved/save", data, before_headers)
                copies.append((dict(id=ref["id"],revision=ref["revision"]), data))
        readers(grants, True)
        if not upgrade:
            writing = {k:v for k,v in grants.items() if k.startswith("save")}
            reading = {k:v for k,v in grants.items() if k not in writing}
            assert len(writing) == 2 * (1 + len(channels))
            assert pause_saving(before_headers, True) == reading
            readers(writing, False)

    def worker(stage, state):
        source_file = Path(__file__).with_name("check_delegated_restore.py")
        result = compose("exec", "-T", "-w", "/tmp/gateway", "gateway", "python", "-B", "-",
                         stage, json.dumps(state), input=source_file.read_bytes())
        return json.loads(result.stdout.decode().splitlines()[-1])

    if check_permissions:
        pending_jobs = worker("request", {})

    def after_restore(headers):
        if check_permissions:
            decisions = worker("decide", pending_jobs)
            resumed = worker("resume", decisions)
            worker("withdrawn", resumed)
            print("Both delegated queues restored, new worker reviews required, stale schedules refused", flush=True)
            if not upgrade:
                readers(writing, False)
                readers(reading, True)
                restored = pause_saving(headers, False)
                assert set(restored) == set(grants)
                assert all(restored[k] != v for k,v in writing.items())
                readers(writing, False)
                grants.update(restored)
                readers(grants, True, save=False)
                print("Paused twenty-four writers across restart and refused retired grants after resume", flush=True)
                hub("imports/resume", dict(previewRef=pending_ref), headers, 409)
                again = hub("imports/preview", pending_payload, headers)
                assert {r["path"]: r.get("registered") for r in again["labels"]} == {
                    "demo/SKILL.md": "installed", "unfinished/SKILL.md": None}
                unfinished = hub("imports/details", dict(token=again["token"], selected="unfinished/SKILL.md"), headers)
                assert not unfinished["blocked"] and not unfinished["staged"]
                assert "unfinished-method" not in packages(headers)[0]
                print("Recovered one remaining entry after replacing the service without applying any decision", flush=True)
            else:
                readers(grants, True)
            for ref, data in copies:
                row = hub("saved/open",ref,headers)
                assert all(row[k] == v for k,v in data.items())
            if copies:
                # The answer/card matrix now exceeds the first page. Follow
                # the same exclusive cursor as Skills before removing fixtures.
                saved = []
                while True:
                    query = {"before":saved[-1]["id"]} if saved else {}
                    page = hub("saved/list",query,headers)
                    saved.extend(page)
                    assert len({row["id"] for row in saved}) == len(saved)
                    if len(page) < 20:
                        break
                assert len(saved) >= 2 * (1 + len(channels)) > 20
                answers = [r for r in saved if r["kind"]=="partner"]
                assert sorted(r["channel"] for r in answers) == sorted(("partner", *channels))
                cards = [r for r in saved if r["kind"]=="card"]
                assert sorted(r["channel"] for r in cards) == sorted(r["channel"] for r in answers)
                for answer in answers+cards:
                    ref = dict(id=answer["id"],revision=answer["revision"])
                    assert hub("saved/open",ref,headers)["text"] == "One reviewed answer"
                print("Versions and outputs restored independently with the original content",flush=True)
            for actor in reversed(grants):
                change_grant(headers, actor, "revoke")
            readers(grants, False)
            for actor in grants:
                assert change_grant(headers, actor, "always-allow") != grants[actor]
            readers(grants, False)
            for actor in reversed(grants):
                change_grant(headers, actor, "revoke")
            print("Worker grants survived restoration and retired selections stayed withdrawn", flush=True)
            states, ticket = packages(headers)
            assert states == {"saved-method": "approved", "pending-method": "ask"}, states
            assert picker("tutor") == [saved_method] and picker("classroom") == expected_classroom
            if upgrade:
                # The actual service reads its own private identity. Neither
                # key nor package text is returned to the browser or host.
                compose("exec", "-T", "classroom", "node", "-e", """
const id = process.argv[1];
fetch('http://gateway:8000/internal/skills/instructions/classroom', {
  method:'POST', headers:{'Content-Type':'application/json','X-Camus-Reader':process.env.CAMUS_CLASSROOM_SKILLS_KEY},
  body:JSON.stringify({owner:'user:'+process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT,ids:[id]})
}).then(async res=>{
  const rows=await res.json();
  if(!res.ok || rows.length!==1 || rows[0].id!==id || rows[0].body!=='Use an illustrated example.')process.exitCode=1;
}).catch(()=>{process.exitCode=1});
""", saved_method["id"])
                print("Restored Classroom read the approved instructions with its new dedicated key", flush=True)
            hub("permissions/decide", dict(skillId="saved-method", chatId=None,
                decision="revoke", review=ticket), headers)
            for engine in ("tutor", "classroom"):
                assert not picker(engine)
                hub("select", dict(engine=engine, workspace="", layer="package",
                    id=saved_method["id"], confirm=None), headers, 404 if engine == "classroom" and not paired else 409)
            print("Both restored pickers kept explicit approval, withheld pending access and rejected stale selections", flush=True)
            if copies:
                def installed():
                    status, body = request("GET", "/gateway/skill-library?dt_workspace=")
                    assert status == 200
                    row, = [r for r in json.loads(body)["skills"] if r["id"] == "installed:saved-method"]
                    return row["versionRef"], row["package"]

                def verify_outputs():
                    for ref, data in copies:
                        opened = hub("saved/open", ref, headers)
                        assert all(opened[k] == v for k, v in data.items())
                    for answer in answers + cards:
                        ref = dict(id=answer["id"], revision=answer["revision"])
                        assert hub("saved/open", ref, headers)["text"] == "One reviewed answer"

                version, original = installed()
                fields = {k:original[k] for k in ("skillId","installationId","revision","scopeRevision")}
                hub("packages/manage", dict(fields, action="remove", target=None), headers)
                verify_outputs()
                fresh = hub("imports/preview", saved_payload, headers)
                item = dict(token=fresh["token"], selected="demo/SKILL.md")
                review = hub("imports/details", item, headers)
                hub("imports/install", dict(item, confirmed=True, licenses=["MIT"], review=review["review"]), headers)
                current_version, current = installed()
                assert version == current_version and original["installationId"] != current["installationId"]
                assert not current["enabled"] and not picker("tutor") and not picker("classroom")
                verify_outputs()
                for ref, _ in copies:
                    hub("saved/remove",ref,headers)
                    hub("saved/open",ref,headers,409)
                for answer in answers + cards:
                    hub("saved/remove",dict(id=answer["id"],revision=answer["revision"]),headers)
                print("Preserved 31 original output and version references through removal and disabled reinstall", flush=True)
        assert verify_job("saved-turn", pin) == pin
        assert verify_job("cron-saved", reminder, schedule="weekly") == reminder

        def manage(action):
            status, body = request("GET", "/gateway/skill-library?dt_workspace=")
            assert status == 200
            row, = [r for r in json.loads(body)["skills"] if r["id"]=="installed:socratic-tutor"]
            assert row["review"] == "verified-starter-prompt"
            data = {k: row["package"][k] for k in ("skillId","installationId","revision","scopeRevision")}
            data.update(action=action,target=None)
            status, _ = request("POST", "/gateway/skill-library/packages/manage", json.dumps(data),headers)
            assert status == 200, (action,status)

        manage("disable")
        verify_job("saved-turn", pin, False)
        verify_job("cron-saved", reminder, False, schedule="weekly")
        manage("enable")
        verify_job("saved-turn", allowed=False)
        verify_job("later-turn")
        verify_job("cron-saved", allowed=False, schedule="weekly")
        later = verify_job("cron-next", schedule="weekly")
        manage("remove")
        verify_job("cron-next", later, False, schedule="weekly")
        print("Scheduled skill identity, withdrawal and changed activation verified after restore", flush=True)
        verify_job("later-turn", allowed=False)
        for action in ("pause", "end"):
            data = {"action":action,"revision":chat["revision"]}
            status, body = request("POST", "/gateway/skill-chats/"+chat["chatId"]+"/binding",
                                   json.dumps(data),headers)
            assert status == 200, (action,status)
            chat.update(json.loads(body))
        assert not chat["bindings"] and chat["nativeSessionId"] == sid
        status,_ = request("GET", "/native/tutor/api/sessions/"+sid+"/organization?dt_workspace=")
        assert status == 200
        print("Restored native starter job, stale work refused, original session retained",flush=True)
    return after_restore
