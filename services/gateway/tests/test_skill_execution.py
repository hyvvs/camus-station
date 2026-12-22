"""Real package stores with synthetic bytes and offline native identities."""
import hashlib
import unittest
from dataclasses import replace
from unittest.mock import patch

from fastapi.testclient import TestClient

import test_skill_turns as turns
import test_skill_library as library
from app import create_app
from deeptutor_client import SOCRATIC_NATIVE, git_blob
from skill_registry import ReviewedImport, SkillRegistry, RegistryConflict
from skill_chats import SkillChats
from skill_permissions import SkillPermissions
from skill_preferences import SkillPreferences
from skill_turns import SkillDispatch, SkillTurns


class ExecutionTests(unittest.TestCase):
    install = turns.TurnSelectionTests.install
    create = turns.TurnSelectionTests.create

    def setUp(self):
        turns.TurnSelectionTests.setUp(self)
        self.chat = self.create("sample")
        self.args = (self.owner, self.workspace, self.chat, "A private example")
        self.job = dict(engine="classroom", job_id="original")
        self.policy.decide(*self.args[:3], self.sample, "allow")
        self.pin = self.turns.prepare_job(*self.args, **self.job)

    def state(self):
        return self.registry.detail(self.owner, "sample", workspace=self.workspace)

    def change(self, action, target=None, state=None):
        row = state or self.state()
        return self.registry.manage(self.owner, self.workspace, "sample",
            installation_id=row["installationId"], expected_revision=row["revision"],
            scope_revision=row["enablementRevision"], action=action, target=target)

    def resume(self):
        return self.turns.resume_job(*self.args, pin=self.pin, **self.job)

    def stage(self):
        data = turns.fixture("Second version")
        review = ReviewedImport(turns.inspect_zip(data).sha256, "SKILL.md", "sample",
            "New edition", ("MIT",), ("LICENSE",), "fixture", "TEST-REVIEW", True)
        row = self.state()
        return self.registry.stage_update(self.owner, "sample", data, review,
            installation_id=row["installationId"], expected_revision=row["revision"])["versions"][-1]

    def dispatch(self, *steps, pin=None, engine="tutor"):
        if pin is None:
            return self.turns.prepare_dispatch(*self.args[:3], engine=engine, steps=steps)
        return self.turns.resume_dispatch(*self.args[:3], engine=engine, steps=steps, pin=pin)

    def root_step(self, schedule=None):
        return SkillDispatch("root", "teacher", "sample", self.sample.version,
                             self.sample.capabilities, schedule)

    def test_delegation_is_scoped_and_never_grants_access(self):
        parent = self.root_step()
        child = self.install("child", {"network"})
        leaf = SkillDispatch("child", "coach", "child", child.version, child.capabilities)
        with self.assertRaises(ValueError):
            self.dispatch(parent, leaf)
        original = self.dispatch(parent)
        with self.assertRaises(ValueError):
            self.dispatch(parent, leaf)
        self.policy.decide(*self.args[:3], child, "allow")
        pin = self.dispatch(parent, leaf)
        result = self.dispatch(parent, leaf, pin=pin)
        self.assertEqual([x["skillId"] for x in result["skills"]], ["child"])
        for bad in (replace(leaf, agent_id="other"), replace(leaf, schedule_id="weekly"),
                    replace(leaf, ceiling=frozenset({"network","files"})),
                    replace(leaf, job_id="new", ceiling=frozenset()),
                    replace(parent, job_id="loop")):
            with self.assertRaises(ValueError):
                self.dispatch(parent, bad)
        with self.assertRaises(ValueError):
            self.dispatch(leaf, pin=pin)
        self.chats.cancel_job(*self.args[:3], "tutor", "child")
        with self.assertRaises(ValueError):
            self.dispatch(parent, leaf, pin=pin)
        self.assertTrue(self.dispatch(parent, pin=original))
        self.chats.cancel_job(*self.args[:3], "tutor", "root")
        self.chats.cancel_job(*self.args[:3], "tutor", "root")
        with self.assertRaises(ValueError):
            self.dispatch(parent, replace(leaf, job_id="fresh"))

    def test_pause_between_nested_approval_and_handoff_invalidates_jobs_on_both_engines(self):
        child = self.install("child", {"network"})
        for skill in (self.sample, child):
            self.policy.decide(*self.args[:3], skill, "always-allow")
        for engine in ("tutor", "classroom"):
            parent = self.root_step("weekly")
            leaf = SkillDispatch("nested", "coach", "child", child.version, child.capabilities)
            self.dispatch(parent, engine=engine)
            pin = self.dispatch(parent, leaf, engine=engine)
            verify = self.registry.verified_package
            def pause(*args):
                payload = verify(*args)
                if args[1] == "child":
                    self.policy.set_worker_pause(self.owner, self.workspace, "network", True)
                return payload
            with patch.object(self.registry, "verified_package", side_effect=pause):
                with self.assertRaises(ValueError):
                    self.dispatch(parent, leaf, pin=pin, engine=engine)
            self.assertEqual(self.policy.paused_operations(self.owner, self.workspace), ["network"])
            self.policy.set_worker_pause(self.owner, self.workspace, "network", False)
            with self.assertRaises(ValueError):
                self.dispatch(parent, leaf, pin=pin, engine=engine)
            replacement = replace(parent, job_id="replacement")
            self.dispatch(replacement, engine=engine)
            self.dispatch(replacement, replace(leaf, job_id="new-child"), engine=engine)

    def test_scheduled_grants_and_parent_revocation_during_child_read(self):
        parent = self.root_step("weekly")
        child = self.install("child", {"network"})
        leaf = SkillDispatch("nested", "coach", "child", child.version, child.capabilities)
        self.policy.decide(*self.args[:3], child, "allow")
        with self.assertRaises(ValueError):
            self.dispatch(parent)
        self.policy.decide(*self.args[:3], self.sample, "always-allow")
        self.dispatch(parent)
        with self.assertRaises(ValueError):
            self.dispatch(parent, leaf)
        self.policy.decide(*self.args[:3], child, "always-allow")
        pin = self.dispatch(parent, leaf)
        verify = self.registry.verified_package
        def withdraw(*args):
            payload = verify(*args)
            if args[1] == "child":
                self.policy.revoke(self.owner, self.workspace, self.sample)
                self.policy.decide(*self.args[:3], self.sample, "always-allow")
            return payload
        with patch.object(self.registry, "verified_package", side_effect=withdraw):
            with self.assertRaises(ValueError):
                self.dispatch(parent, leaf, pin=pin)
        with self.assertRaises(ValueError):
            self.dispatch(parent)

    def test_rollback_requires_new_occurrence_and_resume_requires_receipt(self):
        parent = self.root_step("daily")
        self.policy.decide(*self.args[:3], self.sample, "always-allow")
        pin = self.dispatch(parent, engine="classroom")
        changed = self.stage()
        self.assertTrue(self.dispatch(parent, engine="classroom", pin=pin))
        self.change("switch", changed)
        with self.assertRaises(ValueError):
            self.dispatch(parent, engine="classroom", pin=pin)
        self.change("switch", self.sample.version)
        self.change("enable")
        with self.assertRaises(ValueError):
            self.dispatch(parent, engine="classroom")
        self.assertTrue(self.dispatch(replace(parent, job_id="next"), engine="classroom"))
        path = self.chats._job_path(*self.args[:3], "classroom", "original")
        path.unlink()
        with self.assertRaises(ValueError):
            self.resume()
        self.assertFalse(path.exists())
        self.chats.cancel_job(*self.args[:3], "classroom", "original")
        with self.assertRaises(ValueError):
            self.turns.prepare_job(*self.args, **self.job)

    def test_recurring_trust_never_overrides_refusal_or_restores_old_children(self):
        scope = self.args[:3]
        child = self.install("child", {"network"})
        leaf = SkillDispatch("nested", "coach", "child", child.version, child.capabilities)
        parent = self.root_step("weekly")
        self.policy.set_trust_all(*scope[:2], True)
        jobs = ("classroom", "tutor")
        for engine in jobs:
            self.dispatch(parent, engine=engine)
        self.policy.decide(*scope, child, "not-now")
        for engine in jobs:
            with self.assertRaises(ValueError):
                self.dispatch(parent, leaf, engine=engine)
        self.policy.decide(*scope, child, "allow")
        pins = {engine: self.dispatch(parent, leaf, engine=engine) for engine in jobs}
        self.policy.set_trust_all(*scope[:2], False)
        self.policy.set_trust_all(*scope[:2], True)
        for engine in jobs:
            with self.assertRaises(ValueError):
                self.dispatch(parent, leaf, engine=engine, pin=pins[engine])
            later = replace(parent, job_id="new-root")
            self.dispatch(later, engine=engine)
            self.assertTrue(self.dispatch(later, replace(leaf, job_id="new-leaf"), engine=engine))

    def test_job_identity_and_restart(self):
        self.turns = SkillTurns(SkillRegistry(self.root / "registry"), SkillChats(self.root / "chats"),
            SkillPermissions(self.root / "policy"), SkillPreferences(self.root / "prefs"),
            lambda *key: self.manifests.get(key))
        self.assertEqual(self.resume()["skills"][0]["capabilities"], ["network"])
        for engine, job in [("tutor","original"), ("classroom","other")]:
            with self.assertRaises(ValueError):
                self.turns.resume_job(*self.args, pin=self.pin, engine=engine, job_id=job)
        with self.assertRaises(ValueError):
            self.turns.prepare_job(*self.args[:3], "Changed question", **self.job)
        self.assertNotIn(b"A private example", b"".join(p.read_bytes() for p in
            (self.root / "chats").rglob("*") if p.is_file()))

    def test_no_privileged_handoff_after_revocation_during_read(self):
        verify = self.registry.verified_package
        def during(*args):
            payload = verify(*args)
            self.policy.revoke(self.owner, self.workspace, self.sample)
            return payload
        with patch.object(self.registry, "verified_package", side_effect=during):
            with self.assertRaises(ValueError):
                self.resume()
        with self.assertRaises(ValueError):
            self.turns.prepare_job(*self.args, **self.job)

    def test_reapproval_does_not_restart_cancelled_work(self):
        self.policy.decide(*self.args[:3], self.sample, "not-now")
        self.policy.decide(*self.args[:3], self.sample, "allow")
        with self.assertRaises(ValueError):
            self.resume()
        self.policy.decide(*self.args[:3], self.sample, "always-allow")
        self.job["job_id"] = "next"
        self.pin = self.turns.prepare_job(*self.args, **self.job)
        self.policy.revoke(self.owner, self.workspace, self.sample)
        self.policy.decide(*self.args[:3], self.sample, "always-allow")
        with self.assertRaises(ValueError):
            self.resume()
        self.assertTrue(self.turns.prepare_job(*self.args, engine="classroom", job_id="new"))

    def test_pause_resume_and_disabled_scope_invalidate_existing_work(self):
        self.chats.change(*self.args[:3], revision=1, action="pause", skill_id="sample")
        with self.assertRaises(ValueError):
            self.resume()
        self.chats.change(*self.args[:3], revision=2, action="resume", skill_id="sample")
        with self.assertRaises(ValueError):
            self.turns.prepare_job(*self.args, **self.job)
        self.job["job_id"] = "next"
        self.pin = self.turns.prepare_job(*self.args, **self.job)
        self.change("disable")
        with self.assertRaises(ValueError):
            self.resume()
        self.change("enable")
        with self.assertRaises(ValueError):
            self.resume()

    def test_switch_rollback_and_stale_removal(self):
        before = self.state()
        self.registry.set_enabled(self.owner, "other", "sample", True, expected_revision=0)
        new = self.stage()
        self.assertEqual(self.registry.changes(self.owner, "sample", new)["modified"], 1)
        self.assertTrue(self.resume())
        with self.assertRaises(RegistryConflict):
            self.change("remove", state=before)
        self.assertFalse(self.change("switch", new)["enabled"])
        self.assertEqual(self.state()["displayName"], "New edition")
        self.change("enable")
        with self.assertRaises(ValueError):
            self.resume()
        row = self.change("switch", before["versionRef"])
        self.assertFalse(row["enabled"])
        self.assertFalse(self.registry.is_enabled(self.owner, "other", "sample"))
        self.assertEqual(row["displayName"], before["displayName"])
        self.change("enable")
        with self.assertRaises(ValueError):
            self.resume()
        self.assertTrue(self.turns.prepare_job(*self.args, engine="tutor", job_id="new-turn"))

    def test_auxiliary_integrity_and_atomic_failure(self):
        target = self.stage()
        before = self.state()
        path = self.registry._version_dir(self.owner, "sample", target.split(":")[1])
        (path / "payload" / "LICENSE").write_text("changed")
        with self.assertRaises(ValueError):
            self.change("switch", target)
        self.assertEqual(self.state(), before)
        self.assertTrue(self.resume())
        current = self.registry._version_dir(self.owner, "sample", before["contentSha256"])
        (current / "payload" / "LICENSE").write_text("changed")
        with self.assertRaises(ValueError):
            self.resume()

    def test_removal_and_same_bytes_reinstall_do_not_revive_a_job(self):
        saved = self.chats.get(*self.args[:3])
        before = self.state()
        self.change("remove")
        self.assertEqual(saved, self.chats.get(*self.args[:3]))
        with self.assertRaises(ValueError):
            self.resume()
        data = turns.fixture()
        review = ReviewedImport(turns.inspect_zip(data).sha256, "SKILL.md", "sample",
            "Synthetic", ("MIT",), ("LICENSE",), "fixture", "TEST-REVIEW", True)
        self.registry.install(self.owner, data, review)
        self.change("enable")
        with self.assertRaises(RegistryConflict):
            self.change("remove", state=before)
        with self.assertRaises(ValueError):
            self.resume()


