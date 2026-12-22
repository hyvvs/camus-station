"""Synthetic gateway and optional real, networkless containers. No owner state."""
from dataclasses import replace
from pathlib import Path
import os
import sys
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name) for name in (
    "deploy/desktop","packages/contracts/python","services/gateway","services/gateway/tests")]
import httpx
from fastapi.testclient import TestClient
import test_skill_imports as fixture
from local_skill_runner import LocalSkillRunner, ContainerError, LIMIT
from local_skill_trials import attach_local_trials, create_local_app
from skill_permissions import SkillPermissions

RUN = "/gateway/skill-library/local-trials/"
SAVED = "/gateway/skill-library/saved/"
LIVE = os.getenv("CAMUS_TEST_LOCAL_SKILL_CONTAINERS") == "1"


class Trials(unittest.TestCase):
    url = fixture.ImportTests.url
    native = fixture.ImportTests.native
    post = fixture.ImportTests.post
    preview = fixture.ImportTests.preview
    review = fixture.ImportTests.review
    selection = fixture.ImportTests.selection
    current = fixture.ImportTests.current
    remote = fixture.ImportTests.remote

    def setUp(self):
        fixture.ImportTests.setUp(self)
        self.config = replace(self.config, local_workspace=True)
        self.app = fixture.library.create_app(self.config)
        self.app.state.skill_library.transport = httpx.MockTransport(self.native)
        self.app.state.native_context_resolver.transport = httpx.MockTransport(self.native)
        self.client = TestClient(self.app, base_url=self.config.authority_origin, client=("127.0.0.1",49001))
        self.addCleanup(self.client.close)
        self.headers = self.identity(self.client)
        self.policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        self.calls = []
        self.before = self.after = None
        self.files.pop("book/notes.txt")
        self.files["book/run.py"] = "print(text + ' · ' + (saved or ''))"

    def identity(self, client):
        token, _ = self.app.state.gateway_sessions.issue(self.config.authority_origin, "synthetic.native.session")
        client.cookies.set(self.config.session_cookie, token)
        return {"Origin":self.config.authority_origin,
                "X-CSRF-Token":client.get("/gateway/auth/csrf").json()["csrfToken"]}

    def change(self, value):
        self.registry.set_enabled(self.owner,"personal","study-sample",value,
                                  expected_revision=self.current()["enablementRevision"])

    def install(self, runner=None):
        self.post("install", self.review())
        self.change(True)
        self.chosen = self.selection()
        attach_local_trials(self.app, runner or self.run_fixture)

    def run_fixture(self, entry, source, text, saved, stopped, handoff):
        if self.before:
            self.before()
        handoff()
        self.calls.append((entry,text,saved))
        if self.after:
            self.after(stopped)
        return "<strong>"+text+"</strong>"

    def api(self, action, data, status=200, *, prefix=RUN):
        response = self.client.post(prefix+action, json=data, headers=self.headers)
        self.assertEqual(response.status_code, status, response.text[:160])
        return response.json()

    def prepare(self, text="Example", saved=None, status=200):
        return self.api("review",dict(selection=self.chosen,text=text,saved=saved), status)

    def confirm(self, proposal, status=200, action="run"):
        return self.api(action, dict(token=proposal["token"], confirmed=True), status)

    def saved(self):
        value = self.api("save",dict(kind="replies",text="Private answer"),prefix=SAVED)
        return dict(id=value["id"],revision=value["revision"])

    def test_default_off_and_one_run_then_one_new_private_copy(self):
        self.api("review",{},404)
        self.install()
        details = self.post("installed",self.chosen)
        self.assertEqual(details["localTrial"], {"entry":"run.py","enabled":True})
        selected = self.saved()
        review = self.prepare(saved=selected)
        self.assertEqual(review["saved"], "Private answer")
        self.assertFalse(self.calls)
        self.api("run",dict(token=review["token"]),400)
        self.api("run",dict(token=review["token"],confirmed=True,text="other"),400)
        answer = self.confirm(review)
        self.assertEqual(self.calls,[("run.py","Example","Private answer")])
        self.assertEqual(answer,{"text":"<strong>Example</strong>"})
        self.confirm(review,409)
        self.assertEqual(len(self.api("list",{},prefix=SAVED)),1)
        stored = self.confirm(review,action="save")
        self.confirm(review,409,action="save")
        self.assertNotEqual(stored["id"],selected["id"])
        self.assertEqual(self.api("open",selected,prefix=SAVED)["text"],"Private answer")
        self.assertEqual(len(self.api("list",{},prefix=SAVED)),2)

    def test_disabled_stale_and_paused_version(self):
        self.install()
        self.policy.set_trust_all(self.owner,"personal",True)
        review = self.prepare()
        self.change(False)
        self.prepare(status=409)
        self.change(True)
        self.confirm(review,409)
        review = self.prepare()
        self.policy.set_worker_pause(self.owner,"personal","exec",True)
        self.prepare(status=409)
        self.policy.set_worker_pause(self.owner,"personal","exec",False)
        self.confirm(review,409)
        self.assertFalse(self.calls)

    def test_no_unknown_entry_or_extra_support_files(self):
        self.files["book/run.mjs"] = "not loaded"
        self.install()
        self.assertNotIn("localTrial",self.post("installed",self.chosen))
        self.prepare(status=409)
        self.assertFalse(self.calls)

    def test_session_origin_csrf_and_expiry(self):
        self.install()
        proposal = self.prepare()
        data = dict(token=proposal["token"],confirmed=True)
        self.assertEqual(self.client.post(RUN+"run",json=data).status_code,403)
        with TestClient(self.app,base_url=self.config.authority_origin,client=("192.0.2.1",50000)) as external:
            self.assertEqual(external.post(RUN+"run",json=data,headers=self.identity(external)).status_code,403)
        with TestClient(self.app,base_url=self.config.authority_origin,client=("127.0.0.1",49002)) as second:
            self.assertEqual(second.post(RUN+"run",json=data,headers=self.identity(second)).status_code,409)
        self.api("cancel",dict(token=proposal["token"]))
        self.confirm(proposal,409)
        with patch("local_skill_trials.LIFETIME",.02):
            expiring = self.prepare()
        time.sleep(.04)
        self.confirm(expiring,409)
        self.assertFalse(self.calls)

    def test_factory_requires_an_explicit_host_opt_in(self):
        def registered(app):
            return any(getattr(route,"path",None) == RUN+"{action}" for route in app.routes)
        self.assertFalse(registered(self.app))
        with patch.object(type(self.config),"from_env",return_value=self.config), \
                patch("local_skill_trials.LocalSkillRunner",return_value=self.run_fixture):
            opted_in = create_local_app()
        self.assertTrue(registered(opted_in))
        self.assertFalse(registered(self.app))
        with self.assertRaises(ValueError):
            attach_local_trials(opted_in, self.run_fixture)

    def test_session_withdrawal_stops_before_program_input(self):
        self.install()
        self.before = lambda:self.app.state.gateway_sessions.revoke_all(self.config.local_subject)
        self.confirm(self.prepare(),401)
        self.assertFalse(self.calls)

    def test_disconnected_client_cannot_recover_late_answer(self):
        self.install()
        started = threading.Event()
        stopped = threading.Event()
        def waiting(cancel):
            started.set()
            if cancel.wait(3):
                stopped.set()
        self.after = waiting
        proposal = self.prepare()
        async def disconnected(request):
            return started.is_set()
        with patch("local_skill_trials.Request.is_disconnected",disconnected):
            self.confirm(proposal,409)
        self.assertTrue(stopped.is_set())
        self.confirm(proposal,409,action="save")
        self.assertFalse(self.api("list",{},prefix=SAVED))

    def test_uncertain_cleanup_blocks_another_launch(self):
        # No Docker process. Simulate an interrupted create followed by an
        # unavailable daemon. Do not disturb a running local engine.
        with patch("local_skill_runner.shutil.which",return_value="fixture"):
            runner = LocalSkillRunner()
        with patch.object(runner,"_docker",side_effect=ContainerError("unavailable")) as invoke:
            args = ("run.py","print(text)","Example",None,threading.Event(),lambda:None)
            with self.assertRaisesRegex(ContainerError,"cleanup"):
                runner(*args)
            self.assertTrue(runner.closed)
            invoke.reset_mock()
            with self.assertRaisesRegex(ContainerError,"unavailable"):
                runner(*args)
            invoke.assert_not_called()

    def test_ineligible_host_and_invalid_input(self):
        for config in (replace(self.config, local_workspace=False),
                       replace(self.config, continuous_frontend=False),
                       replace(self.config, authority_origin="https://test.example")):
            with self.assertRaises(ValueError):
                with patch.object(self.app.state,"gateway_config",config):
                    attach_local_trials(self.app, self.run_fixture)
        self.install()
        for value in ("", " ", "a"+chr(0), "é"*(LIMIT//2+1), ["other"]):
            self.prepare(text=value,status=400)
        self.assertFalse(self.calls)

    def test_selected_input_is_checked_again(self):
        self.install()
        original = self.saved()
        self.prepare(saved=[original],status=400)
        self.prepare(saved={**original,"revision":0},status=409)
        self.policy.set_worker_pause(self.owner,"personal","workspace-read",True)
        self.prepare(saved=original,status=409)
        self.policy.set_worker_pause(self.owner,"personal","workspace-read",False)
        proposal = self.prepare(saved=original)
        self.api("remove",original,prefix=SAVED)
        self.confirm(proposal,409)
        self.assertFalse(self.calls)

    def test_withdrawal_before_handoff_after_run_and_before_save(self):
        self.install()
        self.before=lambda:self.change(False)
        self.confirm(self.prepare(),409)
        self.assertFalse(self.calls)
        self.change(True)
        self.before=None
        self.after=lambda stop:self.change(False)
        self.confirm(self.prepare(),409)
        self.change(True)
        self.after=None
        proposal=self.prepare()
        self.confirm(proposal)
        self.policy.set_worker_pause(self.owner,"personal","workspace-write",True)
        self.confirm(proposal,409,action="save")
        self.assertFalse(self.api("list",{},prefix=SAVED))

    def test_replacement_and_rollback_both_need_new_confirmation(self):
        self.install()
        first = self.current()["versionRef"]
        proposal = self.prepare()
        self.files["book/run.py"] = "print('Revised',text)"
        self.post("install", self.review())
        def switch(target):
            row = self.current()
            self.registry.manage(self.owner, "personal", row["skillId"],
                installation_id=row["installationId"], expected_revision=row["revision"],
                scope_revision=row["enablementRevision"], action="switch", target=target)
            self.change(True)
        switch(self.current()["versions"][-1])
        self.prepare(status=409)
        switch(first)
        self.confirm(proposal,409)
        self.assertFalse(self.calls)
        self.chosen = self.selection()
        self.confirm(self.prepare())
        self.assertEqual(len(self.calls), 1)

    def test_input_removed_mid_run_discards_output(self):
        self.install()
        ref = self.saved()
        proposal = self.prepare(saved=ref)
        self.after = lambda stop:self.api("remove",ref,prefix=SAVED)
        self.confirm(proposal,409)
        self.confirm(proposal,409,action="save")
        self.assertEqual(len(self.calls),1)
        self.assertFalse(self.api("list",{},prefix=SAVED))

    def test_restart_forgets_trials_only(self):
        self.install()
        saved = self.saved()
        proposal = self.prepare(saved=saved)
        pending = self.prepare()
        self.confirm(proposal)
        self.app = fixture.library.create_app(self.config)
        attach_local_trials(self.app, self.run_fixture)
        self.client = TestClient(self.app,base_url=self.config.authority_origin,client=("127.0.0.1",49003))
        self.addCleanup(self.client.close)
        self.headers = self.identity(self.client)
        self.confirm(pending,409)
        self.confirm(proposal,409,action="save")
        self.assertEqual(self.prepare(saved=saved)["saved"],"Private answer")
        self.assertEqual(len(self.api("list",{},prefix=SAVED)),1)

    def test_cancel_during_run_discards_late_output(self):
        self.install()
        started = threading.Event()
        stopped = threading.Event()
        def waiting(cancel):
            started.set()
            if cancel.wait(5):
                stopped.set()
        self.after=waiting
        review=self.prepare()
        values=[]
        thread=threading.Thread(target=lambda:values.append(self.client.post(RUN+"run",
            headers=self.headers,json={"token":review["token"],"confirmed":True}).status_code))
        thread.start()
        self.assertTrue(started.wait(5))
        self.confirm(review,409)
        self.api("cancel",dict(token=review["token"]))
        thread.join(6)
        self.assertTrue(stopped.is_set())
        self.assertEqual(values,[409])
        self.confirm(review,409,action="save")
        self.assertFalse(self.api("list",{},prefix=SAVED))

    @unittest.skipUnless(LIVE,"Explicit local container rehearsal only")
    def test_running_container_stops_on_permission_withdrawal(self):
        self.files["book/run.py"] = "import time; time.sleep(8); print(text)"
        runner = LocalSkillRunner()
        self.install(runner)
        proposal = self.prepare()
        created, received = [], threading.Event()
        launch = runner._create

        def remember(entry, name):
            created.append(launch(entry, name))
            received.set()
            return created[0]

        responses = []
        def submit():
            responses.append(self.client.post(RUN+"run",headers=self.headers,
                json={"token":proposal["token"],"confirmed":True}))

        with patch.object(runner,"_create",side_effect=remember):
            worker = threading.Thread(target=submit)
            worker.start()
            try:
                self.assertTrue(received.wait(8))
                live = ("ps","-q","--filter","id="+created[0])
                until = time.monotonic()+5
                while not runner._docker(*live).strip():
                    self.assertLess(time.monotonic(),until)
                    time.sleep(.05)
                self.policy.set_worker_pause(self.owner,"personal","exec",True)
            finally:
                worker.join(15)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(responses),1)
        self.assertEqual(responses[0].status_code,409)
        self.assertIn("paused",responses[0].json()["detail"])
        self.assertFalse(runner._docker("ps","-aq","--filter","id="+created[0]).strip())
        self.confirm(proposal,409,action="save")
        self.assertFalse(self.api("list",{},prefix=SAVED))

    @unittest.skipUnless(LIVE,"Explicit local container rehearsal only")
    def test_native_registry_to_pinned_container(self):
        self.install(LocalSkillRunner())
        ref=self.saved()
        proposal=self.prepare("Chapter 3",ref)
        self.assertEqual(self.confirm(proposal),{"text":"Chapter 3 · Private answer\n"})
        stored=self.confirm(proposal,action="save")
        self.assertEqual(self.api("open",dict(id=stored["id"],revision=stored["revision"]),
                         prefix=SAVED)["text"],"Chapter 3 · Private answer\n")


@unittest.skipUnless(LIVE,"Explicit local container rehearsal only")
class Containers(unittest.TestCase):
    def setUp(self):
        self.runner=LocalSkillRunner()
        self.stop=threading.Event()

    def trial(self, source, entry="run.py"):
        return self.runner(entry,source,"Chapter 3","Ice",self.stop,lambda:None)

    def tearDown(self):
        self.assertFalse(self.runner._docker("ps","-aq","--filter","label=camus.local-trial=true").strip())

    def test_unavailable_containment_stops_before_handoff(self):
        received = threading.Event()
        with patch.object(self.runner, "_verify", side_effect=ContainerError("unavailable")):
            with self.assertRaisesRegex(ContainerError, "unavailable"):
                self.runner("run.py", "print(text)", "Example", None, self.stop, received.set)
        self.assertFalse(received.is_set())

    def test_isolated_interpreters_and_inert_text(self):
        python = """import os
assert os.geteuid()==65534 and os.getegid()==65534
assert not set(os.environ)-{'LC_CTYPE'}
assert 'NoNewPrivs:\\t1' in open('/proc/self/status').read()
print(text,saved)
"""
        self.assertEqual(self.trial(python),"Chapter 3 Ice\n")
        node = """if (process.getuid()!==65534 || Object.keys(process.env).length) process.exit(1);
console.log('<b>'+text+' '+saved+'</b>')"""
        self.assertEqual(self.trial(node,"run.mjs"),"<b>Chapter 3 Ice</b>\n")

    def test_error_output_and_limits(self):
        with self.assertRaisesRegex(ContainerError,"failed"):
            self.trial("raise ValueError('Private example')")
        self.assertEqual(len(self.trial("print('x'*131071)")),LIMIT)
        with self.assertRaisesRegex(ContainerError,"limit"):
            self.trial("console.log('x'.repeat(131072))","run.mjs")
        with self.assertRaisesRegex(ContainerError,"limit"):
            self.trial("import time; time.sleep(20)")

    def test_cancellation_and_retry(self):
        timer=threading.Timer(1.6,self.stop.set)
        timer.start()
        try:
            with self.assertRaisesRegex(ContainerError,"cancelled"):
                self.trial("await new Promise(r=>setTimeout(r,20000))","run.mjs")
        finally:
            timer.cancel()
        self.stop.clear()
        self.assertEqual(self.trial("print(text)"),"Chapter 3\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
