"""Rehearse the reviewed starter in the disposable private restore fixture only."""
import base64
import hashlib
import json
from pathlib import Path
import re


def verify_starter(project, compose, request, csrf, check_permissions=None):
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

    def after_restore(headers):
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