class PackageApiTests(unittest.TestCase):
    native = library.SkillLibraryTests.native
    catalog = library.SkillLibraryTests.catalog

    def setUp(self):
        library.SkillLibraryTests.setUp(self)
        self.source, self.notice = library.SkillLibraryTests.install(self)
        self.headers = {"Origin": self.config.authority_origin,
                        "X-CSRF-Token": self.client.get("/gateway/auth/csrf").json()["csrfToken"]}
        self.path = "/gateway/skill-library/packages/manage"

    def test_scope_and_revision(self):
        row, = [r for r in self.catalog().json()["skills"] if r.get("package")]
        data = {k: row["package"][k] for k in ("skillId","installationId","scopeRevision","revision")}
        data.update(action="enable", target=None)
        self.assertNotEqual(self.client.post(self.path, json=data).status_code, 200)
        for extra in ({"owner":"other"}, {"action":"switch"}, {"action":"install"}, {"target":"other"}):
            self.assertEqual(self.client.post(self.path, headers=self.headers, json={**data,**extra}).status_code, 400)
        self.assertEqual(self.client.post(self.path, headers=self.headers, json=data).status_code, 200)
        self.assertEqual(self.client.post(self.path, headers=self.headers, json=data).status_code, 409)
        self.assertFalse(any(r.get("package") for r in self.catalog("workspace").json()["skills"]))

    def access(self, chat=None, previous=None, decision=None, name="socratic-tutor", **extra):
        data = {"chatId": chat}
        if decision:
            data.update(skillId=name, decision=decision, review=previous["review"])
        return self.client.post("/gateway/skill-library/permissions/" + ("decide" if decision else "review"),
                                json={**data, **extra}, headers=self.headers)

    def access_fixture(self):
        for name, value in [("SOCRATIC_BLOB", self.source), ("LICENSE_BLOB", self.notice)]:
            guard = patch("skill_access." + name, git_blob(value))
            guard.start()
            self.addCleanup(guard.stop)
        cfg = self.config
        registry = SkillRegistry(cfg.state_dir / "skills")
        key = "socratic-tutor"
        registry.set_enabled(cfg.local_subject, "personal", key, True, expected_revision=0)
        version = registry.detail(cfg.local_subject, key)["versionRef"]
        chat = SkillChats(cfg.state_dir / "skill-chats").create(
            cfg.local_subject, "personal", skill_id=key, version_ref=version)
        return chat["chatId"], registry, turns.ReviewedSkill(key, version, frozenset(), starter_pack=True)

    @patch.dict("os.environ", {"CAMUS_CLASSROOM_SKILLS_KEY":"c"*40})
    def test_worker_assignments_require_separate_owner_consent(self):
        chat, registry, grant = self.access_fixture()
        from httpx import MockTransport
        self.config = cfg = replace(self.config, local_workspace=True)
        self.app = create_app(cfg)
        self.app.state.skill_library.transport = MockTransport(self.native)
        self.app.state.native_context_resolver.transport = MockTransport(self.native)
        self.client = TestClient(self.app, base_url=cfg.authority_origin)
        self.addCleanup(self.client.close)
        token, _ = self.app.state.gateway_sessions.issue(cfg.authority_origin, "synthetic.native.session")
        self.client.cookies.set(cfg.session_cookie, token)
        self.headers["X-CSRF-Token"] = self.client.get("/gateway/auth/csrf").json()["csrfToken"]
        def workers():
            return {r["worker"]: r for r in self.access().json()["workers"]}
        def decide(worker, choice="always-allow"):
            self.assertEqual(self.access(None, self.access().json(), choice, workers()[worker]["token"]).status_code, 200)
        def resolve(engine, alias, status, owner=None, key=None):
            response = self.client.post("/internal/skills/instructions/" + engine, headers={
                "X-Camus-Reader": key or ("c"*40 if engine == "classroom" else cfg.internal_secret)},
                json={"ids":[alias], "owner":owner or (
                    "user:" + cfg.local_subject if engine=="classroom" else cfg.local_username)})
            self.assertEqual(response.status_code, status, response.text)
            if status == 200:
                self.assertEqual(response.json()[0]["body"], self.source.decode())
        def options(engine):
            return self.client.get("/gateway/skill-library/guidance/"+engine, headers=self.headers).json()
        self.assertNotIn("workers", self.access(chat).json())
        stale = self.access().json()
        self.assertEqual(self.access(None, stale, "trust-all", None).status_code, 200)
        self.assertEqual(set(workers()), {"partner","classroom","telegram","slack","mattermost","feishu","napcat","whatsapp","zulip","msteams","wecom","qq","dingtalk"})
        self.assertFalse(any(row["approved"] for row in workers().values()))
        self.assertFalse(options("classroom"))
        token = workers()["partner"]["token"]
        self.assertEqual(self.access(None, stale, "always-allow", token).status_code, 409)
        self.assertEqual(self.access(chat, self.access(chat).json(), "always-allow", token).status_code, 400)
        decide("partner")
        first = workers()["partner"]["id"]
        self.assertFalse(workers()["save"]["approved"])
        decide("telegram")
        channel = workers()["telegram"]["id"]
        resolve("partner", channel, 200)
        resolve("tutor", channel, 409)
        decide("save")
        writer = workers()["save"]["id"]
        resolve("partner", writer, 200)
        def save(alias, status=409, text="Selected answer", key=cfg.internal_secret):
            r = self.client.post("/internal/skills/partner-answer",headers={"X-Camus-Reader":key},
                                 json=dict(owner=cfg.local_username,id=alias,run="1"*64,text=text))
            self.assertEqual(r.status_code, status, r.text)
        save(first)
        save(channel)
        save(writer, 404, key="other")
        save(writer, 200)
        save(writer, 200)
        save(writer, text="Different")
        def shelf(action, value):
            return self.client.post("/gateway/skill-library/saved/"+action, headers=self.headers,json=value)
        row, = shelf("list", {}).json()
        self.assertEqual(row["kind"], "partner")
        ref = dict(id=row["id"],revision=row["revision"])
        self.assertEqual(shelf("open",ref).json()["text"], "Selected answer")
        self.assertEqual(shelf("remove",ref).status_code, 200)
        save(writer)
        self.assertFalse(shelf("list", {}).json())
        for service in ("partner","slack","mattermost","feishu","napcat","whatsapp","zulip","msteams","wecom","qq","dingtalk","telegram"):
            if service not in ("telegram","partner"):
                decide(service)
            card = "save-card" + ("" if service=="partner" else "-"+service)
            self.assertFalse(workers()[card]["approved"])
            decide(card)
            alias = workers()[card]["id"]
            if service == "partner":
                prior = self.access().json()
                self.assertEqual(self.access(chat,self.access(chat).json(),"pause-operation","workspace-write").status_code,400)
                paused = self.access(None,prior,"pause-operation","workspace-write").json()
                self.assertEqual(paused["pausedOperations"],["workspace-write"])
                self.assertEqual(self.access(None,prior,"resume-operation","workspace-write").status_code,409)
                resolve("partner",first,200)
                resolve("partner",alias,409)
                save(alias)
                self.assertNotIn(card,workers())
                self.assertEqual(self.access(None,paused,"resume-operation","workspace-write").status_code,200)
                resolve("partner",alias,409)
                save(alias)
                self.assertFalse(shelf("list",{}).json())
                alias = workers()[card]["id"]
            resolve("partner",alias,200)
            resolve("tutor",alias,409)
            resolve("classroom",alias,409)
            save(alias,200)
            save(alias,200)
            item, = shelf("list",{}).json()
            self.assertEqual((item["kind"], item["channel"]),("card",service))
            self.assertNotIn("text",item)
            self.assertEqual(shelf("remove",dict(id=item["id"],revision=1)).status_code,200)
            save(alias)
            decide(card,"revoke")
            resolve("partner",alias,409)
            decide(card)
            self.assertNotEqual(workers()[card]["id"],alias)
            resolve("partner",alias,409)
            if service=="partner":
                continue
            if service!="telegram":
                decide(service,"revoke")
        for service in ("slack","mattermost","feishu","napcat","whatsapp","zulip","msteams","wecom","qq","dingtalk","telegram"):
            if service != "telegram":
                decide(service)
            base = workers()[service]["id"]
            action = "save-" + service
            self.assertFalse(workers()[action]["approved"])
            save(base)
            decide(action)
            writing = workers()[action]["id"]
            resolve("partner",writing,200)
            resolve("tutor",writing,409)
            save(writing,200)
            item, = shelf("list",{}).json()
            self.assertEqual(item["channel"],service)
            self.assertEqual(shelf("remove",dict(id=item["id"],revision=1)).status_code,200)
            decide(service,"revoke")
            self.assertNotIn(action,workers())
            resolve("partner",writing,409)
            decide(service)
            self.assertFalse(workers()[action]["approved"])
            resolve("partner",writing,409)
        channel = workers()["telegram"]["id"]
        decide("save","revoke")
        resolve("partner", writer, 409)
        decide("save")
        writer = workers()["save"]["id"]
        self.assertFalse(options("classroom"))
        self.assertFalse(options("partner"))
        resolve("partner", first, 200)
        resolve("partner", first, 409, owner="other")
        resolve("partner", first, 404, key="c"*40)
        resolve("tutor", first, 409)
        resolve("classroom", first, 409)
        decide("classroom")
        course, = options("classroom")
        self.assertNotIn("body", course)
        self.assertNotIn("Synthetic reviewed", self.access().text)
        self.assertEqual(course["id"], workers()["classroom"]["id"])
        resolve("classroom", course["id"], 200)
        resolve("partner", course["id"], 409)
        decide("partner", "revoke")
        resolve("partner", first, 409)
        resolve("classroom", course["id"], 200)
        decide("partner")
        second = workers()["partner"]["id"]
        self.assertFalse(workers()["save"]["approved"])
        resolve("partner", writer, 409)
        resolve("partner", channel, 200)
        decide("telegram","revoke")
        resolve("partner", channel, 409)
        self.assertNotEqual(first, second)
        resolve("partner", first, 409)
        self.assertEqual(self.access(None, self.access().json(), "reset-agents", None).status_code, 200)
        resolve("partner", second, 409)
        resolve("classroom", course["id"], 409)
        decide("classroom")
        last = workers()["classroom"]["id"]
        self.assertEqual(self.access(None, self.access().json(), "revoke").status_code, 200)
        resolve("classroom", last, 409)
        self.assertTrue(workers()["partner"]["blocked"])
        self.assertEqual(self.access(None, self.access().json(), "reset").status_code, 200)
        resolve("classroom", last, 409)
        decide("partner")
        prior = workers()["partner"]["id"]
        registry.set_enabled(cfg.local_subject, "personal", grant.skill_id, False, expected_revision=1)
        registry.set_enabled(cfg.local_subject, "personal", grant.skill_id, True, expected_revision=2)
        resolve("partner", prior, 409)

    def test_permission_review_is_private_and_never_uses_client_metadata(self):
        self.assertNotEqual(self.client.post("/gateway/skill-library/permissions/review",
                                             json={"chatId":None}).status_code, 200)
        self.assertFalse(self.access().json()["packages"])
        chat, registry, grant = self.access_fixture()
        first = self.access(chat)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertIn("no-store", first.headers["cache-control"])
        self.assertNotIn("Synthetic reviewed", first.text)
        self.assertNotIn("synthetic.native", first.text)
        self.assertEqual(self.access(chat, first.json(), "allow", capabilities=["exec"]).status_code, 400)
        self.assertEqual(self.access(None, first.json(), "allow").status_code, 409)
        self.assertEqual(self.access(chat, first.json(), "revoke", "other").status_code, 400)
        self.assertEqual(self.access(chat, first.json(), "trust-all", None).status_code, 400)
        self.assertEqual(self.access("no-conversation").status_code, 409)
        registry.set_enabled(self.config.local_subject, "personal", grant.skill_id, False, expected_revision=1)
        self.assertEqual(self.access(chat, first.json(), "always-allow").status_code, 409)
        self.assertEqual(self.access(chat, self.access(chat).json(), "allow").status_code, 409)

    def test_chat_and_workspace_choices_survive_reopen_and_block_stale_settings(self):
        chat, _, grant = self.access_fixture()
        current = self.access(chat).json()
        workspace = self.access().json()
        denied = self.access(chat, current, "not-now").json()
        self.assertEqual(denied["packages"][0]["status"], "denied")
        self.assertEqual(self.access(None, workspace, "trust-all", None).status_code, 409)
        allowed = self.access(chat, denied, "allow").json()
        self.assertEqual(allowed, self.access(chat).json())
        self.assertEqual(self.access(chat, current, "not-now").status_code, 409)
        trusted = self.access(None, self.access().json(), "trust-all", None).json()
        self.assertTrue(trusted["trustAll"])
        revoked = self.access(None, trusted, "revoke").json()
        self.assertFalse(revoked["packages"][0]["workspace"])
        self.assertEqual(self.access(chat, self.access(chat).json(), "allow").status_code, 409)
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        from skill_access import check_launch
        from fastapi import HTTPException
        with self.assertRaises(HTTPException):
            check_launch(policy, self.config.local_subject, chat, grant.version)
        reset = self.access(None, revoked, "reset").json()
        self.assertIsNone(reset["packages"][0]["workspace"])
        self.assertFalse(self.access(None, reset, "ask", None).json()["trustAll"])
        check_launch(policy, self.config.local_subject, chat, grant.version)

    def test_permission_controls_for_trusted_privileged_manifest_and_rollback(self):
        chat, registry, starter = self.access_fixture()
        grant = turns.ReviewedSkill(starter.skill_id, starter.version, frozenset({"network", "mcp"}))
        with patch("skill_access.reviewed_authorization", return_value=grant):
            initial = self.access(chat).json()
            self.assertEqual(initial["packages"][0]["capabilities"], ["mcp", "network"])
            self.assertEqual(initial["packages"][0]["status"], "ask")
            allowed = self.access(chat, initial, "allow").json()
            self.assertEqual(allowed["packages"][0]["status"], "approved")
            self.assertEqual(allowed["packages"][0]["scheduled"], "ask")
            remembered = self.access(chat, allowed, "always-allow").json()
            self.assertEqual(remembered["packages"][0]["scheduled"], "approved")
            self.assertTrue(self.access().json()["packages"][0]["workspace"])
            owner = self.config.local_subject
            registry.set_enabled(owner, "personal", grant.skill_id, False, expected_revision=1)
            registry.set_enabled(owner, "personal", grant.skill_id, True, expected_revision=2)
            self.assertEqual(self.access(chat, remembered, "revoke").status_code, 409)
            blocked = self.access(None, self.access().json(), "revoke").json()
            self.assertEqual(blocked["packages"][0]["status"], "denied")

    def test_another_client_and_package_round_trip_invalidate_approvals(self):
        chat, registry, starter = self.access_fixture()
        original = self.access(chat).json()
        owner, key = self.config.local_subject, starter.skill_id
        origin = self.config.authority_origin
        with TestClient(self.app, base_url=origin) as other:
            token, _ = self.app.state.gateway_sessions.issue(origin, "synthetic.alternate")
            other.cookies.set(self.config.session_cookie, token)
            csrf = other.get("/gateway/auth/csrf").json()["csrfToken"]
            headers = {"Origin": origin, "X-CSRF-Token": csrf}
            base = "/gateway/skill-library/permissions/"
            def decide(value):
                return other.post(base+"decide", headers=headers,
                    json=dict(chatId=chat, decision="not-now", skillId=key, review=value["review"]))
            fresh = other.post(base+"review", headers=headers, json=dict(chatId=chat)).json()
            self.assertNotEqual(original["review"], fresh["review"])
            self.assertEqual(decide(original).status_code, 409)
            self.assertEqual(decide(fresh).status_code, 200)
            self.assertEqual(self.access(chat, original, "allow").status_code, 409)
        denied = self.access(chat).json()
        self.assertFalse(denied["packages"][0]["chatChoice"])
        def state():
            return registry.detail(owner, key, workspace="personal")
        def move(action, target=None):
            row = state()
            registry.manage(owner, "personal", key, installation_id=row["installationId"],
                expected_revision=row["revision"], scope_revision=row["enablementRevision"],
                action=action, target=target)
        data = turns.fixture("Another reviewed edition")
        review = ReviewedImport(turns.inspect_zip(data).sha256, "SKILL.md", key,
            "New edition", ("MIT",), ("LICENSE",), "fixture", "TEST-REVIEW", True)
        row = state()
        new = registry.stage_update(owner, key, data, review, installation_id=row["installationId"],
            expected_revision=row["revision"])["versions"][-1]
        move("switch", new)
        move("enable")
        self.assertEqual(self.access(chat).json()["packages"], [])
        self.assertEqual(self.access(chat, denied, "always-allow").status_code, 409)
        move("switch", starter.version)
        move("enable")
        self.assertEqual(self.access(chat, denied, "allow").status_code, 409)
        restored = self.access(chat).json()
        self.assertFalse(restored["packages"][0]["chatChoice"])
        self.assertEqual(self.access(chat, restored, "allow").status_code, 200)

    def delegation(self, scheduled=False):
        root = self.config.state_dir
        self.owner, self.workspace = self.config.local_subject, "personal"
        self.registry = SkillRegistry(root / "skills")
        self.chats = SkillChats(root / "skill-chats")
        self.policy = SkillPermissions(root / "skill-permissions")
        self.manifests = {}
        self.turns = self.app.state.skill_dispatch
        self.turns.resolve_manifest = lambda owner, skill, version: self.manifests.get((owner, skill, version))
        parent = turns.TurnSelectionTests.install(self, "guide", {"network"})
        leaf = turns.TurnSelectionTests.install(self, "reader", {"network"})
        key = self.owner, leaf.skill_id, leaf.version
        self.source_id = "github.com/fixture/study#1.2"
        self.manifests[key] = replace(self.manifests[key], authorization=replace(leaf, verified_source=self.source_id))
        chat = self.turns.create_chat(self.owner, self.workspace, skill_id="guide")["chatId"]
        scope = self.owner, self.workspace, chat
        self.policy.decide(*scope, parent, "always-allow")
        top = SkillDispatch("root", "teacher", "guide", parent.version, parent.capabilities,
                            "private schedule" if scheduled else None)
        child = SkillDispatch("call", "reader agent", "reader", leaf.version, leaf.capabilities)
        self.turns.prepare_dispatch(*scope, engine="tutor", steps=[top])
        def dispatch(first=top, last=child, pin=None):
            if pin:
                return self.turns.resume_dispatch(*scope, engine="tutor", steps=[first, last], pin=pin)
            return self.turns.prepare_dispatch(*scope, engine="tutor", steps=[first, last])
        with self.assertRaises(ValueError):
            dispatch()
        return chat, top, child, dispatch

    def restart_gateway(self):
        self.client.close()
        self.app = create_app(self.config)
        self.client = TestClient(self.app, base_url=self.config.authority_origin)
        self.addCleanup(self.client.close)
        self.client.cookies.set(self.config.session_cookie, self.token)
        self.headers["X-CSRF-Token"] = self.client.get("/gateway/auth/csrf").json()["csrfToken"]
        self.turns = self.app.state.skill_dispatch
        # The encrypted request must never stand in for trusted worker registration.
        self.assertEqual(self.access().json()["requests"], [])
        self.turns.resolve_manifest = lambda owner, skill, version: self.manifests.get((owner, skill, version))

    def test_fresh_gateway_reviews_again_and_preserves_revocation(self):
        chat, parent, child, dispatch = self.delegation()
        first = self.access(chat).json()
        old = first["requests"][0]["token"]
        self.restart_gateway()
        second = self.access(chat).json()
        item, = second["requests"]
        self.assertNotEqual(item["token"], old)
        self.assertEqual(self.access(chat, first, "allow", old).status_code, 409)
        self.assertEqual(self.access(chat, second, "allow", item["token"]).status_code, 200)
        pin = dispatch()
        self.restart_gateway()
        self.assertTrue(dispatch(pin=pin))
        restored = self.access().json()
        item, = restored["requests"]
        self.assertTrue(item["admitted"])
        self.assertEqual(self.access(None, restored, "revoke", item["token"]).status_code, 200)
        self.restart_gateway()
        with self.assertRaises(ValueError):
            dispatch(pin=pin)
        self.chats.cancel_job(self.owner, self.workspace, chat, "tutor", parent.job_id)
        self.restart_gateway()
        self.assertFalse(self.access().json()["requests"])

    def test_only_a_verified_worker_can_restore_an_expired_assignment(self):
        with patch("skill_delegations._now", return_value=2000):
            chat, parent, child, dispatch = self.delegation(True)
            review = self.access().json()
            old = review["requests"][0]["token"]
            self.assertEqual(self.access(None, review, "always-allow", old).status_code, 200)
            pin = dispatch()
            disconnected = self.access().json()
        with patch("skill_delegations._now", return_value=2901):
            self.restart_gateway()
            with self.assertRaises(ValueError):
                dispatch(pin="0" * 64)
            with self.assertRaises(ValueError):
                dispatch(last=replace(child, job_id="other"), pin=pin)
            self.assertEqual(self.access().json()["requests"], [])
            self.assertTrue(dispatch(pin=pin))
            current = self.access().json()
            restored, = current["requests"]
            self.assertTrue(restored["admitted"])
            self.assertNotEqual(old, restored["token"])
            self.assertEqual(self.access(None, disconnected, "revoke", old).status_code, 409)
            self.assertEqual(self.access(None, current, "revoke", restored["token"]).status_code, 200)
            with self.assertRaises(ValueError):
                dispatch(pin=pin)

    def test_pending_private_schedule_is_encrypted_and_revalidated(self):
        chat, parent, child, dispatch = self.delegation(True)
        vault = self.turns.review_store
        row, = vault.list(self.owner, "skill-request")
        self.assertEqual(set(row), {"id", "revision", "created", "nonce", "stamp", "steps",
                                    "workspace", "engine", "chat"})
        self.assertNotIn(b"private schedule", vault.path.read_bytes())
        self.restart_gateway()
        restored = self.access().json()
        item, = restored["requests"]
        self.assertNotIn("private schedule", str(restored))
        self.assertEqual(self.access(None, restored, "allow", item["token"]).status_code, 409)
        key = self.owner, child.skill_id, child.version_ref
        old = self.manifests[key]
        self.manifests[key] = replace(old, authorization=replace(old.authorization, verified_source=None))
        self.assertFalse(self.access().json()["requests"])
        self.manifests[key] = old
        self.assertEqual(self.access(None, restored, "always-allow", item["token"]).status_code, 200)
        self.restart_gateway()
        self.assertTrue(dispatch())

    def test_gateway_expiry_clock_rollback_and_queue_cap(self):
        with patch("skill_delegations._now", return_value=2000), patch("skill_delegations._LIMIT", 2):
            chat, parent, child, dispatch = self.delegation()
            for name in ("second", "third"):
                with self.assertRaises(ValueError):
                    dispatch(last=replace(child, job_id=name, agent_id=name))
            rows = self.access(chat).json()["requests"]
            self.assertEqual([r["agent"] for r in rows], ["second", "third"])
        with patch("skill_delegations._now", return_value=2899):
            self.restart_gateway()
            with self.assertRaises(ValueError):
                dispatch(last=replace(child, job_id="third", agent_id="third"))
            self.assertEqual(len(self.access(chat).json()["requests"]), 2)
        with patch("skill_delegations._now", return_value=2900):
            self.assertFalse(self.access(chat).json()["requests"])
            with self.assertRaises(ValueError):
                dispatch()
        with patch("skill_delegations._now", return_value=2899):
            self.assertFalse(self.access(chat).json()["requests"])
            self.assertFalse(self.turns.review_store.list(self.owner, "skill-request"))

    def test_reissued_request_rejects_disconnected_view_and_changed_actor(self):
        with patch("skill_delegations._now", return_value=2000):
            chat, parent, child, dispatch = self.delegation(True)
            first = self.access().json()
        with patch("skill_delegations._now", return_value=2901):
            self.restart_gateway()
            self.assertFalse(self.access().json()["requests"])
            with self.assertRaises(ValueError):
                dispatch()
            second = self.access().json()
            old = first["requests"][0]["token"]
            self.assertNotEqual(second["requests"][0]["token"], old)
            self.assertEqual(self.access(None, first, "always-allow", old).status_code, 409)
            alternate = replace(child, agent_id="other tutor")
            with self.assertRaises(ValueError):
                dispatch(last=alternate)
            stale = second["requests"][0]["token"]
            self.assertEqual(self.access(None, second, "always-allow", stale).status_code, 409)
            self.restart_gateway()
            latest = self.access().json()
            row, = latest["requests"]
            self.assertEqual(row["agent"], "other tutor")
            self.assertEqual(self.access(None, latest, "always-allow", row["token"]).status_code, 200)
            pin = dispatch(last=alternate)
            with self.assertRaises(ValueError):
                dispatch(pin=pin)
            self.assertTrue(dispatch(last=alternate, pin=pin))

    def test_pending_decision_is_agent_parent_scope_and_install_specific(self):
        chat, parent, child, dispatch = self.delegation()
        first = self.access(chat).json()
        item, = first["requests"]
        self.assertEqual((item["agent"], item["parents"]), ("reader agent", ["teacher"]))
        self.assertEqual(item["status"], "ask")
        self.assertNotIn("Synthetic test fixture", str(first))
        other = self.turns.create_chat(self.owner, self.workspace)["chatId"]
        self.assertFalse(self.access(other).json()["requests"])
        refused = self.access(chat, first, "not-now", item["token"]).json()
        with self.assertRaises(ValueError):
            dispatch()
        allowed = self.access(chat, refused, "allow", item["token"]).json()
        self.assertEqual(allowed["requests"][0]["status"], "approved")
        pin = dispatch()
        self.assertTrue(dispatch(pin=pin))
        with self.assertRaises(ValueError):
            dispatch(last=replace(child, job_id="elsewhere", agent_id="other"))
        changed = replace(parent, job_id="another", agent_id="mentor")
        self.turns.prepare_dispatch(self.owner, self.workspace, chat, engine="tutor", steps=[changed])
        with self.assertRaises(ValueError):
            dispatch(first=changed, last=replace(child, job_id="another-child"))
        self.assertEqual(self.access(None, self.access().json(), "reset-agents", None).status_code, 200)
        with self.assertRaises(ValueError):
            dispatch(pin=pin)

    def test_cancelled_parent_or_leaf_cannot_be_approved_from_stale_view(self):
        chat, parent, child, dispatch = self.delegation()
        for step in (child, parent):
            if step == parent:
                with self.assertRaises(ValueError):
                    dispatch(last=replace(child, job_id="fresh"))
            stale = self.access().json()
            self.chats.cancel_job(self.owner, self.workspace, chat, "tutor", step.job_id)
            self.assertEqual(self.access(None, stale, "always-allow", stale["requests"][0]["token"]).status_code, 409)
            self.assertFalse(self.access().json()["requests"])

    def test_scheduled_agent_approval_excludes_other_schedules_engines_and_old_jobs(self):
        chat, parent, child, dispatch = self.delegation(True)
        scope = self.owner, self.workspace, chat
        first = self.access().json()
        item, = first["requests"]
        result = self.access(None, first, "always-allow", item["token"]).json()
        self.assertEqual(result["requests"][0]["status"], "approved")
        self.turns.permissions = SkillPermissions(self.policy.root)
        pin = dispatch()
        self.assertTrue(dispatch(pin=pin))
        alternate = replace(parent, job_id="alternative", schedule_id="other schedule")
        self.turns.prepare_dispatch(*scope, engine="tutor", steps=[alternate])
        with self.assertRaises(ValueError):
            dispatch(first=alternate, last=replace(child, job_id="alternative-child"))
        self.turns.prepare_dispatch(*scope, engine="classroom", steps=[parent])
        with self.assertRaises(ValueError):
            self.turns.prepare_dispatch(*scope, engine="classroom", steps=[parent, child])
        self.assertEqual(self.access(None, self.access().json(), "revoke", item["token"]).status_code, 200)
        self.policy.set_trust_all(self.owner, self.workspace, True)
        with self.assertRaises(ValueError):
            dispatch(pin=pin)
        with self.assertRaises(ValueError):
            dispatch(last=replace(child, job_id="next"))
        self.assertEqual(self.access(None, self.access().json(), "reset", item["token"]).status_code, 200)
        with self.assertRaises(ValueError):
            dispatch(pin=pin)
        self.assertTrue(dispatch(last=replace(child, job_id="another")))

    def test_unattended_actor_and_source_withdrawal_survive_restart(self):
        chat, parent, child, dispatch = self.delegation(True)
        first = self.access().json()
        item, = first["requests"]
        source, = first["sources"]
        self.assertNotIn("private schedule", str(first))
        self.assertEqual(self.access(None, first, "allow", item["token"]).status_code, 409)
        self.assertEqual(self.access(None, first, "trust-source", "other").status_code, 400)
        self.assertEqual(self.access(None, first, "trust-source", source["token"]).status_code, 200)
        self.turns.permissions = SkillPermissions(self.policy.root)
        pin = dispatch()
        self.assertTrue(dispatch(pin=pin))
        self.assertEqual(self.access(None, self.access().json(), "remove-trust", source["token"]).status_code, 200)
        with self.assertRaises(ValueError):
            dispatch(pin=pin)
        self.assertEqual(self.access(None, self.access().json(), "trust-source", source["token"]).status_code, 200)
        with self.assertRaises(ValueError):
            dispatch(pin=pin)

    def test_worker_session_binding_and_recovery(self):
        cfg = replace(self.config, local_workspace=True)
        client = TestClient(create_app(cfg), base_url=cfg.authority_origin)
        self.addCleanup(client.close)
        owner = cfg.local_subject
        registry = SkillRegistry(cfg.state_dir / "skills")
        key = "socratic-tutor"
        registry.set_enabled(owner, "personal", key, True, expected_revision=0)
        version = registry.detail(owner, key)["versionRef"]
        chats = SkillChats(cfg.state_dir / "skill-chats")
        chat = chats.create(owner, "personal", skill_id=key, version_ref=version)
        chats.bind_upstream_session(owner, "personal", chat["chatId"], "native")
        data = dict(chatId=chat["chatId"], session="native", job="turn", pin=None,
                    bindings=[dict(chat["bindings"][0], nativeName=SOCRATIC_NATIVE,
                                   bodySha256=hashlib.sha256(self.source).hexdigest())])
        path = "/internal/skills/check"
        def send(**extra):
            return client.post(path, json={**data, **extra},
                               headers={"X-Gateway-Internal-Secret":cfg.internal_secret})
        self.assertEqual(client.post(path, json=data).status_code, 404)
        with patch("chat_api.SOCRATIC_BLOB", git_blob(self.source)), patch("chat_api.LICENSE_BLOB", git_blob(self.notice)):
            first = send()
            self.assertEqual(first.status_code, 200, first.text)
            pin = first.json()["pin"]
            self.assertEqual(send(pin=pin).status_code, 200)
            scheduled = send(job="firing", schedule="weekly")
            self.assertEqual(scheduled.status_code, 200, scheduled.text)
            token = scheduled.json()["pin"]
            self.assertEqual(send(job="firing", schedule="weekly", pin=token).status_code, 200)
            self.assertEqual(send(job="firing", schedule="other", pin=token).status_code, 409)
            self.assertEqual(send(job="firing", pin=token).status_code, 409)
            # Exercise the production resolver across two independent gateway
            # instances. Only the original reminder is withdrawn.
            from skill_delegations import pending
            other = create_app(cfg).state.skill_dispatch
            def assignment():
                item, = pending(other.permissions, owner, "personal", chat["chatId"], other)
                return item
            info, conversation, scoped = assignment()
            self.assertEqual(info["agent"], "chat-reminder")
            self.assertTrue(info["admitted"])
            self.assertEqual(info["capabilities"], [])
            self.assertNotIn("weekly", str(info))
            other.permissions.revoke(owner, "personal", scoped)
            self.assertEqual(send(job="firing", schedule="weekly", pin=token).status_code, 409)
            self.assertEqual(send(job="tomorrow", schedule="weekly").status_code, 409)
            self.assertEqual(send(job="different", schedule="other").status_code, 200)
            self.assertEqual(send(pin=pin).status_code, 200)
            for extra in ({"session":"other"}, {"job":"replacement","pin":pin}, {"bindings":[]}):
                self.assertEqual(send(**extra).status_code, 409)
            registry.set_enabled(owner, "personal", key, False, expected_revision=1)
            self.assertEqual(send(pin=pin).status_code, 409)
            registry.set_enabled(owner, "personal", key, True, expected_revision=2)
            self.assertEqual(send().status_code, 409)
            self.assertEqual(send(job="new").status_code, 200)
