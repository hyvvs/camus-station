"""Synthetic personal prompts. Use the real gateway, preferences and CSRF checks."""
import json
import unittest

import httpx
import test_skill_library as fixture
from personal_skills import preferences, SCOPE


class PersonalSkills(unittest.TestCase):
    def setUp(self):
        fixture.SkillLibraryTests.setUp(self)
        self.headers = {"Origin": self.config.authority_origin,
                        "X-CSRF-Token": self.client.get("/gateway/auth/csrf").json()["csrfToken"]}
        self.payload = dict(handle="my-review", description="Check a claim.",
                            instructions="Private fixture question.\nCompare two examples.",
                            destinations=["tutor", "classroom"])
        self.created = []
        self.saved = {}
        self.interrupt = False
        self.change = False

    def native(self, request):
        path = request.url.path
        engine = request.url.host
        if request.method == "POST":
            self.assertNotIn("cookie", request.headers)
            self.assertNotIn("x-owner-id", request.headers)
            self.assertIn("authorization", request.headers)
            self.assertNotIn(engine, self.saved)
            self.created.append(engine)
            if engine == "tutor":
                self.assertEqual(path, "/api/skills/create")
                data = json.loads(request.content)
                self.assertEqual(set(data), {"name", "content", "description", "tags"})
                self.assertEqual(data["tags"], [])
                self.account.append(dict(name=data["name"], description=data["description"], source="user"))
                self.saved[engine] = "---\nname: my-review\n---\n\n" + data["content"] + "\n"
            else:
                self.assertEqual(path, "/api/agent/skills")
                self.assertIn(b'filename="SKILL.md"', request.content)
                self.assertIn(b'name: "my-review"', request.content)
                self.assertIn(self.payload["instructions"].encode(), request.content)
                if self.interrupt:
                    return httpx.Response(503)
                self.saved[engine] = self.payload["instructions"]
                self.classroom.append(dict(id="usk_personal", name="my-review", title="my-review",
                                           description=self.payload["description"], source="user"))
                if self.change:
                    self.saved["tutor"] = "Updated elsewhere"
            return httpx.Response(201, json={})
        if path == "/api/settings/workspace/resources":
            entries = {r["name"]: {"user": "account"}.get(r["source"], r["source"]) for r in self.account}
            if request.url.params.get("workspace_id"):
                entries.update({r["name"]: "workspace" for r in self.workspace})
            entries.update(getattr(self, "overrides", {}))
            return httpx.Response(200, json={"skills": [dict(id=k, source=v) for k, v in entries.items()]})
        if path == "/api/skills/my-review":
            return httpx.Response(200, json=dict(self.account[-1], content=self.saved[engine]))
        if path.startswith("/api/agent/skills/"):
            return httpx.Response(200, json=dict(id=path.split("/")[-1], content=self.saved[engine]))
        return fixture.SkillLibraryTests.native(self, request)

    def call(self, action="review", code=200, **extra):
        response = self.client.post("/gateway/skill-library/" + action, headers=self.headers,
                                    json={**self.payload, **extra})
        self.assertEqual(response.status_code, code, response.text)
        self.assertNotIn("Private fixture", response.text)
        if code == 200:
            self.assertIn("no-store", response.headers["cache-control"])
        return response.json()

    def install(self):
        first = self.call()
        saved = self.call("install", review=first["review"])
        self.assertEqual(first["versionRef"], saved["versionRef"])
        return first

    def rows(self, scope=""):
        res = self.client.get("/gateway/skill-library", params={"dt_workspace":scope})
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("Private fixture", res.text)
        return [r for r in res.json()["skills"] if r["name"] == "my-review"]

    def test_exact_pins_merge_native_projections_only_after_explicit_confirmation(self):
        review = self.install()
        self.assertEqual(self.created, ["tutor", "classroom"])
        item, = self.rows()
        self.assertEqual(item["versionRef"], review["versionRef"])
        self.assertEqual(item["targets"]["classroom"]["id"], "usk_personal")
        self.assertEqual(item["targets"]["tutor"]["id"], "my-review")
        self.assertEqual(self.call()["destinations"], {"tutor":"existing", "classroom":"existing"})
        self.call("install", 409, review=review["review"])
        self.install()
        self.assertEqual(self.created, ["tutor", "classroom"])
        self.allow = []
        self.assertEqual(self.rows()[0]["availability"]["tutor"], "workspace-disabled")
        self.call(code=403)
        self.workspace.append(dict(name="my-review", description="My own override", source="user"))
        self.assertEqual(len(self.rows("study")), 2)
        self.assertNotIn("Private fixture", str(preferences(self.app.state.skill_library).get(
            self.config.local_subject, SCOPE)))

    def test_foreign_handle_collision_and_replacement_are_never_adopted(self):
        self.install()
        self.classroom[-1]["id"] = "usk_reinstalled"
        self.assertEqual(len(self.rows()), 2)
        self.assertEqual(self.rows()[1]["review"], "changed")
        self.saved["classroom"] = "A different personal prompt"
        self.call(code=409)
        self.assertEqual(self.created, ["tutor", "classroom"])
        self.classroom.pop()
        self.assertEqual(len(self.rows()), 1)
        self.assertEqual(self.rows()[0]["origin"], "tutor")

    def test_content_target_grants_session_and_scope_are_revalidated(self):
        first = self.call()
        self.assertFalse(self.created)
        for changes in (dict(destinations=["tutor"]), dict(instructions="Changed after approval")):
            self.call("install", 409, review=first["review"], **changes)
        self.allow = []
        self.call("install", 403, review=first["review"])
        self.allow = None
        self.revoke = True
        self.call("install", 401, review=first["review"])
        self.assertFalse(self.created)

    def test_partial_install_can_resume_with_no_deletes_or_duplicate_chat_write(self):
        self.interrupt = True
        first = self.call()
        self.call("install", 409, review=first["review"])
        self.assertEqual(self.rows()[0]["review"], "native-not-evaluated")
        self.interrupt = False
        self.call("install", 409, review=first["review"])
        self.assertEqual(self.install()["destinations"], {"tutor":"existing", "classroom":"new"})
        self.assertEqual(self.created, ["tutor", "classroom", "classroom"])
        self.assertEqual(len(self.rows()), 1)

    def test_edit_during_second_write_never_publishes_one_shared_version(self):
        self.change = True
        first = self.call()
        self.call("install", 409, review=first["review"])
        self.assertEqual(self.saved["tutor"], "Updated elsewhere")
        self.assertEqual(len(self.rows()), 2)
        self.assertTrue(all(not r["versionRef"] for r in self.rows()))

    def test_unavailable_classroom_does_not_authorize_an_implicit_fallback(self):
        self.fail = "classroom"
        self.call(code=404)
        self.assertFalse(self.created)
        self.payload["destinations"] = ["tutor"]
        self.install()
        self.assertEqual(self.created, ["tutor"])
        self.assertEqual(self.rows()[0]["review"], "personal-instructions")

    def choose(self, engine="tutor", code=200, **extra):
        data = dict(engine=engine, workspace="", id="my-review" if engine == "tutor" else "usk_personal",
                    layer="account" if engine == "tutor" else "user", confirm=None)
        response = self.client.post("/gateway/skill-library/select", headers=self.headers, json={**data, **extra})
        self.assertEqual(response.status_code, code, response.text)
        self.assertNotIn("Private fixture", response.text)
        if code == 200:
            self.assertIn("no-store", response.headers["cache-control"])
        return response.json()

    def test_selection_rechecks_each_version_and_confirmation_never_relinks_an_edit(self):
        version = self.install()["versionRef"]
        for engine in ("tutor", "classroom"):
            self.assertEqual(self.choose(engine)["versionRef"], version)
        self.saved["classroom"] = "One local edit"
        first = self.choose("classroom")
        self.assertEqual(first["review"], "changed")
        self.saved["classroom"] = "Second local edit"
        current = self.choose("classroom", confirm=first["confirm"])
        self.assertNotEqual(current["confirm"], first["confirm"])
        self.assertNotEqual(current["versionRef"], first["versionRef"])
        accepted = self.choose("classroom", confirm=current["confirm"])
        self.assertNotIn("confirm", accepted)
        self.assertEqual(accepted["versionRef"], current["versionRef"])
        self.assertEqual(self.choose()["versionRef"], version)
        self.choose(code=409, confirm=current["confirm"])
        self.assertEqual(len(self.rows()), 2)
        self.assertEqual(self.created, ["tutor", "classroom"])

    def test_selection_obeys_workspace_limits_runtime_precedence_and_removed_destinations(self):
        self.install()
        self.allow = []
        self.choose(code=409)
        self.allow = None
        self.workspace.append(dict(name="my-review", description="Other skill", source="user"))
        self.choose(workspace="study", code=409)
        self.assertEqual(self.choose(workspace="study", layer="workspace")["review"], "native")
        self.choose(id="builtin", layer="admin", code=409)
        self.overrides = {"builtin": "admin"}
        self.assertEqual(self.choose(id="builtin", layer="admin")["review"], "native")
        self.choose(id="builtin", layer="builtin", code=409)
        self.classroom.pop()
        self.choose("classroom", code=409)
        self.choose("classroom", id="shared", layer="builtin")
        self.choose("classroom", code=400, workspace="study")
        self.choose(code=400, owner="other")
        self.revoke = True
        self.choose("classroom", code=401, id="shared", layer="builtin")

    def test_unreadable_pins_leave_original_entries_visible_without_silent_authorization(self):
        self.install()
        store = preferences(self.app.state.skill_library)
        path = store._path(self.config.local_subject, SCOPE)
        path.write_text("invalid", encoding="utf-8")
        self.assertEqual(len(self.rows()), 2)
        self.choose(code=409)
        self.call(code=409)
        self.assertEqual(path.read_text(encoding="utf-8"), "invalid")

    def test_invalid_input_and_absent_csrf_never_reach_the_engines(self):
        for changes in (dict(handle="other"), dict(destinations=["tutor","tutor"]), dict(owner="other"),
                        dict(instructions="---\nname: unreviewed\n---\ncontent"),
                        dict(instructions="x"*65537), dict(instructions=""), dict(destinations=[]),
                        dict(capabilities=["network"]), dict(workspace="another")):
            self.call(code=400, **changes)
        self.headers = {"Origin": self.config.authority_origin}
        self.call(code=403)
        self.assertFalse(self.seen or self.created)
