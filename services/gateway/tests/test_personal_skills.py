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
            if path == "/internal/camus/skill-choice":
                self.assertEqual(engine, "tutor")
                self.assertEqual(request.headers["X-Gateway-Internal-Secret"], self.config.internal_secret)
                self.assertEqual(set(json.loads(request.content)), {"id", "layer"})
                self.checked = (request.url.params["dt_workspace"], json.loads(request.content))
                if self.revoke:
                    self.app.state.gateway_sessions.revoke_all(self.config.local_subject)
                return httpx.Response(getattr(self, "check_code", 200),
                    json={"versionRef": getattr(self, "version", "sha256:" + "a"*64), "extra": "Private fixture"})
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
        if path == "/api/skills/" + fixture.SOCRATIC_NATIVE:
            return httpx.Response(200, json=dict(self.account[-1], content=self.native_body))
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

    def test_export_is_only_the_confirmed_personal_text_and_refuses_a_later_edit(self):
        ticket = self.install()
        row, = self.rows()
        def export(version):
            return self.client.post("/gateway/skill-library/export", headers=self.headers,
                                    json=dict(engine="tutor", id=row["nativeRowId"], review=version))
        result = export(ticket["versionRef"])
        self.assertEqual(result.status_code, 200)
        self.assertIn("no-store", result.headers["cache-control"])
        self.assertEqual(result.json(), {k:v for k,v in self.payload.items() if k != "destinations"})
        self.assertEqual(export("older").status_code, 409)
        self.saved["tutor"] += "Changed"
        self.assertEqual(export(ticket["versionRef"]).status_code, 409)
        self.assertEqual(self.created, ["tutor", "classroom"])

    def compare_transfer(self, code=200, **extra):
        result = self.client.post("/gateway/skill-library/compare-transfer", headers=self.headers,
                                  json={"handle":"my-review", **extra})
        self.assertEqual(result.status_code, code)
        self.assertIn("no-store", result.headers.get("cache-control", ""))
        return result.json()

    def test_transfer_between_independent_installations_compares_without_linking_or_overwriting(self):
        other = PersonalSkills()
        self.addCleanup(other.doCleanups)
        other.setUp()
        self.assertNotEqual(self.config.state_dir, other.config.state_dir)
        self.install()
        other.install()
        self.saved["tutor"] += "Edited independently."
        other.saved["classroom"] += "Local change."
        self.assertTrue(self.compare_transfer()["tutor"]["instructions"].endswith("Edited independently."))
        local = other.compare_transfer()
        self.assertTrue(local["classroom"]["instructions"].endswith("Local change."))
        self.assertEqual(local["tutor"]["instructions"], self.payload["instructions"])
        self.assertNotEqual(local["classroom"]["versionRef"], local["tutor"]["versionRef"])
        self.assertNotIn("Edited independently", str(local))
        other.call(code=409, instructions=self.compare_transfer()["tutor"]["instructions"])
        self.assertEqual(self.created, ["tutor","classroom"])
        self.assertEqual(other.created, self.created)
        self.assertTrue(other.saved["classroom"].endswith("Local change."))
        self.assertTrue(self.saved["tutor"].endswith("Edited independently."))

    def test_transfer_only_compares_accessible_unique_personal_copies(self):
        self.assertEqual(self.compare_transfer()["tutor"], {"status":"absent"})
        self.compare_transfer(400, handle="../bad")
        self.compare_transfer(400, instructions="Do not send")
        self.install()
        self.allow = []
        self.assertEqual(self.compare_transfer()["tutor"], {"status":"unavailable"})
        self.classroom.append(dict(id="usk_duplicate",name="my-review",source="user"))
        self.assertNotIn("instructions", str(self.compare_transfer()))
        self.allow = None
        self.fail = "classroom"
        result = self.compare_transfer()
        self.assertEqual(result["classroom"], {"status":"unavailable"})
        self.assertEqual(result["tutor"]["status"], "present")
        self.fail = None
        self.revoke = True
        self.compare_transfer(401)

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

    def copy(self, row, action="review-copy", proof=None, code=200):
        response = self.client.post("/gateway/skill-library/" + action, headers=self.headers,
                                    json=dict(id=row["id"], engine=row["origin"], review=proof))
        self.assertEqual(response.status_code, code, response.text)
        if code == 200:
            self.assertIn("no-store", response.headers["cache-control"])
        if action != "review-copy":
            self.assertNotIn("Private fixture", response.text)
        return response.json()

    def test_edited_destination_has_its_own_review_and_no_overwrite(self):
        initial = self.install()["versionRef"]
        self.saved["classroom"] = "One edit"
        row = next(r for r in self.rows() if r["origin"] == "classroom")
        self.assertTrue(row["canReviewCopy"])
        stale = self.copy(row)
        self.assertEqual(stale["instructions"], "One edit")
        other = self.copy(next(r for r in self.rows() if r["origin"] == "tutor"))
        self.assertEqual(other["title"], stale["handle"])
        self.assertNotEqual(other["instructions"], stale["instructions"])
        self.copy(row, "keep-copy", other["review"], 409)
        self.assertEqual(self.choose()["versionRef"], initial)
        self.assertIsNone(stale["destination"])
        self.saved["classroom"] = "Two edits"
        self.copy(row, "keep-copy", stale["review"], 409)
        current = self.copy(row)
        self.copy(row, "share-copy", current["review"], 409)
        self.assertEqual(self.copy(row, "keep-copy", current["review"])["destinations"], ["classroom"])
        self.assertEqual(self.choose("classroom")["review"], "personal-instructions")
        self.assertEqual(self.choose()["versionRef"], initial)
        self.assertEqual(len(self.rows()), 2)
        self.assertEqual(self.created, ["tutor", "classroom"])

    def test_agent_created_copy_needs_review_and_can_create_missing_chat_only(self):
        self.saved["classroom"] = self.payload["instructions"]
        self.classroom.append(dict(id="usk_personal", name="my-review", title="My method",
                                   description=self.payload["description"], source="user"))
        first = self.choose("classroom")
        self.assertEqual(first["review"], "independent")
        self.assertIn("confirm", first)
        self.assertNotIn("confirm", self.choose("classroom", confirm=first["confirm"]))
        row = next(r for r in fixture.SkillLibraryTests.catalog(self).json()["skills"]
                   if r["name"] == "My method")
        pending = self.copy(row)
        self.assertEqual(pending["destination"], "tutor")
        self.assertEqual(self.created, [])
        self.copy(row, "share-copy", pending["review"], 409)
        self.saved["classroom"] = "Updated elsewhere"
        self.copy(row, "share-copy", pending["share"], 409)
        self.saved["classroom"] = self.payload["instructions"]
        self.assertEqual(self.copy(row, "share-copy", pending["share"])["destinations"], ["tutor", "classroom"])
        self.assertEqual(self.created, ["tutor"])
        self.assertEqual(self.choose()["review"], "personal-instructions")
        self.assertEqual(self.choose("classroom")["review"], "personal-instructions")
        self.copy(row, "share-copy", pending["share"], 409)
        self.assertEqual(self.created, ["tutor"])

    def test_chat_copy_recovers_when_classroom_disconnects_during_create(self):
        self.payload["destinations"] = ["tutor"]
        version = self.install()["versionRef"]
        row, = self.rows()
        review = self.copy(row)
        self.assertEqual(review["destination"], "classroom")
        self.interrupt = True
        self.copy(row, "share-copy", review["share"], 409)
        self.assertEqual(self.choose()["versionRef"], version)
        self.assertEqual(list(self.saved), ["tutor"])
        self.interrupt = False
        again = self.copy(row)
        self.copy(row, "share-copy", again["share"])
        merged, = self.rows()
        self.assertEqual(merged["versionRef"], version)
        self.assertEqual(set(merged["targets"]), {"tutor", "classroom"})
        self.assertEqual(self.created, ["tutor", "classroom", "classroom"])
        self.assertIsNone(self.copy(row)["share"])

    def test_changes_during_copy_leave_both_files_visible_without_silent_approval(self):
        self.payload["destinations"] = ["tutor"]
        self.install()
        row, = self.rows()
        review = self.copy(row)
        self.change = True
        self.copy(row, "share-copy", review["share"], 409)
        self.assertEqual(self.saved["tutor"], "Updated elsewhere")
        self.assertEqual(self.saved["classroom"], self.payload["instructions"])
        self.assertEqual(len(self.rows()), 2)
        self.assertEqual(self.choose()["review"], "changed")
        self.assertEqual(self.choose("classroom")["review"], "independent")
        self.assertIsNone(self.copy(row)["share"])
        self.assertEqual(self.created, ["tutor", "classroom"])

    def test_only_the_same_owner_and_native_copy_can_complete_review(self):
        self.install()
        self.saved["classroom"] = "Edited"
        row = next(r for r in self.rows() if r["origin"] == "classroom")
        proof = self.copy(row)["review"]
        self.classroom[-1]["id"] = "usk_replacement"
        self.copy(row, "keep-copy", proof, 409)
        self.copy(dict(row, id="installed:other"), code=400)
        self.classroom[-1]["id"] = "usk_personal"
        self.revoke = True
        self.copy(row, "keep-copy", proof, 401)

    def test_removed_starter_leaves_a_separate_native_copy_with_a_fresh_choice(self):
        handle = fixture.SOCRATIC_NATIVE
        fixture.SkillLibraryTests.install(self)
        self.account.append(dict(name=handle, source="user", description="Socratic learning"))
        owner = self.config.local_subject
        registry = fixture.SkillRegistry(self.config.state_dir / "skills")
        revision = registry.detail(owner, "socratic-tutor")["revision"]
        registry.remove(owner, "socratic-tutor", expected_revision=revision)
        rows = fixture.SkillLibraryTests.catalog(self).json()["skills"]
        self.assertNotIn("installed:socratic-tutor", {r["id"] for r in rows})
        retained, = [r for r in rows if r["name"] == handle]
        self.assertEqual(retained["review"], "independent-copy")
        initial = self.choose(id=handle)
        self.assertEqual(initial["review"], "independent")
        self.native_body = "Private fixture edit."
        edited = self.choose(id=handle, confirm=initial["confirm"])
        self.assertNotEqual(initial["versionRef"], edited["versionRef"])
        accepted = self.choose(id=handle, confirm=edited["confirm"])
        self.assertNotIn("confirm", accepted)
        self.assertEqual(accepted["versionRef"], edited["versionRef"])
        self.assertEqual(self.created, [])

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

    def test_simultaneous_native_edits_preserve_both_copies_and_require_fresh_selection(self):
        self.install()
        for engine in ("tutor", "classroom"):
            path = "/api/skills/my-review" if engine == "tutor" else "/api/agent/skills/usk_personal"
            for independent in (False, True):
                options = {}
                if independent:
                    options["confirm"] = self.choose(engine)["confirm"]
                changed = self.saved[engine] + "\nSecond editor"
                def edit(request):
                    reply = self.native(request)
                    if request.url.path == path:
                        self.saved[engine] = changed
                    return reply
                self.app.state.skill_library.transport = httpx.MockTransport(edit)
                self.choose(engine, code=409, **options)
                self.app.state.skill_library.transport = httpx.MockTransport(self.native)
                self.assertEqual(self.saved[engine], changed)
                self.assertEqual(self.choose(engine)["review"], "changed")
        self.assertEqual(self.created, ["tutor", "classroom"])

    def test_workspace_confirmation_tracks_grants_and_rechecks_after_version_lookup(self):
        self.install()
        self.saved["tutor"] = self.saved["tutor"] + "Independent edit"
        first = self.choose(workspace="study")
        self.allow = ["my-review"]
        again = self.choose(workspace="study", confirm=first["confirm"])
        self.assertNotEqual(again["confirm"], first["confirm"])
        self.assertNotIn("confirm", self.choose(workspace="study", confirm=again["confirm"]))
        self.allow = None
        def withdraw(request):
            reply = self.native(request)
            if request.url.path in ("/internal/camus/skill-choice", "/api/skills/my-review"):
                self.allow = []
            return reply
        self.app.state.skill_library.transport = httpx.MockTransport(withdraw)
        self.choose(workspace="study", code=409)
        self.allow = None
        self.choose(workspace="study", layer="workspace", id="shared", code=409)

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

    def test_runtime_layer_choice_rechecks_access_and_returns_only_the_pin(self):
        self.overrides = {"builtin": "admin"}
        rows = self.client.get("/gateway/skill-library?dt_workspace=").json()["skills"]
        self.assertEqual([r["native"]["layer"] for r in rows if r["name"] == "builtin"], ["admin"])
        for layer, name, scope in [("admin", "builtin", ""), ("account", "shared", ""),
                                   ("workspace", "shared", "study")]:
            result = self.choose(layer=layer, id=name, workspace=scope)
            self.assertEqual(result["versionRef"], "sha256:" + "a"*64)
            self.assertEqual(self.checked, (scope, {"id":name, "layer":layer}))
        self.version = None
        self.choose(layer="admin", id="builtin", code=503)
        self.check_code = 409
        self.choose(layer="admin", id="builtin", code=409)
        self.check_code = 200
        self.version = "sha256:" + "b"*64
        self.revoke = True
        self.choose(layer="admin", id="builtin", code=401)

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
