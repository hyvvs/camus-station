"""One inventory preserves native precedence, scope and identity boundaries."""
from dataclasses import replace
import io
import json
import unittest
from unittest.mock import patch
import zipfile

import httpx
from fastapi.testclient import TestClient
import jwt
from app import create_app
from deeptutor_client import SOCRATIC_NATIVE, git_blob
from skill_archives import inspect_zip
from skill_registry import ReviewedImport, SkillRegistry
import test_context_resolution as fixture


class SkillLibraryTests(unittest.TestCase):
    def setUp(self):
        fixture.ContextResolutionTests.setUp(self)
        self.config = replace(self.config, openmaic_api_origin="http://classroom:3000")
        self.app = create_app(self.config)
        self.client = TestClient(self.app, base_url=self.config.authority_origin)
        self.addCleanup(self.client.close)
        self.token, _ = self.app.state.gateway_sessions.issue(self.config.authority_origin, "synthetic.native.session")
        self.client.cookies.set(self.config.session_cookie, self.token)
        self.seen, self.allow, self.fail, self.revoke = [], None, None, False
        self.account = [{"name": "shared", "source": "user", "description": "Account version", "path": "private path"},
                        {"name": "builtin", "source": "builtin", "description": "Original built-in"},
                        {"name": "assigned", "source": "admin", "description": "Original granted skill"}]
        self.workspace = [{"name": "shared", "source": "user", "description": "Workspace version"}]
        self.classroom = [{"id": "shared", "name": "shared", "title": "Shared classroom skill", "source": "builtin", "description": "Original constraints", "content": "private instruction"}]
        self.native_body = "---\nname: synthetic-native-prompt\n---\nSynthetic reviewed prompt."
        self.app.state.native_context_resolver.transport = httpx.MockTransport(self.native)
        self.app.state.skill_library.transport = httpx.MockTransport(self.native)

    def native(self, request):
        self.seen.append((request.method, request.url.host, request.url.path, dict(request.url.params)))
        self.assertEqual(request.method, "GET")
        self.assertNotIn("cookie", request.headers)
        self.assertNotIn("x-owner-id", request.headers)
        if request.url.host == "classroom":
            claims = jwt.decode(request.headers["authorization"].removeprefix("Bearer "), self.app.state.gateway_assertions.private_key.public_key(), algorithms=["RS256"], audience="openmaic", issuer=self.config.issuer)
            self.assertEqual(claims["sub"], self.config.local_subject)
            if self.revoke: self.app.state.gateway_sessions.revoke_all(self.config.local_subject)
            if self.fail == "classroom": return httpx.Response(404)
            return httpx.Response(200, json=self.classroom)
        self.assertEqual(request.url.host, "tutor")
        self.assertEqual(request.headers["authorization"], "Bearer synthetic.native.session")
        if self.fail == "tutor": return httpx.Response(503, json={"secret": "never forward"})
        if request.url.path == "/api/auth/status":
            return httpx.Response(200, json={"enabled": True, "authenticated": True, "username": self.config.local_username, "user_id": "native-owner"})
        if request.url.path == "/api/settings/workspace/registrations":
            return httpx.Response(200, json={"root": "private path", "workspaces": [
                {"workspace_id": "native-general", "kind": "general", "resources": {"skills": self.allow}},
                {"workspace_id": "study", "kind": "workspace", "resources": {"skills": self.allow}}]})
        if request.url.path == "/api/settings/workspace/resources":
            scope = request.url.params["workspace_id"]
            self.assertEqual(scope, request.url.params["dt_workspace"])
            local = self.workspace if scope else []
            shadowed = {r["name"] for r in local}
            rows = [dict(r, source="workspace") for r in local]
            rows += [dict(r, source={"user":"account"}.get(r["source"], r["source"]))
                     for r in self.account if r["name"] not in shadowed]
            return httpx.Response(200, json={"skills": [
                dict(r, id=r["name"], source=getattr(self, "overrides", {}).get(r["name"], r["source"]))
                for r in rows]})
        if request.url.path == "/api/skills/" + SOCRATIC_NATIVE:
            return httpx.Response(200, json={"name": SOCRATIC_NATIVE, "source": "user", "content": self.native_body})
        return httpx.Response(404)

    def catalog(self, scope="", **kwargs):
        return self.client.get("/gateway/skill-library", params={"dt_workspace": scope}, **kwargs)

    def install(self, *, skill_id="socratic-tutor", source=b"Synthetic reviewed prompt.", owner=None):
        notice = b"Synthetic MIT notice"
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("skill/SKILL.md", source)
            z.writestr("LICENSE.md", notice)
        payload = archive.getvalue()
        review = ReviewedImport(inspect_zip(payload).sha256, "skill/SKILL.md", skill_id, "Socratic tutor", ("MIT",), ("LICENSE.md",), "synthetic-review", "TEST-LIBRARY-REVIEW", True)
        registry = SkillRegistry(self.config.state_dir / "skills")
        registry.install(owner or self.config.local_subject, payload, review)
        return source, notice

    def test_tab_context_belongs_to_the_local_owner_in_general_only(self):
        path = "/gateway/skill-library/draft-context"
        self.assertIsNone(self.client.get(path).json()["draftContext"])
        self.assertNotIn("draftContext", self.catalog().json())
        self.config = replace(self.config, local_workspace=True)
        self.app = create_app(self.config)
        self.app.state.skill_library.transport = httpx.MockTransport(self.native)
        self.app.state.native_context_resolver.transport = httpx.MockTransport(self.native)
        self.client = TestClient(self.app, base_url=self.config.authority_origin)
        self.addCleanup(self.client.close)
        token, _ = self.app.state.gateway_sessions.issue(self.config.authority_origin, "synthetic.native.session")
        self.client.cookies.set(self.config.session_cookie, token)
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["cache-control"])
        marker = response.json()["draftContext"]
        self.assertRegex(marker, r"^[a-f0-9]{64}$")
        self.assertEqual(self.catalog().json()["draftContext"], marker)
        self.assertNotIn("draftContext", self.catalog("study").json())
        self.assertEqual(self.client.get(path, params={"dt_workspace":"study"}).status_code, 403)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(path).status_code, 401)

    def test_native_inventories_share_one_flat_collection_without_private_fields(self):
        response = self.catalog(); self.assertEqual(response.status_code, 200, response.text)
        value = response.json(); self.assertTrue(value["complete"])
        self.assertEqual(len(value["skills"]), 4)
        self.assertEqual({row["origin"] for row in value["skills"]}, {"tutor", "classroom"})
        self.assertNotIn("private", response.text); self.assertNotIn("native-owner", response.text)
        self.assertNotIn("Bearer", response.text)
        self.assertEqual(len({row["id"] for row in value["skills"]}), 4)

    def test_no_store_and_ambiguous_names_fail_only_the_affected_collection(self):
        self.account.append(dict(self.account[0], description="Uncertain account entry"))
        response=self.catalog()
        self.assertIn("no-store",response.headers["cache-control"])
        result=response.json()
        self.assertFalse(result["complete"])
        self.assertEqual(result["engines"]["tutor"]["httpStatus"],502)
        self.assertEqual([r["origin"] for r in result["skills"]],["classroom"])
        self.account.pop()
        self.workspace.append(dict(self.workspace[0]))
        result=self.catalog("study").json()
        self.assertFalse(result["complete"])
        self.assertEqual(result["engines"]["classroom"]["status"],"ready")
        self.classroom.append(dict(self.classroom[0]))
        result=self.catalog().json()
        self.assertFalse(result["complete"])
        self.assertEqual(result["engines"]["tutor"]["status"],"ready")

    def test_named_history_changes_with_native_identity_or_session_and_never_grants_access(self):
        first = self.catalog("study").json()["scope"]["historyContext"]
        self.assertRegex(first, r"^[a-f0-9]{64}$")
        self.assertEqual(self.catalog("study").json()["scope"]["historyContext"],first)
        self.assertNotIn("historyContext",self.catalog().json()["scope"])
        self.assertNotIn("historyContext",self.catalog("foreign").json()["scope"])
        token,_ = self.app.state.gateway_sessions.issue(self.config.authority_origin,"synthetic.native.session")
        with TestClient(self.app,base_url=self.config.authority_origin) as second:
            second.cookies.set(self.config.session_cookie,token)
            other = second.get("/gateway/skill-library?dt_workspace=study").json()
            self.assertNotEqual(other["scope"]["historyContext"],first)
        def identity_sequence(*ids):
            users = iter(ids)
            def responder(request):
                if request.url.path == "/api/auth/status":
                    return httpx.Response(200,json=dict(enabled=True,authenticated=True,
                        username=self.config.local_username,user_id=next(users)))
                return self.native(request)
            transport = httpx.MockTransport(responder)
            self.app.state.native_context_resolver.transport = self.app.state.skill_library.transport = transport
        identity_sequence("new-native-id","new-native-id")
        changed = self.catalog("study")
        self.assertNotIn("new-native-id",changed.text)
        self.assertNotEqual(changed.json()["scope"]["historyContext"],first)
        identity_sequence("native-owner","new-native-id")
        interrupted = self.catalog("study").json()
        self.assertNotIn("historyContext",interrupted["scope"])
        self.assertEqual(interrupted["engines"]["tutor"]["httpStatus"],409)
        self.assertFalse(any(row["origin"]=="tutor" for row in interrupted["skills"]))
        self.assertTrue(any(row["origin"]=="classroom" for row in interrupted["skills"]))

    def test_named_view_tracks_registration_and_grants_without_exposing_private_details(self):
        meta = {"created_at": "version-one", "path": "hidden-folder"}
        def response(request):
            reply = self.native(request)
            if request.url.path.endswith("/registrations"):
                data = reply.json()
                data["workspaces"][-1].update(meta)
                return httpx.Response(200, json=data)
            return reply
        self.app.state.skill_library.transport = httpx.MockTransport(response)
        def view():
            reply = self.catalog("study")
            self.assertNotIn("hidden-folder", reply.text)
            return reply.json()["scope"]["historyContext"]
        unrestricted = view()
        self.allow = []
        denied = view()
        self.allow = ["shared", "assigned"]
        limited = view()
        self.assertEqual(len({unrestricted, denied, limited}), 3)
        self.allow.reverse()
        meta.update(display_name="renamed")
        self.assertEqual(view(), limited)
        meta.update(created_at="version-two")
        renewed = view()
        self.assertNotEqual(renewed, limited)
        meta.update(archived=True)
        self.assertNotEqual(view(), renewed)

    def test_change_during_named_read_drops_only_affected_inventory(self):
        for change in ("withdraw", "remove", "duplicate"):
            self.allow = None
            def response(request):
                reply = self.native(request)
                if request.url.path.endswith("/resources"):
                    self.allow = []
                if request.url.path.endswith("/registrations") and self.allow == []:
                    data = reply.json()
                    if change == "remove":
                        data["workspaces"].pop()
                    if change == "duplicate":
                        data["workspaces"].append(data["workspaces"][-1])
                    return httpx.Response(200, json=data)
                return reply
            self.app.state.skill_library.transport = httpx.MockTransport(response)
            result = self.catalog("study").json()
            self.assertNotIn("historyContext", result["scope"])
            self.assertEqual(result["engines"]["tutor"]["httpStatus"], 409)
            self.assertEqual([row["origin"] for row in result["skills"]], ["classroom"])
        self.app.state.skill_library.transport = httpx.MockTransport(self.native)
        self.allow = None
        self.assertTrue(self.catalog("study").json()["complete"])

    def test_workspace_shadowing_and_native_runtime_ceiling_are_preserved(self):
        self.allow = ["shared"]
        rows = self.catalog("study").json()["skills"]
        tutor = [row for row in rows if row["origin"] == "tutor"]
        self.assertEqual(len(tutor), 3)
        shared = next(row for row in tutor if row["name"] == "shared")
        self.assertEqual(shared["description"], "Workspace version")
        self.assertEqual(shared["native"]["layer"], "workspace")
        self.assertEqual(shared["availability"], {"tutor": "available"})
        self.assertTrue(all(row["availability"]["tutor"] == "workspace-disabled" for row in tutor if row["name"] != "shared"))
        self.assertIn(("GET", "tutor", "/api/settings/workspace/resources", {"dt_workspace": "study", "workspace_id": "study"}), self.seen)

    def test_explicit_none_does_not_inherit_all_skills(self):
        self.allow = []
        tutor = [row for row in self.catalog().json()["skills"] if row["origin"] == "tutor"]
        self.assertTrue(tutor)
        self.assertTrue(all(row["availability"]["tutor"] == "workspace-disabled" for row in tutor))

    def test_missing_unknown_or_duplicate_scope_and_spoof_fields_are_rejected(self):
        for suffix in ["", "?dt_workspace=&owner=other", "?dt_workspace=&dt_workspace=study"]:
            self.assertEqual(self.client.get("/gateway/skill-library" + suffix).status_code, 400)
        self.assertEqual(self.seen, [])
        value = self.catalog("foreign").json()
        self.assertFalse(value["complete"])
        self.assertEqual(value["engines"]["tutor"]["httpStatus"], 404)
        self.assertFalse(any(row["origin"] == "tutor" for row in value["skills"]))

    def test_partial_engine_failure_is_explicit_and_never_an_empty_complete_success(self):
        for engine in ["tutor", "classroom"]:
            self.fail = engine
            response = self.catalog(); self.assertEqual(response.status_code, 200)
            value = response.json(); self.assertFalse(value["complete"])
            self.assertEqual(value["engines"][engine]["status"], "unavailable")
            self.assertTrue(value["skills"])
            self.assertFalse(any(row["origin"] == engine for row in value["skills"]))
            self.assertNotIn("secret", response.text)

    def test_malformed_native_scope_and_skill_metadata_do_not_widen_availability(self):
        self.allow = "all"
        value = self.catalog().json(); self.assertEqual(value["engines"]["tutor"]["httpStatus"], 502)
        self.assertFalse(any(row["origin"] == "tutor" for row in value["skills"]))
        self.allow = None; self.account[0]["source"] = "unknown-source"
        self.assertEqual(self.catalog().json()["engines"]["tutor"]["httpStatus"], 502)

    def test_native_credentials_are_replaced_and_revocation_during_reads_is_denied(self):
        self.assertEqual(self.catalog(headers={"Authorization": "Bearer caller-forged", "X-Owner-Id": "other"}).status_code, 200)
        self.revoke = True
        self.assertEqual(self.catalog().status_code, 401)

    def test_authority_origin_and_enabled_mode_are_required(self):
        self.client.cookies.clear(); self.assertEqual(self.catalog().status_code, 401)
        native_origin = self.config.target_origins["tutor"]
        with TestClient(self.app, base_url=native_origin) as client:
            token, _ = self.app.state.gateway_sessions.issue(native_origin, "synthetic.native.session")
            client.cookies.set(self.config.session_cookie, token)
            self.assertEqual(client.get("/gateway/skill-library?dt_workspace=").status_code, 403)
        app = create_app(replace(self.config, continuous_frontend=False))
        with TestClient(app, base_url=self.config.authority_origin) as client:
            token, _ = app.state.gateway_sessions.issue(self.config.authority_origin, "synthetic.native.session")
            client.cookies.set(self.config.session_cookie, token)
            self.assertEqual(client.get("/gateway/skill-library?dt_workspace=").status_code, 404)
        self.assertEqual(self.seen, [])

    def test_reviewed_registry_is_owner_private_and_does_not_enable_another_scope(self):
        self.install(skill_id="owned")
        self.install(skill_id="foreign", owner="other-owner")
        value = self.catalog("study").json()
        rows = [row for row in value["skills"] if row["origin"] == "installed"]
        self.assertEqual([row["id"] for row in rows], ["installed:owned"])
        self.assertFalse(rows[0]["enabledInLegacyGeneral"])
        self.assertEqual(rows[0]["availability"], {})

    def test_only_verified_starter_bytes_link_the_existing_projection(self):
        source, notice = self.install()
        self.account.append({"name": SOCRATIC_NATIVE, "source": "user", "description": "Socratic learning"})
        with patch("skill_library.SOCRATIC_BLOB", git_blob(source)), patch("skill_library.LICENSE_BLOB", git_blob(notice)):
            rows = self.catalog().json()["skills"]
            canonical = next(row for row in rows if row["id"] == "installed:socratic-tutor")
            self.assertEqual(canonical["review"], "verified-starter-prompt")
            self.assertEqual(canonical["native"]["id"], SOCRATIC_NATIVE)
            self.assertFalse(any(row["name"] == SOCRATIC_NATIVE for row in rows))
            self.native_body = "Changed native prompt"
            rows = self.catalog().json()["skills"]
            self.assertTrue(any(row["name"] == SOCRATIC_NATIVE for row in rows))
            self.assertIsNone(next(row for row in rows if row["id"] == "installed:socratic-tutor")["native"])


if __name__ == "__main__":
    unittest.main()
