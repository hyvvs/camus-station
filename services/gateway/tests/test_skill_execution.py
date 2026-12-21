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
from skill_turns import SkillTurns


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
            for extra in ({"session":"other"}, {"job":"replacement","pin":pin}, {"bindings":[]}):
                self.assertEqual(send(**extra).status_code, 409)
            registry.set_enabled(owner, "personal", key, False, expected_revision=1)
            self.assertEqual(send(pin=pin).status_code, 409)
            registry.set_enabled(owner, "personal", key, True, expected_revision=2)
            self.assertEqual(send().status_code, 409)
            self.assertEqual(send(job="new").status_code, 200)
