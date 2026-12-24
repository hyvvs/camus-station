"""Synthetic archives only. No account data, provider or outbound network."""
import base64
import io
import tarfile
import unittest
from unittest.mock import patch
import zipfile

from fastapi.testclient import TestClient
import httpx
import test_skill_library as library
from skill_registry import SkillRegistry


def packed(files, commit=""):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as archive:
        archive.comment = commit.encode()
        for path, body in files.items():
            archive.writestr(path, body)
    return result.getvalue()


def encode(data):
    return base64.b64encode(data).decode()


class ImportTests(unittest.TestCase):
    native = library.SkillLibraryTests.native
    url = "/gateway/skill-library/imports/"

    def setUp(self):
        library.SkillLibraryTests.setUp(self)
        self.headers = {"Origin": self.config.authority_origin,
                        "X-CSRF-Token": self.client.get("/gateway/auth/csrf").json()["csrfToken"]}
        self.registry = SkillRegistry(self.config.state_dir / "skills")
        self.owner = self.config.local_subject
        self.files = {"book/SKILL.md": "---\nname: study-sample\n---\nUse an example.",
                      "book/notes.txt": "reference", "LICENSE": "SPDX-License-Identifier: MIT",
                      "other/SKILL.md": "Other", "other/NOTICE": "Elsewhere"}
        self.pin, self.publisher, self.bad, self.calls = "1" * 40, 100, "", []
        self.app.state.skill_library.import_transport = httpx.MockTransport(self.remote)

    def remote(self, request):
        self.assertNotIn("authorization", request.headers)
        self.assertNotIn("cookie", request.headers)
        self.assertEqual(request.method, "GET")
        self.calls.append(str(request.url))
        if self.bad == "redirect":
            return httpx.Response(302, headers={"Location": "https://example.invalid/"})
        if request.url.host == "api.github.com":
            if request.url.path.startswith("/repos/demo/test/commits/"):
                return httpx.Response(200, json={"sha": self.pin})
            self.assertEqual(request.url.path, "/repos/demo/test")
            return httpx.Response(200, json={"owner": {"id": self.publisher}, "id": 200,
                "private": False, "default_branch": "main", "full_name": "demo/test"})
        self.assertEqual(str(request.url), "https://codeload.github.com/demo/test/zip/" + self.pin)
        if self.bad == "changed":
            self.publisher += 1
        data = packed({"test-" + self.pin + "/" + key: value for key, value in self.files.items()},
                      "" if self.bad == "comment" else self.pin)
        return httpx.Response(200, content=data)

    def post(self, method, data, code=200):
        response = self.client.post(self.url + method, json=data, headers=self.headers)
        self.assertEqual(response.status_code, code, response.text[:300])
        return response.json()

    def preview(self, body=None):
        ticket = self.post("preview", body or {"archive": encode(packed(self.files))})
        return dict(token=ticket["token"], selected=next(p for p in ticket["paths"] if p.endswith("book/SKILL.md")))

    def review(self, body=None):
        data = self.preview(body)
        info = self.post("details", data)
        self.assertFalse(info["blocked"], info["blocked"])
        return dict(data, confirmed=True, licenses=["MIT"], review=info["review"])

    def current(self):
        return self.registry.detail(self.owner, "study-sample", workspace="personal")

    def selection(self):
        result = self.client.get("/gateway/skill-library?dt_workspace=")
        self.assertEqual(result.status_code, 200)
        return next(r["package"]["origin"] for r in result.json()["skills"] if r.get("package"))

    def test_catalog_source_is_taken_from_the_active_receipt(self):
        self.post("install", self.review())
        response = self.client.get("/gateway/skill-library?dt_workspace=")
        row = next(r for r in response.json()["skills"] if r.get("package"))
        self.assertEqual(row["package"]["sourceLabel"], "Local ZIP")
        self.assertNotIn("sourceLabel", row["package"]["origin"])
        self.assertNotIn("body", row["package"].get("guidance", {}))

    def switch_review(self, target, client=None):
        response = (client or self.client).get("/gateway/skill-library?dt_workspace=")
        self.assertEqual(response.status_code, 200)
        package = next(r["package"] for r in response.json()["skills"] if r.get("package"))
        return next(v["switchReview"] for v in package["versions"] if v["versionRef"] == target)

    def test_compare_input_changes_with_identical_instructions(self):
        import json
        self.post("install", self.review())
        previous = None
        for required in (False, True, None):
            new = {"commands":[{"name":"review","label":"Review","fields":[
                {"name":"focus","type":"text","label":"Focus","required":required}]}]}
            self.files["book/skill.ui.json"] = json.dumps(new)
            self.post("install", self.review())
            now = self.current()
            target = now["versions"][-1]
            payload = {key:now[key] for key in ("skillId","installationId","versionRef","revision")}
            response = self.client.post("/gateway/skill-library/packages/compare", headers=self.headers,
                                        json=dict(payload, target=target))
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()
            self.assertEqual(result["current"], result["proposed"])
            self.assertEqual(result["actions"], dict(current=previous, proposed=new if required is not None else False, changed=True))
            self.assertEqual(self.current(), now)
            if required is False:
                body = dict(action="switch", target=target, skillId=now["skillId"], switchReview=self.switch_review(target),
                            installationId=now["installationId"],revision=now["revision"],
                            scopeRevision=now["enablementRevision"])
                change = self.client.post("/gateway/skill-library/packages/manage", headers=self.headers, json=body)
                self.assertEqual(change.status_code, 200, change.text)
                previous = new

    def test_competing_updates_compare_in_both_directions_without_changing_activation(self):
        self.post("install", self.review())
        active = self.current()["versionRef"]
        self.files["book/SKILL.md"] += "\nFirst candidate"
        first_text = self.files["book/SKILL.md"]
        first = self.review()
        self.files["book/SKILL.md"] = first_text.replace("First", "Second")
        self.files["LICENSE"] += "\nUpdated notice"
        self.files["book/extra.txt"] = "Private reference. Do not send."
        second = self.review()
        self.post("install", first)
        self.post("install", second, 409)
        self.assertEqual(len(self.current()["versions"]), 2)
        self.post("install", self.review())
        now = self.current()
        self.assertEqual(now["versionRef"], active)
        a, b = now["versions"][-2:]
        endpoint = "/gateway/skill-library/packages/"
        guard = {k:now[k] for k in ("skillId","installationId","versionRef","revision")}
        def compare(before, after, code=200):
            result = self.client.post(endpoint+"compare", headers=self.headers,
                                      json=dict(guard, against=before, target=after))
            self.assertEqual(result.status_code, code, result.text[:160])
            self.assertNotIn("Private reference", result.text)
            if code != 200:
                self.assertNotIn("candidate", result.text)
            return result.json()
        for bad in [active, b, "missing"]:
            compare(bad, b, 409)
        compare(None, b, 400)
        forward, reverse = compare(a, b), compare(b, a)
        self.assertEqual(forward["current"], first_text)
        self.assertEqual(forward["proposed"], reverse["current"])
        self.assertEqual(reverse["proposed"], first_text)
        self.assertTrue(forward["comparison"]["noticesChanged"])
        self.assertEqual(forward["comparison"]["modified"], 1)
        self.assertEqual(forward["comparison"]["added"], 1)
        self.assertEqual(reverse["comparison"]["removed"], 1)
        self.assertEqual(self.current(), now)
        tokens = {target:self.switch_review(target) for target in (a, b)}
        def switch(target):
            return self.client.post(endpoint+"manage", headers=self.headers, json=dict(
                action="switch", target=target, switchReview=tokens[target],
                skillId=now["skillId"], installationId=now["installationId"],
                revision=now["revision"], scopeRevision=now["enablementRevision"]))
        self.assertEqual(switch(a).status_code, 200)
        compare(a, b, 409)
        self.assertEqual(switch(b).status_code, 409)
        self.assertEqual(self.current()["versionRef"], a)
        self.assertEqual(self.current()["versions"], now["versions"])

    def test_independent_pack_updates_racing_to_switch_keep_every_saved_copy(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from skill_registry import RegistryConflict

        original = self.pack_bytes(self.pack_selections())
        active = self.current()["versionRef"]
        candidates = {}
        for direction in ("North", "South"):
            peer = ImportTests()
            peer.setUp()
            self.addCleanup(peer.doCleanups)
            peer.files["book/SKILL.md"] += "\n" + direction
            archive = peer.pack_bytes(peer.pack_selections())
            self.assertTrue(self.post("install", self.review({"archive": encode(archive)}))["staged"])
            candidates[self.current()["versions"][-1]] = archive
        row = self.current()
        self.assertEqual(len(candidates), 2)
        self.assertEqual(original, self.pack_bytes(self.installed_reviews()))
        a, b = candidates
        compare = {k:row[k] for k in ("skillId","installationId","versionRef","revision")}
        # A fresh gateway over the saved app directory can reconstruct the
        # comparison without the browser's import tickets or the first session.
        origin = self.config.authority_origin
        def reopened():
            app = library.create_app(self.config)
            app.state.skill_library.transport = httpx.MockTransport(self.native)
            app.state.native_context_resolver.transport = httpx.MockTransport(self.native)
            with TestClient(app, base_url=origin) as client:
                session, _ = app.state.gateway_sessions.issue(origin, "synthetic.native.session")
                client.cookies.set(self.config.session_cookie, session)
                csrf = client.get("/gateway/auth/csrf").json()["csrfToken"]
                return client.post("/gateway/skill-library/packages/compare",
                                   headers={"Origin":origin,"X-CSRF-Token":csrf},
                                   json=dict(compare, against=a, target=b))
        compared = reopened()
        self.assertEqual(compared.status_code, 200)
        self.assertIn("North", compared.json()["current"])
        self.assertIn("South", compared.json()["proposed"])
        ready = Barrier(2, timeout=10)
        def switch(snapshot, target):
            store = SkillRegistry(self.config.state_dir / "skills")
            return store.manage(self.owner, "personal", snapshot["skillId"], action="switch", target=target,
                                installation_id=snapshot["installationId"], expected_revision=snapshot["revision"],
                                scope_revision=snapshot["enablementRevision"])
        def compete(target):
            ready.wait()
            try:
                return switch(row, target)["versionRef"]
            except RegistryConflict:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(compete, candidates))
        self.assertEqual(outcomes.count(None), 1)
        winner = self.current()["versionRef"]
        self.assertIn(winner, outcomes)
        self.assertEqual(reopened().status_code, 409)
        self.assertEqual(candidates[winner], self.pack_bytes(self.installed_reviews()))
        # The losing choice must still be reviewable and recoverable from disk.
        other = b if winner == a else a
        for ref, archive in ((other, candidates[other]), (active, original)):
            restored = switch(self.current(), ref)
            self.assertFalse(restored["enabled"])
            self.assertEqual(restored["versions"], row["versions"])
            self.assertEqual(archive, self.pack_bytes(self.installed_reviews()))

    def test_installed_text_comparison_never_switches_versions(self):
        self.post("install", self.review())
        old = self.current()
        original = self.files["book/SKILL.md"]
        self.files["book/SKILL.md"] += "\nShow a second example."
        self.post("install", self.review())
        now = self.current()
        target = now["versions"][-1]
        url = "/gateway/skill-library/packages/compare"
        payload = {key:now[key] for key in ("skillId","installationId","versionRef","revision")}
        payload["target"] = target
        self.assertEqual(now["versionRef"], old["versionRef"])
        self.assertNotEqual(now["versionRef"], target)
        self.assertNotEqual(self.client.post(url,json=payload).status_code,200)
        for key in payload:
            wrong = old["revision"] if key == "revision" else "other"
            response = self.client.post(url, headers=self.headers, json={**payload,key:wrong})
            self.assertEqual(response.status_code,409)
            self.assertNotIn("Show a second example", response.text)
        good = self.client.post(url, headers=self.headers, json=payload)
        self.assertEqual(good.json(), dict(current=original, proposed=self.files["book/SKILL.md"]))
        self.assertIn("no-store",good.headers["cache-control"])
        self.assertEqual(now, self.current())

    def test_inactive_files_are_local_to_selection_and_identical_after_install(self):
        import hashlib
        code = "Harmless test fixture. Never include these bytes in the file review."
        self.files.update({"book/run.py":code, "book/scripts/lesson.mjs":code,
                           "other/skip.js":"Unselected"})
        expected = [dict(path=name, kind=kind, size=len(code), digest=hashlib.sha256(code.encode()).hexdigest())
                    for name, kind in [("run.py","Python"), ("scripts/lesson.mjs","JavaScript module")]]
        preview = self.post("details", self.preview())
        self.post("install", self.review())
        for info in (preview, self.post("installed", self.selection())):
            self.assertEqual(info["inactiveFiles"], expected)
            self.assertNotIn(code, str(info))
            self.assertIn("review only", info["compatibility"])
        self.assertFalse(self.current()["enabled"])

    def test_exact_selection_authority_storage_and_consumption(self):
        self.files["book/scripts/probe.sh"] = "Example text only"
        data = self.review()
        for invalid in [dict(confirmed=1), dict(licenses=[]), dict(licenses=["ISC"]),
                        dict(licenses=["GPL-3.0"]), dict(source="github.com/demo/test")]:
            self.post("install", {**data, **invalid}, 400)
        self.post("install", dict(data, selected="other/SKILL.md"), 409)
        self.assertEqual(self.registry.list(self.owner), [])
        self.assertFalse(self.post("install", data)["staged"])
        self.post("install", data, 409)
        row = self.current()
        self.assertFalse(row["enabled"])
        self.assertEqual(row["inheritedNotices"], ["LICENSE"])
        self.assertEqual(row["executableCandidates"], ["scripts/probe.sh"])
        view = self.post("installed", self.selection())
        self.assertEqual(view["source"], "Local ZIP")
        self.assertEqual(view["notices"], [dict(path="LICENSE", text=self.files["LICENSE"])])
        self.assertEqual(view["instructions"], self.files["book/SKILL.md"])
        self.assertNotIn("other/NOTICE", view["files"])
        self.assertTrue(self.post("details", self.preview())["blocked"])
        self.assertFalse(self.calls)

    def test_tar_and_compressed_packages_use_the_same_disabled_installation_and_review(self):
        def bundle(mode):
            out = io.BytesIO()
            with tarfile.open(fileobj=out,mode=mode) as archive:
                for path, text in self.files.items():
                    entry = tarfile.TarInfo("./"+path)
                    entry.size = len(text.encode())
                    entry.mtime = 1.5
                    entry.mode = 0o755 if path.endswith("run") else 0o644
                    archive.addfile(entry,io.BytesIO(text.encode()))
            return {"tar":encode(out.getvalue())}
        self.files["book/run"] = "Example"
        self.files["book/" + "é"*60 + ".txt"] = "Notes"
        plain, compressed = bundle("w"), bundle("w:gz")
        first = self.post("preview",plain)
        self.assertTrue(first["converted"])
        self.assertEqual(first["paths"],["book/SKILL.md","other/SKILL.md"])
        details = self.post("details",self.preview(compressed))
        self.assertEqual(details["inactiveFiles"][0]["path"], "run")
        self.assertEqual(details["digest"],self.post("details",self.preview(plain))["digest"])
        self.assertEqual(details["notices"][0]["path"],"LICENSE")
        grant = self.review(compressed)
        self.post("install",dict(grant,licenses=[]),400)
        self.post("install",grant)
        installed = self.current()
        self.assertFalse(installed["enabled"])
        self.assertEqual(self.post("installed",self.selection())["inactiveFiles"],details["inactiveFiles"])
        restored=self.post("details",self.preview({"archive":encode(self.download(self.selection()))}))
        self.assertEqual(restored["inactiveFiles"],details["inactiveFiles"])
        self.files["book/SKILL.md"] += " Add a second question."
        self.post("install",self.review(bundle("w")))
        self.assertEqual(self.current()["versionRef"],installed["versionRef"])
        self.assertEqual(len(self.current()["versions"]),2)

    def test_tar_review_refuses_incomplete_nonregular_or_ambiguous_entries(self):
        for path,kind in [("book/link",tarfile.SYMTYPE),("book/other",tarfile.LNKTYPE),
                          ("book/pipe",tarfile.FIFOTYPE),("Book/file",tarfile.REGTYPE),
                          ("../outside",tarfile.REGTYPE),("book/.env",tarfile.REGTYPE),
                          ("book/skill.md",tarfile.REGTYPE)]:
            out=io.BytesIO()
            with tarfile.open(fileobj=out,mode="w") as archive:
                first=tarfile.TarInfo("book/SKILL.md")
                first.size=4
                archive.addfile(first,io.BytesIO(b"Text"))
                entry=tarfile.TarInfo(path)
                entry.type=kind
                archive.addfile(entry)
            self.post("preview",{"tar":encode(out.getvalue())},400)
        for data in (out.getvalue()[:1024],b"bad",b"\x1f\x8b",out.getvalue()+out.getvalue()):
            self.post("preview",{"tar":encode(data)},400)
        self.assertEqual(self.registry.list(self.owner),[])

    def test_folder_and_unsupported_or_misleading_terms(self):
        for license in ["", "GNU GENERAL PUBLIC LICENSE", "SPDX-License-Identifier: NOASSERTION"]:
            self.files["LICENSE"] = license
            self.assertTrue(self.post("details", self.preview())["blocked"])
        self.files["LICENSE"] = "SPDX-License-Identifier: MIT"
        folder = [dict(name="example/" + path, content=encode(value.encode())) for path, value in self.files.items()]
        for path in ["example/.env", "example/../path", "example/private.pem", "second/notes.txt"]:
            self.post("preview", dict(folder=folder+[dict(name=path, content="")]), 400)
        self.post("install", self.review(dict(folder=folder)))
        self.assertEqual(self.post("installed", self.selection())["source"], "Local folder")
        self.assertFalse(self.selection()["remote"])
        self.assertTrue(self.post("details", self.preview())["blocked"])

    def test_staged_version_preserves_current_and_rejects_stale_review(self):
        self.post("install", self.review())
        previous = self.current()
        self.files["book/notes.txt"] = "new reference"
        data = self.review()
        self.files["book/notes.txt"] = "other reference"
        other = self.review()
        self.assertTrue(self.post("install", data)["staged"])
        self.post("install", other, 409)
        self.assertEqual(previous["versionRef"], self.current()["versionRef"])
        self.assertEqual(len(self.current()["versions"]), 2)

    def test_same_bytes_reinstall_requires_new_review_and_installed_view(self):
        self.post("install", self.review())
        previous = self.current()
        old_handle = self.selection()
        self.files["book/notes.txt"] = "work in progress"
        staged = self.review()
        self.registry.remove(self.owner, previous["skillId"], expected_revision=previous["revision"])
        self.files["book/notes.txt"] = "reference"
        self.post("install", self.review())
        self.assertEqual(self.current()["versionRef"], previous["versionRef"])
        self.assertNotEqual(self.current()["installationId"], previous["installationId"])
        self.post("install", staged, 409)
        self.post("installed", old_handle, 409)
        self.assertEqual(self.current()["versions"], previous["versions"])

    def test_collection_rebuilds_progress_after_expiry_without_carrying_over_decisions(self):
        def progress(body):
            rows = self.post("preview", body)["labels"]
            return {r["path"]: r["registered"] for r in rows if "registered" in r}

        payload = {"archive": encode(packed(self.files))}
        first, competing = self.review(payload), self.review(payload)
        left = self.post("install", dict(first, continueCollection=True))["remaining"]
        before = self.current()
        self.post("install", competing, 409)
        self.assertEqual(self.current(), before)
        with patch("skill_imports.time") as clock:
            clock.monotonic.return_value = float("inf")
            self.post("resume", {"previewRef": left["previewRef"]}, 409)
        self.assertEqual(progress(payload), {"book/SKILL.md": "installed"})
        self.assertEqual(progress({"archive": encode(packed({**self.files, "other/SKILL.md": "Changed"}))}), {})
        fresh = self.post("preview", payload)
        self.post("install", dict(first, token=fresh["token"], selected="other/SKILL.md"), 409)
        self.assertEqual(self.current(), before)
        self.files["book/notes.txt"] = "work in progress"
        changed = {"archive": encode(packed(self.files))}
        self.assertEqual(progress(changed), {})
        self.post("install", self.review(changed))
        self.assertEqual(progress(changed), {"book/SKILL.md": "saved"})
        self.assertEqual(progress(payload), {"book/SKILL.md": "installed"})
        self.assertEqual(self.current()["versionRef"], before["versionRef"])
        self.registry.remove(self.owner, before["skillId"], expected_revision=self.current()["revision"])
        self.assertEqual(progress(changed), {})
        self.assertEqual(progress(payload), {})

    def test_same_bytes_require_the_original_source_and_unacknowledged_writes_do_not_repeat(self):
        from skill_imports import local
        folder = {"folder": [dict(name="example/"+key, content=encode(value.encode()))
                             for key, value in self.files.items()]}
        data, _ = local(folder)
        other = {"archive": encode(data)}
        ticket = self.post("preview", folder)
        selection = dict(token=ticket["token"], selected="example/book/SKILL.md")
        decision = dict(selection, confirmed=True, licenses=["MIT"], continueCollection=True,
                        review=self.post("details", selection)["review"])
        # Discard the successful response. Only the original locator survived.
        self.post("install", decision)
        record = self.current()
        resumed = self.post("resume", {"previewRef": ticket["previewRef"]})
        self.assertEqual(resumed["paths"], ["example/other/SKILL.md"])
        self.assertNotEqual(resumed["token"], ticket["token"])
        self.post("install", decision, 409)
        self.assertTrue(all("registered" not in row for row in self.post("preview", other)["labels"]))
        rows = self.post("preview", folder)["labels"]
        self.assertEqual([r["path"] for r in rows if r.get("registered")], [selection["selected"]])
        self.assertEqual(self.current(), record)

    def test_unavailable_remote_preserves_installed_review_and_export(self):
        self.post("install", self.review({"source": "https://github.com/demo/test"}))
        ref = self.selection()
        previous = self.current()
        def offline(request):
            raise httpx.ConnectError("unavailable", request=request)
        self.app.state.skill_library.import_transport = httpx.MockTransport(offline)
        self.post("preview", {"update": ref}, 502)
        info = self.post("installed", ref)
        response = self.client.post(self.url+"export", json={"package":ref, "review":info["exportReview"]},
                                    headers=self.headers)
        self.assertEqual(response.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            path, = [p for p in archive.namelist() if p.endswith("notes.txt")]
            self.assertEqual(archive.read(path), b"reference")
        self.assertEqual(self.current(), previous)

    def test_active_remote_source_follows_version_without_moving_trust(self):
        self.post("install", self.review({"source": "https://github.com/demo/test"}))
        ref = self.selection()
        first = self.current()["versionRef"]
        base = "/gateway/skill-library/permissions/"
        def sources():
            return self.client.post(base+"review", json=dict(chatId=None), headers=self.headers).json()
        before = sources()
        source, = before["sources"]
        approved = self.client.post(base+"decide", headers=self.headers, json=dict(chatId=None,
            skillId=source["token"], decision="trust-source", review=before["review"]))
        self.assertEqual(approved.status_code, 200)
        self.pin = "3"*40
        self.files["book/notes.txt"] = "another source"
        self.post("install", self.review({"update": ref}))
        self.assertEqual(len(sources()["sources"]), 1)
        row = self.current()
        payload = {key:row[key] for key in ("skillId","installationId","versionRef","revision")}
        result = self.client.post("/gateway/skill-library/packages/compare", headers=self.headers,
                                  json=dict(payload,target=row["versions"][-1]))
        self.assertEqual(result.json()["sources"],dict(current=source["source"],proposed="github.com/demo/test#100.200@"+self.pin))
        def switch(target):
            row = self.current()
            self.registry.manage(self.owner, "personal", row["skillId"],
                installation_id=row["installationId"], expected_revision=row["revision"],
                scope_revision=row["enablementRevision"], action="switch", target=target)
        switch(self.current()["versions"][-1])
        states = {row["source"]: row["trusted"] for row in sources()["sources"]}
        self.assertEqual(states, {source["source"]: True, "github.com/demo/test#100.200@"+self.pin: False})
        self.post("preview", {"update": ref}, 409)
        switch(first)
        self.assertEqual(self.post("installed", self.selection())["source"], source["source"])
        self.assertFalse(self.current()["enabled"])
        self.assertEqual(len(sources()["sources"]), 1)

    def test_preview_locator_requires_live_session_and_does_not_restore_decisions(self):
        payload = {"archive":encode(packed(self.files))}
        ticket = self.post("preview", payload)
        locator = {"previewRef":ticket["previewRef"]}
        self.assertNotEqual(ticket["previewRef"], ticket["token"])
        self.assertEqual(self.post("resume", locator), ticket)
        self.post("resume", dict(locator, confirmed=True), 400)
        origin = self.config.authority_origin
        with TestClient(self.app, base_url=origin) as other:
            token, _ = self.app.state.gateway_sessions.issue(origin, self.owner)
            other.cookies.set(self.config.session_cookie, token)
            csrf = other.get("/gateway/auth/csrf").json()["csrfToken"]
            response = other.post(self.url+"resume",json=locator,headers={"Origin":origin,"X-CSRF-Token":csrf})
            self.assertEqual(response.status_code,409)
        with patch("skill_imports.time") as clock:
            clock.monotonic.return_value = float("inf")
            self.post("resume", locator, 409)
        fresh = self.post("preview", payload)
        self.assertNotEqual(fresh["previewRef"], ticket["previewRef"])
        self.assertEqual(fresh["archiveRef"], ticket["archiveRef"])
        self.assertEqual(fresh["entries"], ticket["entries"])
        self.assertNotIn("review", fresh)
        self.assertFalse(self.calls)
        self.assertEqual(self.registry.list(self.owner), [])

    def test_review_is_session_bound_and_expires(self):
        data = self.review()
        origin = self.config.authority_origin
        with TestClient(self.app, base_url=origin) as other:
            token, _ = self.app.state.gateway_sessions.issue(origin, "synthetic.alternate")
            other.cookies.set(self.config.session_cookie, token)
            csrf = other.get("/gateway/auth/csrf").json()["csrfToken"]
            response = other.post(self.url + "install", json=data,
                                  headers={"Origin": origin, "X-CSRF-Token": csrf})
            self.assertEqual(response.status_code, 409)
        with patch("skill_imports.time") as clock:
            clock.monotonic.return_value = float("inf")
            self.post("install", data, 409)
        self.assertEqual(self.registry.list(self.owner), [])

    def test_static_command_subset_and_mixed_actions(self):
        from skill_guidance import launcher
        path = "commands/contrast.md"
        valid = b"---\ndescription: Check two topics\n---\nCompare $1 with $2. Return to $1."
        result = launcher({path:valid,"commands/explain.md":b"Explain $ARGUMENTS."})
        action, other = result["commands"]
        self.assertEqual((action["name"],action["label"]),("contrast","Check two topics"))
        self.assertEqual([row["name"] for row in action["fields"]],["arg1","arg2"])
        self.assertTrue(all(row["required"] for row in action["fields"]))
        self.assertEqual(other["template"],"Explain $ARGUMENTS.")
        for invalid in [b"",b"Test $2.",b"$ARGUMENTS $1",b"Try $11",b"Use $ENV",b"Text\n\x00more",
                        b"---\nallowed-tools: Read\n---\nTry",b"!command",b"Text @mention",
                        b"Run /command",b"Try <tag>",b"https://example.invalid",b"bad \xff",b"x"*801]:
            self.assertIs(launcher({path:invalid}),False,invalid)
        self.assertIs(launcher({f"commands/a{i}.md":valid for i in range(9)}), False)
        duplicate = b'{"commands":[{"name":"contrast","label":"A","fields":[]}]}'
        self.assertIs(launcher({path:valid,"skill.ui.json":duplicate}), False)
        self.assertIs(launcher({"skill.ui.json":duplicate.replace(b'"fields"',b'"template":"bad","fields"')}), False)

    def test_command_inputs_preserve_legacy_positions_and_support_explicit_arguments(self):
        from skill_guidance import launcher
        def read(text):
            value = launcher({"commands/read.md": text.encode()})
            return value["commands"][0] if value else value
        self.assertEqual(read("Compare $1 with $2")["template"],"Compare $1 with $2")
        for text in ("Compare $0 with $1","Compare $ARGUMENTS[0] with $ARGUMENTS[1]"):
            cmd = read(text)
            self.assertEqual(cmd["originalTemplate"],text)
            self.assertEqual(cmd["template"],"Compare $1 with $2")
        header = "---\ndescription: Check ideas\narguments: [first, second_book]\nargument-hint: '[first] [second]'\n---\n"
        cmd = read(header+"Read $first.\n\nCompare $second_book with $0.")
        self.assertEqual(cmd["template"],"Read $1.\n\nCompare $2 with $1.")
        self.assertEqual(cmd["hint"],"[first] [second]")
        self.assertEqual([f["name"] for f in cmd["fields"]],["first","second_book"])
        self.assertEqual(read(header.replace("[first, second_book]", "first second_book")+"$first $second_book")["template"],"$1 $2")
        for invalid in ("$ARGUMENTS[7]", "$ARGUMENTS[-1]", "$0 $2", "$0 $ARGUMENTS", "$0 $6",
                        header+"$first", header+"$second_book $missing", header+"$first $second_book\n!action",
                        header.replace("description","model")+"$0 $1", "Text\n---\nmore",
                        header.replace("first, second_book","first, first")+"$first",
                        header.replace("second_book","@private")+"$first","line\n"*26):
            self.assertIs(read(invalid),False,invalid)

    def download(self, selection):
        review = self.post("installed",selection)["exportReview"]
        result = self.client.post(self.url+"export", json=dict(package=selection,review=review), headers=self.headers)
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.headers["content-type"],"application/zip")
        self.assertIn("no-store",result.headers["cache-control"])
        self.assertEqual(result.headers["content-disposition"],'attachment; filename="'+selection["skillId"]+'.skill"')
        return result.content

    def pack_selections(self):
        self.files.update({"other/run.py": "# synthetic", "unselected/SKILL.md": "Excluded"})
        self.post("install", self.review())
        ticket = self.post("preview", {"archive":encode(packed(self.files))})
        choice = dict(token=ticket["token"],selected="other/SKILL.md")
        info = self.post("details",choice)
        self.post("install",dict(choice,confirmed=True,licenses=["MIT"],review=info["review"]))
        return self.installed_reviews()

    def installed_reviews(self):
        rows = self.client.get("/gateway/skill-library?dt_workspace=").json()["skills"]
        return [dict(package=origin,review=self.post("installed", origin)["exportReview"])
                for origin in (row["package"]["origin"] for row in rows if row.get("package"))]

    def pack_bytes(self, items):
        response = self.client.post(self.url+"export-pack",headers=self.headers,json={"selections":items})
        self.assertEqual(response.status_code,200,response.content[:160])
        self.assertIn("no-store",response.headers["cache-control"])
        self.assertIn("camus-skills.zip",response.headers["content-disposition"])
        return response.content

    def test_two_independent_installations_share_files_only_and_repack_stably(self):
        from dataclasses import replace
        self.pack_selections()
        self.registry.set_enabled(self.owner,"personal","study-sample",True,expected_revision=0)
        items = self.installed_reviews()
        archive = self.pack_bytes(items)
        self.assertEqual(archive,self.pack_bytes(items[::-1]))
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            expected = {"pack-"+name+"/"+key:key for name,folder in (("study-sample","book"),("other","other"))
                        for key in self.files if key.startswith(folder+"/") or key=="LICENSE"}
            self.assertEqual(set(bundle.namelist()),set(expected))
            for path,key in expected.items():
                self.assertEqual(bundle.read(path),self.files[key].encode())
        recipient = ImportTests()
        self.addCleanup(recipient.doCleanups)
        recipient.setUp()
        recipient.owner = "recipient-002"
        recipient.config = replace(recipient.config,local_subject=recipient.owner,local_username="recipient")
        recipient.app = library.create_app(recipient.config)
        recipient.app.state.skill_library.transport = httpx.MockTransport(recipient.native)
        recipient.app.state.native_context_resolver.transport = httpx.MockTransport(recipient.native)
        origin = recipient.config.authority_origin
        with TestClient(recipient.app,base_url=origin) as recipient.client:
            token,_ = recipient.app.state.gateway_sessions.issue(origin, "synthetic.native.session")
            recipient.client.cookies.set(recipient.config.session_cookie, token)
            recipient.headers = {"Origin":origin,"X-CSRF-Token":recipient.client.get("/gateway/auth/csrf").json()["csrfToken"]}
            recipient.post("export-pack",dict(selections=items),409)
            ticket = recipient.post("preview",dict(archive=encode(archive)))
            self.assertEqual(len(ticket["paths"]),2)
            for index,path in enumerate(ticket["paths"]):
                choice = dict(token=ticket["token"],selected=path)
                info = recipient.post("details",choice)
                self.assertEqual(bool(info.get("inactiveFiles")),info["name"]=="other")
                self.assertEqual(len(info["notices"]),2 if info["name"]=="other" else 1)
                result = recipient.post("install",dict(choice,confirmed=True,licenses=["MIT"],
                                        review=info["review"],**({"continueCollection":True} if index==0 else {})))
                ticket = result.get("remaining")
            self.assertFalse(recipient.current()["enabled"])
            self.assertTrue(self.current()["enabled"])
            self.assertNotEqual(self.current()["installationId"],recipient.current()["installationId"])
            recipient.post("export-pack",dict(selections=items),409)
            self.assertEqual(archive,recipient.pack_bytes(recipient.installed_reviews()))

    def test_independent_edits_can_be_compared_and_staged_in_both_directions(self):
        peer = ImportTests()
        peer.setUp()
        self.addCleanup(peer.doCleanups)
        def edit(site, label):
            site.pack_selections()
            site.files["book/SKILL.md"] += "\n" + label
            site.files["book/commands/explain.md"] = "Discuss " + label
            site.files["book/" + label + ".txt"] = "private content " + label
            site.files["LICENSE"] += "\n" + label
            site.post("install", site.review())
            row = site.current()
            site.registry.manage(site.owner, "personal", row["skillId"],
                installation_id=row["installationId"], expected_revision=row["revision"],
                scope_revision=row["enablementRevision"], action="switch", target=row["versions"][-1])
            return site.pack_bytes(site.installed_reviews())
        left, right = edit(self, "North"), edit(peer, "South")
        for site, local, incoming, label, other in ((self, left, right, "North", "South"),
                                                     (peer, right, left, "South", "North")):
            before = site.current()
            data = site.preview({"archive": encode(incoming)})
            info = site.post("details", data)
            diff = info["comparison"]
            self.assertEqual(diff["current"], before["versionRef"])
            self.assertEqual(diff["files"], dict(added=[other+".txt"], removed=[label+".txt"],
                                                changed=["SKILL.md", "commands/explain.md"]))
            self.assertEqual(diff["notices"], dict(added=[], removed=[], changed=["LICENSE"]))
            self.assertIn(label, diff["instructions"])
            self.assertIn(other, info["instructions"])
            self.assertNotIn("private content", str(diff))
            self.assertTrue(diff["actionsChanged"])
            self.assertIn(label, diff["previousActions"]["commands"][0]["template"])
            self.assertIn(other, diff["incomingActions"]["commands"][0]["template"])
            self.assertEqual(before, site.current())
            install = dict(data, confirmed=True, licenses=["MIT"], review=info["review"])
            self.assertTrue(site.post("install", install)["staged"])
            self.assertEqual(site.current()["versions"], before["versions"] + [diff["incoming"]])
            self.assertEqual(site.current()["versionRef"], before["versionRef"])
            self.assertEqual(local, site.pack_bytes(site.installed_reviews()))
            # Switch only by explicit selection. Neither direction carries
            # activation or grant state, including after a cold registry read.
            def select(target):
                fresh = SkillRegistry(site.config.state_dir / "skills")
                row = fresh.detail(site.owner, "study-sample", workspace="personal")
                return fresh.manage(site.owner, "personal", row["skillId"],
                    installation_id=row["installationId"], expected_revision=row["revision"],
                    scope_revision=row["enablementRevision"], action="switch", target=target)
            old_review = site.installed_reviews()
            proposed = select(diff["incoming"])
            self.assertFalse(proposed["enabled"])
            site.post("export-pack", dict(selections=old_review), 409)
            self.assertEqual(incoming, site.pack_bytes(site.installed_reviews()))
            restored = select(diff["current"])
            self.assertNotEqual(proposed["installationId"], restored["installationId"])
            self.assertFalse(restored["enabled"])
            self.assertEqual(local, site.pack_bytes(site.installed_reviews()))

    def test_pack_comparison_accounts_for_wrapper_and_inactive_files(self):
        archive = self.pack_bytes(self.pack_selections())
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            files = {path: bundle.read(path) for path in bundle.namelist()}
        def details():
            return self.post("details", self.preview({"archive": encode(packed(files))}))
        self.assertTrue(details()["comparison"]["repacked"])
        files["pack-study-sample/book/run.py"] = b"# dormant contents"
        info = details()
        self.assertNotIn("dormant contents", str(info))
        self.assertEqual(info["comparison"]["files"]["added"], ["run.py"])
        self.assertFalse(info["comparison"]["repacked"])
        self.assertFalse(any(info["comparison"]["notices"].values()))
        self.assertNotIn("instructions", info["comparison"])
        self.assertNotIn("comparison", self.post("details", self.preview()))

    def test_pack_changes_compete_per_leaf_and_preserve_unselected_work(self):
        archive = self.pack_bytes(self.pack_selections())
        other = self.registry.detail(self.owner,"other",workspace="personal")
        original = self.current()
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            files = {path:bundle.read(path) for path in bundle.namelist()}
        def review(text):
            files["pack-study-sample/book/notes.txt"] = text
            return self.review({"archive":encode(packed(files))})
        left = review("A different example")
        right = review("Independently edited example")
        self.assertTrue(self.post("install",left)["staged"])
        self.post("install",right,409)
        self.assertEqual(self.current()["versionRef"],original["versionRef"])
        self.assertEqual(self.current()["enabled"],original["enabled"])
        self.assertEqual(len(self.current()["versions"]),2)
        self.assertEqual(self.registry.detail(self.owner,"other",workspace="personal"),other)
        # Reopening an already staged leaf cannot stage the same bytes twice.
        info = self.post("details",self.preview({"archive":encode(packed({
            **files,"pack-study-sample/book/notes.txt":"A different example"}))}))
        self.assertIn("already",info["blocked"])

    def test_confirm_after_export_requires_all_reviewed_versions_in_this_session(self):
        import hashlib
        items = self.pack_selections()
        body = dict(selections=items)
        for route, data in [("export", items[0]), ("export-pack", body)]:
            response = self.client.post(self.url+route, headers=self.headers, json=data)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["X-Camus-Archive-SHA256"], hashlib.sha256(response.content).hexdigest())
        self.assertEqual(self.post("confirm-export", body), {"current": True})
        self.post("confirm-export", dict(selections=items[:1]))
        self.post("confirm-export", dict(selections=[]), 400)
        self.post("confirm-export", dict(selections=items[:1]*2), 400)
        self.post("confirm-export", dict(selections=[dict(items[0],review=items[1]["review"])]), 409)
        origin = self.config.authority_origin
        with TestClient(self.app, base_url=origin) as peer:
            token,_ = self.app.state.gateway_sessions.issue(origin, "synthetic.alternate")
            peer.cookies.set(self.config.session_cookie, token)
            headers = {"Origin":origin,"X-CSRF-Token":peer.get("/gateway/auth/csrf").json()["csrfToken"]}
            self.assertEqual(peer.post(self.url+"confirm-export",json=body,headers=headers).status_code,409)
        self.registry.set_enabled(self.owner,"personal","other",True,expected_revision=0)
        self.post("confirm-export", body, 409)
        self.post("confirm-export", dict(selections=self.installed_reviews()))

    def test_reimport_handles_independent_changes_per_pack_directory(self):
        archive = self.pack_bytes(self.pack_selections())
        initial = self.current()
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            files = {path:bundle.read(path) for path in bundle.namelist()}
        def progress(data):
            ticket = self.post("preview", {"archive":encode(data)})
            return {r["path"].split("/")[0]: r.get("registered") for r in ticket["labels"]}
        both = {"pack-study-sample":"same-files", "pack-other":"same-files"}
        self.assertEqual(progress(archive), both)
        self.assertEqual(progress(packed(dict(reversed(list(files.items()))))), both)
        for change in ({"pack-other/LICENSE":b"new terms"}, {"pack-other/other/run.py":b"edited"},
                       {"pack-other/other/new.txt":b"new"}):
            self.assertEqual(progress(packed({**files,**change})), dict(both, **{"pack-other":None}))
        self.assertEqual(progress(packed({**files, "LICENSE":b"new parent"})), dict.fromkeys(both))
        flagged = io.BytesIO()
        with zipfile.ZipFile(flagged,"w") as bundle:
            for path, data in files.items():
                entry = zipfile.ZipInfo(path)
                entry.create_system = 3
                entry.external_attr = (0o100755 if path.endswith("notes.txt") else 0o100644) << 16
                bundle.writestr(entry,data)
        self.assertEqual(progress(flagged.getvalue()), dict(both, **{"pack-study-sample":None}))
        changed = packed({**files, "pack-study-sample/book/notes.txt":b"new"})
        self.post("install", self.review({"archive":encode(changed)}))
        self.assertEqual(progress(changed), dict(both, **{"pack-study-sample":"saved"}))
        self.assertEqual(progress(packed({**files,"pack-study-sample/book/notes.txt":b"new",
                                         "pack-other/other/run.py":b"changed"})),
                         {"pack-study-sample":"saved-files", "pack-other":None})
        self.assertEqual(self.current()["versionRef"],initial["versionRef"])
        self.assertEqual(self.pack_bytes(self.installed_reviews()),archive)

    def test_incoming_can_compare_to_an_earlier_saved_version_without_switching(self):
        self.post("install", self.review())
        first = self.current()["versionRef"]
        self.files["book/SKILL.md"] += "\nNorth"
        self.files["book/notes.txt"] = "North notes"
        self.files["book/added.txt"] = "North only"
        self.files["book/common.txt"] = "Same addition"
        self.post("install", self.review())
        row = self.current()
        second = row["versions"][-1]
        self.registry.manage(self.owner,"personal",row["skillId"],installation_id=row["installationId"],
                             expected_revision=row["revision"],scope_revision=row["enablementRevision"],
                             action="switch",target=second)
        before = self.current()
        self.files["book/SKILL.md"] = self.files["book/SKILL.md"].replace("North","South")
        del self.files["book/notes.txt"]
        self.files["book/added.txt"] = "South only"
        self.files["book/incoming.txt"] = "New in the incoming copy"
        target = self.preview()
        info = self.post("details",target)
        self.assertEqual(info["compareVersions"], [second,first])
        against = dict(target,against=first,review=info["review"])
        compared = self.post("details",against)
        self.assertEqual(compared["comparison"]["current"],first)
        self.assertEqual(compared["comparison"]["divergent"],["SKILL.md","added.txt","notes.txt"])
        self.assertEqual(compared["comparison"]["files"]["removed"],["notes.txt"])
        self.assertEqual(compared["comparison"]["files"]["added"],["added.txt","common.txt","incoming.txt"])
        self.assertIn("South",compared["instructions"])
        self.assertNotIn("North",compared["comparison"]["instructions"])
        self.assertEqual(self.current(),before)
        self.post("details",dict(against,against="sha256:"+"a"*64),409)
        self.post("details",dict(against,review="stale"),409)
        self.post("install",dict(against,confirmed=True,licenses=["MIT"]),400)
        self.files["book/SKILL.md"] += "\nWest"
        self.post("install",self.review())
        self.post("details",against,409)
        self.assertEqual(self.current()["versionRef"],second)
        self.assertEqual(len(self.current()["versions"]),3)

    def test_pack_refuses_stale_duplicate_or_partial_reviews(self):
        import skill_imports
        items = self.pack_selections()
        for bad in ([],items[:1],items*5,items[:1]*2,{},None):
            self.post("export-pack",dict(selections=bad),400)
        for bad in (items+[{}],items+[None],[items[0],dict(items[1],review=items[0]["review"])]):
            self.post("export-pack",dict(selections=bad),409)
        with patch("skill_imports.MAX_FILES",2):
            self.post("export-pack",dict(selections=items),400)
        pack = skill_imports.portable_pack
        def changed(*args):
            result = pack(*args)
            self.registry.set_enabled(self.owner,"personal","other",True,expected_revision=0)
            return result
        with patch("skill_imports.portable_pack",side_effect=changed):
            self.post("export-pack",dict(selections=items),409)
        self.post("export-pack",dict(selections=items),409)

    def test_portable_export_is_scoped_deterministic_and_preserves_notices(self):
        self.files.update({"book/NOTICE":"Local attribution","book/data.txt":b"\x00\xff","book/scripts/example.py":"# example",
                           "other/personal.txt":"unrelated"})
        self.post("install",self.review())
        selection=self.selection()
        before=self.current()
        data=self.download(selection)
        self.assertEqual(data,self.download(selection))
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            wanted={key for key in self.files if key.startswith("book/") or key=="LICENSE"}
            self.assertEqual(set(archive.namelist()),wanted)
            for name in wanted:
                body=self.files[name]
                self.assertEqual(archive.read(name),body if isinstance(body,bytes) else body.encode())
            self.assertFalse(archive.getinfo("book/scripts/example.py").external_attr >> 16 & 0o111)
        info=self.post("details",self.preview({"archive":encode(data)}))
        self.assertIn("already",info["blocked"])
        self.assertEqual(info["inactiveFiles"][0]["path"],"scripts/example.py")
        self.assertEqual(self.current(),before)
        body=dict(package=selection,review=self.post("installed",selection)["exportReview"])
        for change in (dict(versionRef="sha256:"+"0"*64),dict(installationId="unrelated"),dict(extra="other")):
            self.post("export",dict(body,package=dict(selection,**change)),409)
        self.assertNotEqual(self.client.post(self.url+"export",json=body).status_code,200)
        origin=self.config.authority_origin
        with TestClient(self.app, base_url=origin) as other:
            token,_=self.app.state.gateway_sessions.issue(origin,"synthetic.alternate")
            other.cookies.set(self.config.session_cookie,token)
            csrf=other.get("/gateway/auth/csrf").json()["csrfToken"]
            headers={"Origin":origin,"X-CSRF-Token":csrf}
            self.assertEqual(other.post(self.url+"export",json=body,headers=headers).status_code,409)
            fresh=other.post(self.url+"installed",json=selection,headers=headers).json()["exportReview"]
            self.assertNotEqual(fresh,body["review"])
            self.assertEqual(other.post(self.url+"export",json=dict(body,review=fresh),headers=headers).content,data)
        with patch.object(SkillRegistry,"verified_package",side_effect=ValueError("changed")):
            self.post("export",body,400)

    def test_nameless_root_keeps_identity_and_remote_approval_never_travels(self):
        self.files={"SKILL.md":"Study carefully","LICENSE":"SPDX-License-Identifier: MIT"}
        for source in [{"archive":encode(packed(self.files))},{"source":"https://github.com/demo/test"}]:
            ticket=self.post("preview",source)
            item=dict(token=ticket["token"],selected=ticket["paths"][0])
            info=self.post("details",item)
            self.post("install",dict(item,confirmed=True,licenses=["MIT"],review=info["review"]))
            row=self.registry.detail(self.owner,info["name"],workspace="personal")
            selection=dict(skillId=info["name"],versionRef=row["versionRef"],
                           installationId=row["installationId"],remote="source" in source)
            exported=self.download(selection)
            local=self.post("preview",dict(archive=encode(exported)))
            self.assertEqual(local["source"],"Local ZIP")
            review=self.post("details",dict(token=local["token"],selected=local["paths"][0]))
            self.assertEqual(review["name"],info["name"])
            self.assertEqual(review["instructions"],"Study carefully")
            self.assertIn("different source" if "source" in source else "already",review["blocked"])

    def test_export_rechecks_the_revision_after_compression(self):
        import skill_imports
        self.post("install",self.review())
        selected = self.selection()
        request = dict(package=selected,review=self.post("installed",selected)["exportReview"])
        actual = skill_imports.portable
        def change_during_export(registry, session, selection):
            packed_bytes, before = actual(registry, session, selection)
            registry.set_enabled(session[0],"personal",before["skillId"],True,
                                 expected_revision=before["enablementRevision"])
            return packed_bytes, before
        with patch("skill_imports.portable",side_effect=change_during_export):
            self.post("export",request,409)
        self.assertTrue(self.current()["enabled"])
        self.assertEqual(self.current()["versionRef"],selected["versionRef"])

    def test_collection_continuation_is_scoped_single_use_and_keeps_reviews_independent(self):
        self.files.update({"SKILL.md":"Collection", "source/SKILL.md":"Study",
                           "source/reader/SKILL.md":"Read", "source/NOTICE":"Reader notice"})
        preview = self.post("preview", {"archive":encode(packed(self.files))})
        self.assertEqual([x["path"] for x in preview["labels"] if x["collection"]], ["SKILL.md","source/SKILL.md"])
        self.post("details",dict(token=preview["token"],selected="SKILL.md"),400)
        item=dict(token=preview["token"], selected="book/SKILL.md")
        first=self.post("details",item)
        decision=dict(item,review=first["review"],licenses=["MIT"],confirmed=True,continueCollection=True)
        self.post("install",dict(decision,continueCollection=1),400)
        left=self.post("install",decision)["remaining"]
        self.assertEqual(self.post("resume",{"previewRef":preview["previewRef"]}),left)
        self.assertEqual([row["path"] for row in left["labels"]],left["paths"])
        self.assertNotEqual(left["token"],item["token"])
        self.assertEqual(left["paths"],["other/SKILL.md","source/reader/SKILL.md"])
        self.post("install",decision,409)
        self.post("details",dict(item, token=left["token"]),400)
        next_item=dict(token=left["token"],selected="source/reader/SKILL.md")
        second=self.post("details",next_item)
        self.assertEqual([n["path"] for n in second["notices"]],["LICENSE","source/NOTICE"])
        self.assertEqual(second["files"],["SKILL.md"])
        self.post("install",dict(decision,**next_item),409)
        self.post("install",dict(next_item,licenses=[],confirmed=True,review=second["review"]),400)
        last=self.post("install",dict(decision,**next_item,review=second["review"]))["remaining"]
        self.assertEqual(last["paths"],["other/SKILL.md"])
        self.assertFalse(self.current()["enabled"])
        self.assertFalse(self.registry.detail(self.owner,"reader",workspace="personal")["enabled"])
        with patch("skill_imports.time") as clock:
            clock.monotonic.return_value=float("inf")
            self.post("details",dict(token=last["token"],selected=last["paths"][0]),409)

    def test_continued_collection_retains_pin_and_cannot_reuse_withdrawn_approval(self):
        from skill_permissions import SkillPermissions
        policy=SkillPermissions(self.config.state_dir / "skill-permissions")
        label="github.com/demo/test#100.200@" + self.pin
        policy.set_trusted_source(self.owner, "personal", label, True)
        pin,=self.post("pins",{})
        first=self.review({"pin":pin["token"]})
        second=self.post("install",dict(first,continueCollection=True))["remaining"]
        request=dict(token=second["token"],selected=second["paths"][0])
        self.assertIn("Other",self.post("details",request)["instructions"])
        bookmark = {"previewRef":second["previewRef"]}
        reads = list(self.calls)
        self.assertEqual(self.post("resume",bookmark),second)
        policy.set_trusted_source(self.owner,"personal",label,False)
        self.post("resume",bookmark,409)
        policy.set_trusted_source(self.owner,"personal",label,True)
        self.post("resume",bookmark,409)
        self.assertEqual(self.calls, reads)
        self.post("details",request,409)
        self.assertFalse(self.current()["enabled"])

    def test_command_groups_keep_leaf_names_separate_and_reject_ambiguous_mappings(self):
        from skill_guidance import launcher, instruction_file
        files = {"commands/lesson/a/review.md":b"Review $1", "commands/book/review.md":b"Read $1",
                 "commands/check_notes.md":b"Check $ARGUMENTS"}
        self.assertTrue(all(map(instruction_file,files)))
        self.assertEqual([item["name"] for item in launcher(files)["commands"]],
                         ["book:review","check_notes","lesson:a:review"])
        for path in ["commands/a/b/c/d.md","commands/.hidden/a.md","commands//test.md","commands/x:y.md"]:
            self.assertFalse(instruction_file(path))
        files["skill.ui.json"]=b'{"commands":[{"name":"book:review","label":"A","fields":[]}]}'
        self.assertIs(launcher(files),False)

    def test_command_package_requires_an_explicit_grant_and_current_approval(self):
        self.files["book/commands/contrast.md"] = "Compare $1 to $2."
        self.check_active_decision()

    def test_launcher_is_a_data_only_reviewed_form(self):
        import json
        from skill_guidance import launcher
        sample=json.loads('{"commands":[{"name":"review","label":"Review chapter","fields":[{"name":"chapter","label":"Chapter","type":"number","required":true},{"name":"focus","label":"Focus","type":"choice","options":["Practice","Review"]}]}]}')
        payload=lambda value: {"skill.ui.json":json.dumps(value).encode()}
        self.assertEqual(launcher(payload(sample)),sample)
        self.assertIsNone(launcher({}))
        for raw in [b"{}",b"{",b'{"commands":[],"commands":[]}',b"a"*8193]:
            self.assertIs(launcher({"skill.ui.json":raw}),False)
        cmd=sample["commands"][0]
        for extra in [dict(url="external"),dict(script="exec"),dict(name="bad name"), dict(label="@other"),
                      dict(fields=[{"name":"bad","type":"password","label":"Test"}]),
                      dict(fields=cmd["fields"]*2)]:
            self.assertIs(launcher(payload({"commands":[dict(cmd,**extra)]})),False)

    def test_reference_packages_and_richer_manifests_remain_contained(self):
        from skill_guidance import parse, reviewed
        self.post("install", self.review())
        self.assertIsNone(reviewed(self.registry, self.owner, self.current()))
        for body in [b"---\nallowed-tools: all\n---\nText", b"---\nname: duplicate\nname: other\n---\nBody",
                     b"x" * 16001, b"\0", b"---\ntitle: Empty\n---\n"]:
            self.assertIsNone(parse({"SKILL.md": body}))

    def test_discovery_and_worker_reads_are_bound_to_one_active_decision(self):
        self.check_active_decision()

    @patch.dict("os.environ", {"CAMUS_CLASSROOM_SKILLS_KEY": "z"*48})
    def check_active_decision(self):
        del self.files["book/notes.txt"]
        self.post("install", self.review())
        name = "study-sample"
        base = "/gateway/skill-library/"
        def decide(action, skill=name):
            response = self.client.post(base+"permissions/review", headers=self.headers, json={"chatId": None})
            body = dict(chatId=None, skillId=skill, review=response.json()["review"], decision=action)
            result = self.client.post(base+"permissions/decide", headers=self.headers, json=body)
            self.assertEqual(result.status_code, 200, result.text)

        def options(engine):
            result = self.client.get(base+"guidance/"+engine)
            self.assertIn("no-store", result.headers["cache-control"])
            self.assertEqual(result.status_code, 200, result.text)
            self.assertNotIn("Use an example.", result.text)
            return result.json()

        self.registry.set_enabled(self.owner, "personal", name, True, expected_revision=0)
        self.assertEqual(options("tutor"), [])  # legacy multi-user setup
        from dataclasses import replace
        self.config = replace(self.config, local_workspace=True)
        self.app = library.create_app(self.config)
        self.app.state.skill_library.transport = httpx.MockTransport(self.native)
        self.app.state.native_context_resolver.transport = httpx.MockTransport(self.native)
        self.client = TestClient(self.app, base_url=self.config.authority_origin)
        self.addCleanup(self.client.close)
        token, _ = self.app.state.gateway_sessions.issue(self.config.authority_origin, "synthetic.native.session")
        self.client.cookies.set(self.config.session_cookie, token)
        self.headers["X-CSRF-Token"] = self.client.get("/gateway/auth/csrf").json()["csrfToken"]
        decide("trust-all", None)
        self.assertEqual(options("tutor"), [])
        decide("always-allow")
        self.check_guidance_decision(options, decide, base)

    def check_guidance_decision(self, options, decide, base):
        tutor, = options("tutor")
        self.assertEqual([tutor], options("classroom"))
        with patch.dict("os.environ", {"CAMUS_CLASSROOM_SKILLS_KEY": ""}):
            self.assertEqual(options("classroom"), [])
        self.assertEqual(tutor["title"], "study-sample")
        if "book/commands/contrast.md" in self.files:
            inventory = self.client.get(base[:-1]+"?dt_workspace=").json()
            row = next(item for item in inventory["skills"] if item["id"]=="installed:study-sample")
            action, = row["package"]["guidance"]["launcher"]["commands"]
            self.assertEqual(action["template"],"Compare $1 to $2.")
            self.assertNotIn("launcher", tutor)
            for engine in ("tutor", "classroom"):
                self.assertEqual(options(engine+"/actions"), [{**tutor, "launcher": {"commands":[action]}}])
        def destinations():
            inventory = self.client.get(base[:-1]+"?dt_workspace=").json()
            return next(row["availability"] for row in inventory["skills"] if row["id"]=="installed:study-sample")

        self.assertEqual(destinations(), {"tutor": "available", "classroom": "available"})
        def issues():
            inventory = self.client.get(base[:-1]+"?dt_workspace=").json()
            return next(row.get("destinationIssues", {}) for row in inventory["skills"]
                        if row["id"] == "installed:study-sample")

        self.assertEqual(issues(), {})
        with patch.dict("os.environ", {"CAMUS_CLASSROOM_SKILLS_KEY": ""}):
            self.assertEqual(issues(), {"classroom": "unconfigured"})
        self.fail = "classroom"
        self.assertEqual(issues(), {"classroom": "unavailable"})
        self.assertEqual(options("classroom"), [])
        self.assertEqual(destinations(), {"tutor": "available"})
        self.fail = None
        self.allow = []
        self.assertEqual(options("tutor"), [])
        self.assertEqual(destinations(), {"classroom": "available"})
        self.assertEqual(issues(), {"tutor": "restricted"})
        self.allow = None
        self.classroom.append(dict(id="local", name=tutor["id"], source="user"))
        self.assertEqual(options("classroom"), [])
        self.assertEqual(destinations(), {"tutor": "available"})
        self.assertEqual(issues(), {"classroom": "name-conflict"})
        self.classroom.pop()
        from skill_guidance import available
        with patch("skill_guidance.available", side_effect=[[tutor], []]):
            self.assertEqual(options("tutor/actions"), [])

        def read(engine, key, owner, status, row=tutor):
            result = self.client.post("/internal/skills/instructions/"+engine,
                headers={"X-Camus-Reader": key}, json={"ids": [row["id"]], "owner": owner})
            self.assertEqual(result.status_code, status, result.text)
            if status == 200:
                self.assertEqual(result.json(), [dict(row, body="Use an example.")])
        for engine, key, owner in (("tutor", self.config.internal_secret, self.config.local_username),
                                   ("classroom", "z"*48, "user:"+self.owner)):
            read(engine, "x"*48, owner, 404)
            read(engine, key, "another", 409)
            read(engine, key, owner, 200)
            pick = dict(engine=engine, id=tutor["id"], layer="package", workspace="", confirm=None)
            result = self.client.post(base+"select", json=pick, headers=self.headers)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["versionRef"], tutor["versionRef"])
            self.assertNotIn("Use an example.", result.text)
            self.assertNotEqual(self.client.post(base+"select", headers=self.headers,
                                json=dict(pick, workspace="course")).status_code, 200)
        decide("revoke")
        self.assertEqual(options("tutor"), [])
        decide("always-allow")
        renewed, = options("classroom")
        self.assertNotEqual(renewed["id"], tutor["id"])
        read("classroom", key, owner, 409)
        read("classroom", key, owner, 200, renewed)
        for enabled, revision in [(False, 1), (True, 2)]:
            self.registry.set_enabled(self.owner, "personal", "study-sample", enabled, expected_revision=revision)
            self.assertEqual(options("tutor"), [])
            read("classroom", key, owner, 409, renewed)

        def activate():
            row = self.current()
            name = row["skillId"]
            if not row["enabled"]:
                self.registry.set_enabled(self.owner, "personal", name, True,
                                          expected_revision=row["enablementRevision"])
            self.assertEqual(options("tutor"), [])
            decide("always-allow")
            return options("tutor")[0]

        def switch(target):
            row = self.current()
            self.registry.manage(self.owner, "personal", row["skillId"], installation_id=row["installationId"],
                                 expected_revision=row["revision"], scope_revision=row["enablementRevision"],
                                 action="switch", target=target)

        live = activate()
        first = self.current()["versionRef"]
        original = self.files["book/SKILL.md"]
        self.files["book/SKILL.md"] += "\nUse a second example."
        self.post("install", self.review())
        self.assertEqual(options("tutor"), [live])  # staging leaves the selected job alone
        switch(self.current()["versions"][-1])
        new = activate()
        read("classroom", key, owner, 409, live)
        switch(first)
        rollback = activate()
        read("classroom", key, owner, 409, new)
        read("classroom", key, owner, 409, live)
        read("classroom", key, owner, 200, rollback)
        self.registry.remove(self.owner, "study-sample", expected_revision=self.current()["revision"])
        self.assertEqual(options("classroom"), [])
        self.files["book/SKILL.md"] = original
        self.post("install", self.review())
        restored = activate()
        self.assertEqual(self.current()["versionRef"], first)
        read("classroom", key, owner, 409, rollback)
        read("classroom", key, owner, 200, restored)

    def test_trusted_commit_review_rechecks_approval_and_never_uses_default_branch(self):
        from skill_permissions import SkillPermissions
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        label = "github.com/demo/test#100.200@" + self.pin
        def trust(value):
            policy.set_trusted_source(self.owner, "personal", label, value)
        policy.set_trust_all(self.owner, "personal", True)
        policy.set_trusted_source(self.owner, "personal", "github.com/demo/test@"+self.pin, True)
        self.assertEqual(self.post("pins", {}), [])
        trust(True)
        pin, = self.post("pins", {})
        self.assertEqual((pin["repo"],pin["identity"],pin["commit"]), ("demo/test","100.200",self.pin))
        self.post("preview", {"pin":label}, 409)
        self.post("preview", {"pin":pin["token"], "source":"https://github.com/demo/test"}, 400)
        self.assertFalse(self.calls)
        selected = {"pin":pin["token"]}
        ticket = self.preview(selected)
        self.assertIn("https://api.github.com/repos/demo/test/commits/"+self.pin, self.calls)
        self.assertFalse(any(url.endswith("/main") for url in self.calls))
        install = self.review(selected)
        trust(False)
        self.post("details",ticket,409)
        trust(True)
        self.post("install",install,409)
        self.post("preview",selected,409)
        self.assertEqual(self.registry.list(self.owner),[])
        fresh, = self.post("pins", {})
        self.assertNotEqual(fresh["token"],pin["token"])
        self.post("install",self.review({"pin":fresh["token"]}))
        self.assertFalse(self.current()["enabled"])
        self.assertEqual(self.post("installed",self.selection())["source"],label)

    def test_trusted_versions_are_relisted_for_each_open_session(self):
        from skill_permissions import SkillPermissions
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        label = "github.com/demo/test#100.200@" + self.pin
        policy.set_trusted_source(self.owner, "personal", label, True)
        first, = self.post("pins", {})
        with TestClient(self.app, base_url=self.config.authority_origin) as second:
            token, _ = self.app.state.gateway_sessions.issue(self.config.authority_origin, "synthetic.native.session")
            second.cookies.set(self.config.session_cookie, token)
            headers = dict(self.headers)
            headers["X-CSRF-Token"] = second.get("/gateway/auth/csrf").json()["csrfToken"]
            response = second.post(self.url+"pins", headers=headers, json={})
            self.assertIn("no-store", response.headers["cache-control"])
            current, = response.json()
            self.assertEqual(current["commit"], first["commit"])
            self.assertNotEqual(current["token"], first["token"])
            def review(pin):
                return second.post(self.url+"preview", headers=headers, json={"pin":pin["token"]})
            self.assertEqual(review(first).status_code, 409)
            self.post("preview", {"pin":current["token"]}, 409)
            self.assertFalse(self.calls)
            self.assertEqual(review(current).status_code, 200)
            policy.set_trusted_source(self.owner, "personal", label, False)
            self.assertEqual(review(current).status_code, 409)
            self.assertEqual(self.post("pins", {}), [])

    def test_trusted_commit_stops_on_transfer_drift_and_withdrawal_during_fetch(self):
        from skill_permissions import SkillPermissions
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        label = "github.com/demo/test#100.200@" + self.pin
        policy.set_trusted_source(self.owner,"personal",label,True)
        pin, = self.post("pins", {})
        selected = {"pin":pin["token"]}
        self.publisher += 1
        self.post("preview",selected,409)
        self.publisher -= 1
        self.pin="2"*40
        self.post("preview",selected,409)
        self.pin="1"*40
        def revoke(request):
            if request.url.host == "codeload.github.com":
                policy.set_trusted_source(self.owner,"personal",label,False)
            return self.remote(request)
        self.app.state.skill_library.import_transport = httpx.MockTransport(revoke)
        self.post("preview",selected,409)
        self.assertEqual(self.registry.list(self.owner),[])

    def switch_reviewed(self, target):
        row = self.current()
        self.registry.manage(self.owner, "personal", row["skillId"],
            installation_id=row["installationId"], expected_revision=row["revision"],
            scope_revision=row["enablementRevision"], action="switch", target=target)

    def test_repository_counts_and_exact_or_equivalent_version_labels(self):
        def directory(request):
            if request.url.path != "/search/repositories":
                return self.remote(request)
            item = dict(full_name="Demo/Test", owner={"id": self.publisher}, id=200, private=False)
            return httpx.Response(200, json=dict(incomplete_results=False, items=[item]))

        def result():
            return self.post("search", {"query": "study"})["results"][0]

        def label():
            ticket = self.post("preview", source)
            return next(row.get("registered") for row in ticket["labels"] if row["path"].endswith("/book/SKILL.md"))

        self.app.state.skill_library.import_transport = httpx.MockTransport(directory)
        source = {"source": "https://github.com/demo/test"}
        self.assertNotIn("installed", result())
        self.post("install", self.review(source))
        self.assertEqual(label(), "installed")
        self.assertEqual(result()["staged"], 0)
        self.pin = "2"*40
        self.files["other/NOTICE"] = "Unrelated"
        self.assertEqual(label(), "matches-installed")
        self.files["LICENSE"] += "\nAdditional notice"
        self.assertIsNone(label())
        info = self.post("details", self.preview(source))
        self.assertEqual(info["comparison"]["notices"]["changed"], ["LICENSE"])
        self.files["book/notes.txt"] = "changed"
        self.post("install", self.review({"update": self.selection()}))
        self.assertEqual(label(), "staged")
        found = result()
        self.assertEqual((found["installed"], found["staged"]), (1, 1))
        self.pin = "3"*40
        self.assertEqual(label(), "matches-staged")
        self.switch_reviewed(self.current()["versions"][-1])
        self.assertEqual(result()["staged"], 0)
        self.files["LICENSE"] = "SPDX-License-Identifier: MIT"
        self.files["book/notes.txt"] = "reference"
        self.assertEqual(label(), "matches-saved")
        self.pin = "1"*40
        self.assertEqual(label(), "saved")
        self.publisher += 1
        found = result()
        self.assertTrue(found["publisherChanged"])
        self.assertNotIn("installed", found)
        self.assertIsNone(label())
        self.assertIn("different source", self.post("details", self.preview(source))["blocked"])

    def test_renamed_folder_review_stage_switch_and_rollback(self):
        self.post("install", self.review({"source":"https://github.com/demo/test"}))
        first = self.current()["versionRef"]
        original = self.files.pop("book/SKILL.md")
        self.files["guides/new/SKILL.md"] = original + "\nRevision"
        self.files["guides/new/notes.txt"] = self.files.pop("book/notes.txt")
        self.pin = "2"*40
        change = dict(previous="book/SKILL.md", incoming="guides/new/SKILL.md")
        def preview(body):
            ticket = self.post("preview", body)
            path, = ticket["paths"]
            self.assertTrue(path.endswith("/guides/new/SKILL.md"))
            args = dict(token=ticket["token"], selected=path)
            return args, self.post("details", args)
        request = {"update":self.selection()}
        args, info = preview(request)
        self.assertEqual(info["folderChange"], change)
        self.assertTrue(info["publisherVerified"])
        self.assertFalse(any(info["comparison"]["notices"].values()))
        self.assertEqual(info["comparison"]["files"]["changed"], ["SKILL.md"])
        second, other = preview(request)
        self.post("install", dict(args, confirmed=True, licenses=["MIT"], review=info["review"]))
        self.post("install", dict(second, confirmed=True, licenses=["MIT"], review=other["review"]), 409)
        _, duplicate = preview({"source":"https://skills.sh/demo/test/study-sample"})
        self.assertEqual(duplicate["registered"], "staged")
        self.assertIn("already", duplicate["blocked"])
        row = self.current()
        self.assertEqual(row["versionRef"], first)
        listing = self.client.get("/gateway/skill-library?dt_workspace=").json()
        staged, = next(r["package"]["versions"] for r in listing["skills"] if r.get("package"))
        self.assertEqual(staged["folderChange"], change)
        self.assertFalse(staged["noticesChanged"])
        self.switch_reviewed(row["versions"][-1])
        self.assertEqual(preview({"update":self.selection()})[1]["registered"], "installed")
        self.switch_reviewed(first)
        self.assertEqual(self.registry.read(self.owner, "study-sample"), original.encode())
        self.assertEqual(self.current()["versions"], row["versions"])

    def test_ambiguous_moved_names_and_still_present_original_are_not_updates(self):
        self.post("install", self.review({"source":"https://github.com/demo/test"}))
        before = self.current()
        self.pin = "2"*40
        original = self.files["book/SKILL.md"]
        self.files["new/SKILL.md"] = original
        def blocked():
            ticket = self.post("preview", {"source":"https://github.com/demo/test/tree/"+self.pin+"/new"})
            info = self.post("details", dict(token=ticket["token"], selected=ticket["paths"][0]))
            self.assertIn("unique folder move", info["blocked"])
            self.assertNotIn("publisherVerified", info)
        blocked()
        del self.files["book/SKILL.md"]
        self.files["another/SKILL.md"] = original.replace("study-sample","Study-Sample")
        self.post("preview", {"update":self.selection()}, 409)
        blocked()
        del self.files["another/SKILL.md"]
        self.files["new/SKILL.md"] = original.replace("name:", "name: duplicate\nname:")
        self.post("preview", {"update":self.selection()}, 409)
        self.files["new/SKILL.md"] = original
        self.files["new/child/SKILL.md"] = "nested"
        self.post("preview", {"update":self.selection()}, 409)
        self.assertEqual(self.current(), before)

    def test_publisher_or_repository_change_at_confirmation_revokes_preview(self):
        source = {"source":"https://github.com/demo/test"}
        for field in ("owner", "id", "disabled"):
            self.app.state.skill_library.import_transport = httpx.MockTransport(self.remote)
            save = self.review(source)
            def transfer(request):
                info = self.remote(request).json()
                info[field] = {"owner":{"id":101}, "id":201, "disabled":True}[field]
                return httpx.Response(200, json=info)
            self.app.state.skill_library.import_transport = httpx.MockTransport(transfer)
            self.post("install", save, 409)
            self.app.state.skill_library.import_transport = httpx.MockTransport(self.remote)
            self.post("install", save, 409)
            self.assertFalse(self.registry.list(self.owner))
        save = self.review(source)
        self.bad = "redirect"
        self.post("install", save, 502)
        self.assertFalse(self.registry.list(self.owner))
        count = len(self.calls)
        self.post("install", self.review())
        self.assertEqual(len(self.calls), count)

    def test_change_during_final_publisher_check_invalidates_pending_update(self):
        self.post("install", self.review({"source":"https://github.com/demo/test"}))
        self.pin = "2"*40
        self.files["book/notes.txt"] = "second"
        save = self.review({"update":self.selection()})
        before = self.current()
        def edit(request):
            self.registry.set_enabled(self.owner, "personal", "study-sample", True,
                                      expected_revision=before["enablementRevision"])
            return self.remote(request)
        self.app.state.skill_library.import_transport = httpx.MockTransport(edit)
        self.post("install", save, 409)
        self.assertTrue(self.current()["enabled"])
        self.assertEqual(self.current()["versions"], before["versions"])

    def test_active_pin_alone_cannot_replace_the_first_publisher_receipt(self):
        source = {"source":"https://github.com/demo/test"}
        self.post("install", self.review(source))
        self.pin = "2"*40
        self.files["book/notes.txt"] = "second"
        self.post("install", self.review({"update":self.selection()}))
        first, second = self.current()["versions"]
        self.switch_reviewed(second)
        selection = self.selection()
        meta = SkillRegistry._version_metadata
        def different_initial(registry, owner, name, ref):
            record = meta(registry, owner, name, ref)
            if ref == first:
                review = record["review"]
                review["decisionRef"] = review["decisionRef"].replace("100.200", "101.200")
            return record
        with patch.object(SkillRegistry, "_version_metadata", different_initial):
            count = len(self.calls)
            self.post("preview", {"update":selection}, 409)
            self.assertEqual(len(self.calls), count)
            self.assertIn("different source", self.post("details", self.preview(source))["blocked"])
        self.assertEqual(self.current()["versionRef"], second)

    def test_two_remote_moves_remain_comparable_and_reversible_offline_after_restart(self):
        from skill_permissions import SkillPermissions
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        source = {"source":"https://github.com/demo/test"}
        self.post("install", self.review(source))
        request = {"update": self.selection()}
        version = self.files.pop("book/SKILL.md")
        self.files.pop("book/notes.txt")
        for index, folder in enumerate(("math", "algebra"), 2):
            self.pin = str(index)*40
            self.files[folder+"/SKILL.md"] = version + "\n" + folder
            ticket = self.post("preview", request)
            target = dict(token=ticket["token"], selected=ticket["paths"][0])
            review = self.post("details", target)
            self.assertEqual(review["folderChange"]["incoming"], folder+"/SKILL.md")
            self.post("install", dict(target, confirmed=True, licenses=["MIT"], review=review["review"]))
            del self.files[folder+"/SKILL.md"]
        row = self.current()
        original, a, b = row["versions"]
        pin = "github.com/demo/test#100.200@" + self.pin
        policy.set_trusted_source(self.owner, "personal", pin, True)
        policy.set_trusted_source(self.owner, "personal", pin, False)
        # A second gateway can inspect retained versions without a directory
        # request, an import ticket or a fresh grant from the other session.
        def offline(request):
            raise AssertionError("An offline version operation contacted the directory")
        app = library.create_app(self.config)
        app.state.skill_library.import_transport = httpx.MockTransport(offline)
        app.state.skill_library.transport = httpx.MockTransport(self.native)
        app.state.native_context_resolver.transport = httpx.MockTransport(self.native)
        base = "/gateway/skill-library/packages/"
        origin = self.config.authority_origin
        with TestClient(app, base_url=origin) as peer:
            session, _ = app.state.gateway_sessions.issue(origin, "synthetic.native.session")
            peer.cookies.set(self.config.session_cookie, session)
            headers = dict(self.headers)
            headers["X-CSRF-Token"] = peer.get("/gateway/auth/csrf").json()["csrfToken"]
            payload = {key:row[key] for key in ("skillId","installationId","versionRef","revision")}
            diff = peer.post(base+"compare", headers=headers, json=dict(payload,against=a,target=b))
            self.assertEqual(diff.status_code, 200)
            self.assertEqual(diff.json()["comparison"]["folderChange"],
                             dict(previous="math/SKILL.md",incoming="algebra/SKILL.md"))
            self.assertFalse(diff.json()["comparison"]["noticesChanged"])
            earlier = self.switch_review(a)
            def switch(client, csrf, snapshot, target):
                token = earlier if client is self.client else self.switch_review(target, client)
                return client.post(base+"manage", headers=csrf, json=dict(action="switch", target=target, switchReview=token,
                    skillId=snapshot["skillId"], installationId=snapshot["installationId"],
                    revision=snapshot["revision"], scopeRevision=snapshot["enablementRevision"]))
            self.assertEqual(switch(peer, headers, row, b).status_code, 200)
            self.assertEqual(switch(self.client, self.headers, row, a).status_code, 409)
            self.assertEqual(self.current()["versionRef"], b)
            self.assertFalse(self.current()["enabled"])
            self.assertEqual(peer.post(self.url+"pins", headers=headers, json={}).json(), [])
            refreshed = self.current()
            self.assertNotEqual(refreshed["installationId"], row["installationId"])
            old_id = dict(refreshed, installationId=row["installationId"])
            self.assertEqual(switch(peer, headers, old_id, original).status_code, 409)
            self.assertEqual(switch(peer, headers, refreshed, original).status_code, 200)
        self.assertEqual(self.current()["versions"], [original,a,b])
        self.assertEqual(self.registry.read(self.owner, "study-sample"), version.encode())
        self.assertFalse(self.current()["enabled"])

    def test_revocation_during_final_publisher_read_rejects_even_reapproved_pin(self):
        from skill_permissions import SkillPermissions
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        source = "github.com/demo/test#100.200@" + self.pin
        policy.set_trusted_source(self.owner, "personal", source, True)
        pin, = self.post("pins", {})
        pending = self.review({"pin":pin["token"]})
        def revoke(request):
            policy.set_trusted_source(self.owner, "personal", source, False)
            policy.set_trusted_source(self.owner, "personal", source, True)
            return self.remote(request)
        self.app.state.skill_library.import_transport = httpx.MockTransport(revoke)
        self.post("install", pending, 409)
        self.assertFalse(self.registry.list(self.owner))
        fresh, = self.post("pins", {})
        self.assertNotEqual(fresh["token"], pin["token"])

    def stage_remote(self):
        self.post("install", self.review({"source":"https://github.com/demo/test"}))
        self.pin = "2"*40
        self.files["book/SKILL.md"] += "\nUse a second example."
        self.post("install", self.review({"update":self.selection()}))
        row = self.current()
        target = row["versions"][-1]
        return dict(action="switch", skillId=row["skillId"], installationId=row["installationId"],
                    revision=row["revision"], scopeRevision=row["enablementRevision"],
                    target=target, switchReview=self.switch_review(target))

    def test_simultaneous_remote_confirmations_preserve_losing_candidate_for_new_review(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        self.post("install", self.review({"source":"https://github.com/demo/test"}))
        original = self.current()
        request = {"update":self.selection()}
        self.pin = "2"*40
        self.files["book/notes.txt"] = "First edit"
        first = self.review(request)
        origin = self.config.authority_origin
        self.pin = "3"*40
        self.files["book/notes.txt"] = "Second edit"
        with TestClient(self.app, base_url=origin) as peer:
            session, _ = self.app.state.gateway_sessions.issue(origin, "synthetic.native.session")
            peer.cookies.set(self.config.session_cookie, session)
            headers = dict(self.headers)
            headers["X-CSRF-Token"] = peer.get("/gateway/auth/csrf").json()["csrfToken"]
            def other(path, data):
                return peer.post(self.url+path, headers=headers, json=data)
            preview = other("preview", request).json()
            choice = dict(token=preview["token"], selected=preview["paths"][0])
            info = other("details", choice).json()
            second = dict(choice, confirmed=True, licenses=["MIT"], review=info["review"])
            # Both HTTP requests reach the publisher together. A local policy or
            # registry lock held during either network call would deadlock here.
            barrier = Barrier(2, timeout=10)
            def same_publisher(req):
                barrier.wait()
                return self.remote(req)
            self.app.state.skill_library.import_transport = httpx.MockTransport(same_publisher)
            with ThreadPoolExecutor(max_workers=2) as pool:
                a = pool.submit(self.client.post, self.url+"install", headers=self.headers, json=first)
                b = pool.submit(other, "install", second)
                results = [a.result().status_code,b.result().status_code]
            self.assertCountEqual(results,[200,409])
            self.app.state.skill_library.import_transport = httpx.MockTransport(self.remote)
            now = self.current()
            self.assertEqual(len(now["versions"]), 2)
            self.assertEqual(now["versionRef"], original["versionRef"])
            self.assertEqual(now["installationId"], original["installationId"])
            if results[0] == 409:
                self.post("install", first, 409)
                self.pin = "2"*40
                self.files["book/notes.txt"] = "First edit"
            else:
                self.assertEqual(other("install",second).status_code,409)
            self.assertEqual(self.current(),now)
            self.post("install", self.review(request))
        row = self.current()
        self.assertEqual(row["versionRef"],original["versionRef"])
        self.assertCountEqual([self.registry.read(self.owner,"study-sample","notes.txt",version_ref=ref)
                               for ref in row["versions"]], [b"reference",b"First edit",b"Second edit"])

    def test_ordinary_update_withdrawal_during_confirmation_requires_new_decision(self):
        from skill_permissions import SkillPermissions
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        pin = "github.com/demo/test#100.200@" + self.pin
        self.post("install", self.review({"source":"https://github.com/demo/test"}))
        before = self.current()
        policy.set_trusted_source(self.owner, "personal", pin, True)
        self.pin = "3"*40
        self.files["book/notes.txt"] = "changed"
        request = {"update":self.selection()}
        pending = self.review(request)
        def withdraw(req):
            policy.set_trusted_source(self.owner, "personal", pin, False)
            policy.set_trusted_source(self.owner, "personal", pin, True)
            return self.remote(req)
        self.app.state.skill_library.import_transport = httpx.MockTransport(withdraw)
        self.post("install", pending, 409)
        self.assertEqual(self.current(),before)
        self.app.state.skill_library.import_transport = httpx.MockTransport(self.remote)
        self.post("install", pending, 409)
        self.post("install", self.review(request))
        self.assertEqual(self.current()["versionRef"], before["versionRef"])

    def test_pending_switch_is_bound_to_session_target_and_relevant_access(self):
        from skill_permissions import SkillPermissions
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        approve = self.stage_remote()
        before = self.current()
        endpoint = "/gateway/skill-library/packages/manage"
        def send(body, expected=409):
            result = self.client.post(endpoint, headers=self.headers, json=body)
            self.assertEqual(result.status_code,expected,result.text)
        send({k:v for k,v in approve.items() if k!="switchReview"})
        send(dict(approve,switchReview="0"*64))
        origin = self.config.authority_origin
        with TestClient(self.app, base_url=origin) as peer:
            session,_ = self.app.state.gateway_sessions.issue(origin, "synthetic.native.session")
            peer.cookies.set(self.config.session_cookie,session)
            headers = dict(self.headers)
            headers["X-CSRF-Token"] = peer.get("/gateway/auth/csrf").json()["csrfToken"]
            self.assertEqual(peer.post(endpoint, headers=headers, json=approve).status_code,409)
        for commit in ("1"*40,"2"*40):
            pin = "github.com/demo/test#100.200@" + commit
            policy.set_trusted_source(self.owner, "personal", pin, True)
            approve["switchReview"] = self.switch_review(approve["target"])
            policy.set_trusted_source(self.owner, "personal", pin, False)
            policy.set_trusted_source(self.owner, "personal", pin, True)
            send(approve)
        policy.set_trust_all(self.owner,"personal",True)
        approve["switchReview"] = self.switch_review(approve["target"])
        policy.set_trust_all(self.owner,"personal",False)
        policy.set_trust_all(self.owner,"personal",True)
        send(approve)
        self.assertEqual(self.current(),before)
        approve["switchReview"] = self.switch_review(approve["target"])
        policy.set_trusted_source(self.owner, "personal", "github.com/other/demo#123.456@"+"a"*40, True)
        send(approve,200)
        self.assertFalse(self.current()["enabled"])

    def test_observed_publisher_transfer_retires_staged_switch_but_keeps_local_copies(self):
        body = self.stage_remote()
        before = self.current()
        self.publisher += 1
        self.post("preview", {"update":self.selection()}, 409)
        endpoint = "/gateway/skill-library/packages/manage"
        self.assertEqual(self.client.post(endpoint, headers=self.headers, json=body).status_code,409)
        self.assertEqual(self.current(),before)
        self.assertEqual(self.registry.read(self.owner, "study-sample",version_ref=body["target"]),
                         self.files["book/SKILL.md"].encode())

    def test_revoking_current_instructions_invalidates_old_switch_even_after_regrant(self):
        from skill_permissions import SkillPermissions
        from skill_guidance import reviewed
        del self.files["book/notes.txt"]
        body = self.stage_remote()
        self.registry.set_enabled(self.owner,"personal","study-sample",True,expected_revision=0)
        row = self.current()
        grant,_ = reviewed(self.registry,self.owner,row)
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        policy.decide(self.owner,"personal",None,grant,"always-allow")
        body.update(scopeRevision=row["enablementRevision"],switchReview=self.switch_review(body["target"]))
        policy.revoke(self.owner,"personal",grant)
        policy.decide(self.owner,"personal",None,grant,"always-allow")
        endpoint = "/gateway/skill-library/packages/manage"
        self.assertEqual(self.client.post(endpoint, headers=self.headers, json=body).status_code,409)
        self.assertEqual(self.current(),row)

    def test_interrupted_switch_before_and_after_atomic_replace_has_one_truth(self):
        import os
        body = self.stage_remote()
        before = self.current()
        endpoint = "/gateway/skill-library/packages/manage"
        replace = os.replace
        record = self.registry._registry_file(self.owner, "study-sample")
        def fail_write(src,dst):
            if dst == record:
                if committed:
                    replace(src,dst)
                raise OSError("interrupted write")
            replace(src,dst)
        for committed in (False, True):
            with patch("skill_registry.os.replace",side_effect=fail_write) as writer:
                self.assertEqual(self.client.post(endpoint, headers=self.headers, json=body).status_code,
                                 200 if committed else 503)
                self.assertEqual(writer.call_count,1)
            reopened = SkillRegistry(self.config.state_dir / "skills")
            actual = reopened.detail(self.owner,"study-sample",workspace="personal")
            self.assertEqual(actual["versions"],before["versions"])
            self.assertEqual(actual["versionRef"],body["target"] if committed else before["versionRef"])
            self.assertEqual(actual["revision"],before["revision"]+int(committed))
            self.assertFalse(actual["enabled"])
            for ref in actual["versions"]:
                reopened.verified_package(self.owner,"study-sample",ref)
        self.assertEqual(self.client.post(endpoint, headers=self.headers, json=body).status_code,409)
        self.assertEqual(self.current(),actual)

    def test_explicit_repository_pin_update_and_source_withdrawal(self):
        self.post("install", self.review({"source": "npx skills add demo/test --skill book"}))
        ref = self.selection()
        self.assertTrue(ref["remote"])
        label = "github.com/demo/test#100.200@" + self.pin
        self.assertEqual(self.post("installed", ref)["source"], label)
        base = "/gateway/skill-library/permissions/"
        review = self.client.post(base+"review", json=dict(chatId=None), headers=self.headers).json()
        self.assertEqual(review["packages"], [])
        for decision in ["trust-source", "remove-trust"]:
            source, = review["sources"]
            self.assertEqual(source["source"], label)
            review = self.client.post(base+"decide", headers=self.headers,
                json=dict(skillId=source["token"], chatId=None, decision=decision, review=review["review"])).json()
            self.assertEqual(review["sources"][0]["trusted"], decision == "trust-source")
        self.pin = "2"*40
        self.files["book/SKILL.md"] += "\nUse another example."
        self.post("install", self.review({"update": ref}))
        self.assertEqual(self.post("installed", ref)["source"], label)
        self.publisher += 1
        self.post("preview", {"update": ref}, 409)
        self.assertEqual(len(self.current()["versions"]), 2)

    def test_public_search_is_explicit_and_binds_the_publisher_before_download(self):
        real = self.remote

        def search(request):
            if request.url.path != "/search/repositories":
                return real(request)
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.host, "api.github.com")
            self.assertNotIn("cookie", request.headers)
            self.assertNotIn("authorization", request.headers)
            self.assertEqual(dict(request.url.params), {"q": "book study topic:agent-skill archived:false",
                                                        "per_page": "12"})
            item = dict(full_name="Demo/Test", owner={"id": 100}, id=200, private=False,
                        description="Sample \u202e materials", html_url="https://example.invalid/untrusted")
            return httpx.Response(200, json=dict(incomplete_results=True, items=[
                dict(item, private=True), dict(item, archived=True), dict(item, id=True),
                dict(item, full_name="demo/test/../other"), None, item]))

        self.app.state.skill_library.import_transport = httpx.MockTransport(search)
        for data in ({"query": "user:someone"}, {"query": None}, {"query": "x"*97},
                     {"query": "a\nb"}, {"query": "example", "workspace": "personal"}):
            self.post("search", data, 400)
        self.assertIn(self.client.post(self.url+"search", json={"query":"private"}).status_code, (401,403))
        result = self.post("search", {"query": "book   study"})
        self.assertTrue(result["partial"])
        row, = result["results"]
        self.assertEqual(row, dict(repo="Demo/Test", source="https://github.com/demo/test",
                                   identity="100.200", description="Sample materials"))
        data = dict(source=row["source"], identity=row["identity"])
        self.publisher += 1
        self.post("preview", data, 409)
        self.assertEqual(self.calls, ["https://api.github.com/repos/demo/test"])
        self.publisher -= 1
        preview = self.post("preview", data)
        self.assertIn(self.pin, preview["source"])
        self.assertEqual(len(preview["labels"]), 2)
        self.assertFalse(self.registry.list(self.owner))

    def test_explicit_catalog_grouping_and_exact_skill_preview(self):
        requests = []
        def lookup(request):
            self.assertNotIn("cookie", request.headers)
            self.assertNotIn("authorization", request.headers)
            requests.append(request.url.host)
            if request.url.host == "skills.sh":
                self.assertEqual(request.url.path, "/api/search")
                self.assertEqual(dict(request.url.params), {"q":"book study", "limit":"12"})
                entry = dict(id="Demo/Test/book", source="demo/test", name="not a trusted slug",
                             url="https://invalid.example/download")
                return httpx.Response(200, json=dict(skills=[
                    entry, dict(entry, id="demo/test/book"), dict(id="demo/test/other"),
                    dict(id="another/publisher/book"), dict(entry, source="different/owner"),
                    dict(id="demo/test/../nested"), dict(id="demo/test/book%2Fchild"), None]))
            if request.url.path == "/search/repositories":
                hit = dict(private=False, full_name="Demo/Test", owner={"id":100}, id=200)
                return httpx.Response(200, json=dict(items=[hit,dict(hit,full_name="demo/test")]))
            return self.remote(request)

        self.app.state.skill_library.import_transport = httpx.MockTransport(lookup)
        query = {"query":"book    study","directory":"skills.sh"}
        for extra in [dict(query=""),dict(query="a"),dict(directory="other"),dict(directory=[]),
                      dict(query="owner/private"),dict(credentials="never")]:
            self.post("search",{**query,**extra},400)
        self.assertEqual(requests,[])
        single = self.post("search",query)
        self.assertEqual(requests,["skills.sh"])
        self.assertNotIn("identity", single["results"][0])
        self.assertNotIn("invalid.example", str(single))
        self.assertEqual(len(single["results"]),2)
        both = self.post("search",dict(query,directory="both"))
        self.assertCountEqual(requests[1:],["skills.sh","api.github.com"])
        self.assertFalse(both["partial"])
        row, other = both["results"]
        self.assertEqual(other["repo"],"another/publisher")
        self.assertEqual(row["identity"],"100.200")
        self.assertEqual(row["source"],"https://github.com/demo/test")
        self.assertEqual(row["skills"],[dict(name=k,source="https://skills.sh/demo/test/"+k)
                                        for k in ("book","other")])
        data = dict(source=row["skills"][0]["source"],identity=row["identity"])
        self.publisher += 1
        self.post("preview",data,409)
        self.publisher -= 1
        ticket = self.post("preview",data)
        self.assertEqual(ticket["paths"],["test-"+self.pin+"/book/SKILL.md"])
        self.assertFalse(self.registry.list(self.owner))
        self.assertEqual(requests.count("skills.sh"),2)

    def test_directory_conflicts_never_choose_a_publisher_by_result_order(self):
        item = dict(private=False, full_name="demo/test", owner={"id":100}, id=200)
        for conflict in [dict(item,owner={"id":101}),dict(item,id=201),dict(item,full_name="demo/renamed")]:
            for items in [[item,conflict],[conflict,item]]:
                def lookup(request):
                    if request.url.host == "skills.sh":
                        return httpx.Response(200,json=dict(skills=[dict(id="demo/test/book")]))
                    return httpx.Response(200,json=dict(items=items))
                self.app.state.skill_library.import_transport = httpx.MockTransport(lookup)
                result = self.post("search",dict(query="study",directory="both"))
                self.assertEqual(result,dict(results=[],partial=True))

    def test_directory_outages_keep_good_results_and_local_files(self):
        def lookup(request):
            if request.url.host == failed:
                return response()
            return httpx.Response(200,json=dict(skills=[dict(id="demo/test/book")],
                items=[dict(private=False,full_name="demo/test",owner={"id":100},id=200)]))

        self.app.state.skill_library.import_transport = httpx.MockTransport(lookup)
        for failed, directory in [("skills.sh","skills.sh"),("api.github.com","github")]:
            for response, code in [(lambda:httpx.Response(429),429),
                    (lambda:httpx.Response(302,headers={"Location":"https://invalid.example"}),502),
                    (lambda:httpx.Response(200,json={}),502),(lambda:httpx.Response(200,content=b"bad"),502),
                    (lambda:httpx.Response(200,content=b"x"*(512*1024+1)),413)]:
                query = dict(query="practice",directory=directory)
                self.post("search",query,code)
                result = self.post("search",dict(query,directory="both"))
                self.assertEqual(result["unavailable"],[directory])
                self.assertTrue(result["partial"])
                row, = result["results"]
                self.assertEqual(row["repo"],"demo/test")
                self.assertEqual("skills" in row, directory=="github")

        def offline(request):
            self.calls.append(request.url.host)
            raise httpx.ConnectError("offline")
        self.app.state.skill_library.import_transport = httpx.MockTransport(offline)
        self.post("search",dict(query="practice",directory="both"),502)
        self.post("preview",dict(source="https://www.skills.sh/demo/test/book"),502)
        self.assertCountEqual(self.calls,["skills.sh","api.github.com","api.github.com"])
        self.calls.clear()
        self.post("install",self.review())
        first = self.current()
        self.assertIn("already",self.post("details",self.preview())["blocked"])
        self.assertEqual(self.current(),first)
        self.assertFalse(self.calls)

    def test_stalled_searches_and_previews_leave_local_install_and_export_available(self):
        import asyncio
        import threading
        from concurrent.futures import ThreadPoolExecutor

        release = threading.Event()
        started = threading.Semaphore(0)

        async def hold(request):
            started.release()
            await asyncio.to_thread(release.wait, 10)
            raise httpx.ConnectError("offline")

        self.app.state.skill_library.import_transport = httpx.MockTransport(hold)
        with ThreadPoolExecutor(max_workers=4) as pool:
            try:
                calls = [
                    ("search",dict(query="book")), ("search",dict(query="skill",directory="skills.sh")),
                    ("preview",dict(source="https://github.com/demo/test")),
                    ("preview",dict(source="https://skills.sh/demo/test/book"))]
                jobs = [pool.submit(self.post,action,body,502) for action,body in calls]
                for _ in jobs:
                    self.assertTrue(started.acquire(timeout=5))
                self.post("search",dict(query="practice"),429)
                self.post("install",self.review())
                entry = self.selection()
                item = self.post("installed",entry)
                export = self.client.post(self.url+"export",headers=self.headers,
                    json=dict(package=entry,review=item["exportReview"]))
                self.assertEqual(export.status_code,200)
                self.assertTrue(zipfile.is_zipfile(io.BytesIO(export.content)))
                self.assertFalse(any(job.done() for job in jobs))
            finally:
                release.set()
            for job in jobs:
                job.result()

    def test_search_limits_and_unavailable_source_leave_local_review_working(self):
        for status, expected in ((429, 429), (302, 502), (500, 502)):
            self.app.state.skill_library.import_transport = httpx.MockTransport(lambda req: httpx.Response(status))
            self.post("search", {"query": ""}, expected)
        self.assertTrue(self.review())

    def test_multi_skill_headers_and_source_scope_do_not_authorize_siblings(self):
        self.files["other/SKILL.md"] = "---\nname: study-sample\ndescription: Check recall\n---\nPrivate body"
        ticket = self.post("preview", {"archive": encode(packed(self.files))})
        self.assertNotIn("Private body", str(ticket))
        self.assertEqual({row["path"] for row in ticket["labels"]}, set(ticket["paths"]))
        self.assertEqual([row["description"] for row in ticket["labels"] if row["path"].startswith("other/")],
                         ["Check recall"])
        data = dict(token=ticket["token"], selected="other/SKILL.md")
        info = self.post("details", data)
        self.post("install", dict(data, selected="book/SKILL.md", confirmed=True, licenses=["MIT"],
                                  review=info["review"]), 409)
        self.assertFalse(self.registry.list(self.owner))
        self.files["book/nested/SKILL.md"] = "Nested"
        blob = "https://github.com/demo/test/blob/main/book/SKILL.md"
        ticket = self.post("preview", {"source": blob})
        self.assertEqual(ticket["paths"], ["test-"+self.pin+"/book/SKILL.md"])
        self.post("details", dict(token=ticket["token"], selected=ticket["paths"][0]), 400)
        self.post("preview", {"source": "https://github.com/demo/test/blob/main/SKILL.md"}, 400)
        ticket = self.post("preview", {"source":"npx skills add demo/test"})
        self.assertEqual(len(ticket["paths"]), 3)
        info = self.post("details", dict(token=ticket["token"], selected=next(
            path for path in ticket["paths"] if path.endswith("other/SKILL.md"))))
        self.assertEqual(info["limitations"], [])
        self.assertNotIn("book/notes.txt", info["files"])

    def test_no_network_for_invalid_paste_or_missing_csrf(self):
        for source in ["npx skills add demo/test --skill book; run", "https://example.invalid/demo/test"]:
            self.post("preview", {"source": source}, 400)
        result = self.client.post(self.url+"preview", json={"source": "https://github.com/demo/test"})
        self.assertIn(result.status_code, (401, 403))
        self.assertFalse(self.calls)

    def test_root_skill_discovery_and_informational_hints(self):
        self.files = {"LICENSE": "SPDX-License-Identifier: MIT", "SKILL.md":
            "---\nname: study-sample\ndescription: Check recall\nallowed-tools: Read\n---\nhttps://example.invalid"}
        ticket = self.post("preview", {"source": "https://skills.sh/demo/test/study-sample"})
        info = self.post("details", dict(token=ticket["token"], selected=ticket["paths"][0]))
        self.assertEqual(info["description"], "Check recall")
        self.assertIn("Links or network requests", info["warnings"])
        self.assertIn("Declared tools · Read", info["warnings"])
        self.assertFalse(info["blocked"])
        self.assertEqual(self.registry.list(self.owner), [])

    def test_remote_must_match_origin_and_archive(self):
        source = "https://github.com/demo/test"
        self.post("preview", {"source": source + "/tree/" + "f"*40 + "/book"}, 409)
        for self.bad, status in [("changed", 409), ("comment", 409), ("redirect", 502)]:
            self.post("preview", {"source": "https://skills.sh/demo/test/book"}, status)
        self.assertEqual(self.registry.list(self.owner), [])
