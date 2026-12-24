"""Run real native turns and Partner tools with temporary stores and an offline provider."""
from pathlib import Path


def main():
    import shutil
    import subprocess
    import sys
    import tempfile

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "deploy"))
    from source_hooks import chat_hooks
    from check_native_rag_pipeline import IMAGE

    if sys.platform == "win32" and shutil.disk_usage("C:/").free < 12 * 2**30:
        raise RuntimeError("Insufficient Docker disk reserve")
    with tempfile.TemporaryDirectory(dir=root / ".phase0-artifacts") as work:
        hooks = Path(work) / "hooks"
        chat_hooks(hooks)
        test_path = "tests/services/partners/test_camus_skill_runs.py"
        files = {path: "deeptutor/services/" + path.relative_to(hooks).as_posix()
                 for path in hooks.rglob("*.py")}
        files[Path(__file__).resolve()] = test_path
        mounts = []
        for source, dest in files.items():
            mounts += ["--mount", f"type=bind,source={source},target=/native-tests/{dest},readonly"]
        subprocess.run(["docker", "run", "--rm", "--label", "com.docker.compose.project=camus-native-execution", "--pull=never", "--network=none", "--read-only",
                        "--log-driver=none", "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
                        "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",
                        "--tmpfs", "/native-tests/data:rw,noexec,nosuid,size=128m,mode=1777",
                        *mounts, "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1",
                        "-e", "CAMUS_LOCAL_WORKSPACE=1", "--entrypoint", "python", IMAGE,
                        "-B", "-m", "pytest", "-p", "no:cacheprovider", "--tb=short", "-q",
                        test_path], cwd=root, check=True, timeout=160)


if __name__ == "__main__":
    main()
else:
    import asyncio
    import hashlib
    import json
    import pytest
    from types import SimpleNamespace
    from deeptutor.services import camus_skill_guard as guard
    from deeptutor.services.skill.runtime import resolve_runtime_skill
    from deeptutor.services.skill.service import SkillService
    from deeptutor.services.session.sqlite_store import SQLiteSessionStore
    from deeptutor.services.session.turn_runtime import TurnRuntimeManager
    from deeptutor.services.partners.workspace_binding import partner_content_context
    from deeptutor.services.workspace import get_content_workspace_service
    from tests.services.partners.scripts import finish
    from tests.services.partners.test_partner_runtime import _runner, _msg, PartnerConfig

    NAME = "my-study"
    BODY = "Use diagrams and café examples."
    TEXT = f"---\nname: {NAME}\ndescription: Study\n---\n{BODY}\n"
    VERSION = "sha256:" + hashlib.sha256(json.dumps(
        [NAME, "Study", BODY], separators=(",", ":")).encode()).hexdigest()
    CHOICE = {"id": NAME, "layer": "account", "versionRef": VERSION}

    def write_skill(root):
        path = root / NAME / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(TEXT, encoding="utf-8")
        return path

    @pytest.fixture
    def library(tmp_path, monkeypatch):
        root = tmp_path / "catalog"
        path = write_skill(root)
        service = SkillService(root=root, builtin_root=None)
        sources = [(service, None, "account")]
        monkeypatch.setattr("deeptutor.services.skill.runtime.skill_sources", lambda **kw: sources)
        return path, service, sources

    @pytest.mark.asyncio
    @pytest.mark.parametrize("mode", ["reopen", "queued", "paused", "reopen-replaced", "paused-replaced", "wrong-pin", "no-choice",
                                      "lost-ack", "refused", "interrupted"])
    async def test_imported_guidance(partners_root, fake_orchestrator, library, tmp_path, monkeypatch, mode):
        import httpx
        alias = "cs-short-study-" + "7"*20
        version = "sha256:" + "7"*64
        choice = {"id": alias, "layer": "package", "versionRef": version}
        monkeypatch.setenv("GATEWAY_INTERNAL_SECRET", "synthetic-only")
        from deeptutor.multi_user.paths import local_admin_user
        monkeypatch.setattr("deeptutor.multi_user.context.get_current_user_or_none", local_admin_user)
        current = True
        checks, seen = [], []

        def read(request):
            checks.append(request.url.path)
            assert request.headers["X-Camus-Reader"] == "synthetic-only"
            assert json.loads(request.content) == {"owner": local_admin_user().username, "ids": [alias]}
            assert request.url.path == "/internal/skills/instructions/tutor"
            if not current and mode.endswith("-replaced"):
                # The same publisher, name and instructions with a new activation
                # cannot inherit an open turn, even if a reader returned the new row.
                return httpx.Response(200, json=[dict(id="cs-short-study-" + "8"*20,
                    title="Short study", body=BODY, versionRef="sha256:" + "8"*64)])
            if not current:
                return httpx.Response(409)
            return httpx.Response(200, json=[dict(id=alias, title="Short study", body=BODY, versionRef=version)])

        client = httpx.AsyncClient
        monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(read), **kw))
        store = SQLiteSessionStore(tmp_path / "imported.sqlite3")
        runtime = TurnRuntimeManager(store)
        run = runtime._run_turn

        async def dispatch(execution):
            nonlocal current
            if mode == "queued":
                current = False
            await run(execution)

        async def handle(self, context):
            seen.append(context.skills_manifest)
            if mode.startswith("paused"):
                await asyncio.wait_for(context.runtime.wait_for_user_reply(), 4)
                seen.append("continued")
            for event in finish("Done"):
                yield event

        async def noop(*args, **kwargs):
            pass

        monkeypatch.setattr(runtime, "_run_turn", dispatch)
        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        monkeypatch.setattr(TurnRuntimeManager, "_maybe_generate_session_title", noop)
        monkeypatch.setattr("deeptutor.services.llm.config.get_llm_config", lambda: SimpleNamespace())
        monkeypatch.setattr("deeptutor.services.memory.get_memory_store",
                            lambda: SimpleNamespace(read_l3_concat=lambda: "", emit=noop))
        if mode == "wrong-pin":
            choice["versionRef"] = version[:-1] + "8"
        command = {"type": "start_turn", "content": "Study", "skills": [alias], "language": "en",
                   "config": {"_camus_skill_choices": [] if mode == "no-choice" else [choice]}}
        if mode in {"lost-ack", "refused", "interrupted"}:
            from deeptutor.app.service import TurnApplicationService
            def service(db, worker):
                return TurnApplicationService(SimpleNamespace(get=lambda: db),
                    SimpleNamespace(get=lambda _: worker), None)

            app = service(store, runtime)
            wire = {key: value for key, value in command.items() if key != "type"}
            wire.update(client_submission_id="first-attempt", attachments=[{
                "filename": "lesson.txt", "type": "file", "mime_type": "text/plain", "base64": "bGVzc29u"
            }])
            if mode != "lost-ack":
                current = False
                with pytest.raises(RuntimeError, match="A selected skill changed"):
                    await app.start_turn(wire)
                assert checks and not seen
            if mode == "refused":
                # A confirmed removal uses the native replacement fence. The
                # delayed original cannot overtake the replacement.
                edit = dict(wire, client_submission_id="explicit-edit", skills=[], config={})
                receipt = await app.replace_submission("first-attempt", edit, start=True)
                with pytest.raises(RuntimeError, match="superseded"):
                    await app.start_turn(wire)
                wire = edit
                session_id, job = receipt["session_id"], receipt["turn"]
            else:
                current = True
                session, job = await app.start_turn(wire)
                session_id = session["id"]
            async for _ in runtime.subscribe_turn(job["id"], after_seq=0):
                pass
            current = False
            restored = SQLiteSessionStore(store.db_path)
            restarted = service(restored, TurnRuntimeManager(restored))
            recovered, same = await restarted.start_turn(wire)
            assert (recovered["id"], same["id"]) == (session_id, job["id"])
            assert len(seen) == 1 and (BODY in str(seen)) == (mode != "refused")
            users = [row for row in await restored.get_messages(session_id) if row["role"] == "user"]
            assert len(users) == 1 and [a["filename"] for a in users[0]["attachments"]] == ["lesson.txt"]
            assert len(await restored.list_sessions()) == 1
            return
        if mode in {"wrong-pin", "no-choice"}:
            with pytest.raises(RuntimeError, match="A selected skill changed"):
                await runtime.start_turn(command)
            assert checks and not seen
            return
        session, turn = await runtime.start_turn(command)
        if mode.startswith("paused"):
            for _ in range(300):
                if runtime._executions[turn["id"]].awaiting_user_reply:
                    break
                await asyncio.sleep(.01)
            current = False
            assert await runtime.submit_user_reply(turn["id"], "Continue")
        events = [event async for event in runtime.subscribe_turn(turn["id"], after_seq=0)]
        preferences = (await store.get_session(session["id"]))["preferences"]
        assert BODY not in repr(preferences) and preferences["skills"] == [alias]
        assert len(checks) >= 2
        if mode.startswith("reopen"):
            reopened = TurnRuntimeManager(store)
            follow = dict(session_id=session["id"], content="Continue", language="en")
            _, job = await reopened.start_turn(follow)
            async for _ in reopened.subscribe_turn(job["id"], after_seq=0):
                pass
            assert len(seen) == 2 and all(value.count(BODY) == 1 for value in seen)
            current = False
            with pytest.raises(RuntimeError, match="A selected skill changed"):
                await reopened.start_turn(follow)
        else:
            assert len(seen) == int(mode.startswith("paused"))
            assert "A selected skill changed" in str(events)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["none", "queued", "edited", "withdrawn", "shadow", "paused", "resume", "reopen"])
    async def test_native_turn(partners_root, fake_orchestrator, library, tmp_path, monkeypatch, change):
        path, service, sources = library
        store = SQLiteSessionStore(tmp_path / "history.sqlite3")
        runtime = TurnRuntimeManager(store)
        seen = []

        async def noop(*args, **kwargs):
            pass

        async def handle(self, context):
            seen.append(context.skills_manifest)
            seen.append(resolve_runtime_skill(NAME).read_skill_file(NAME))
            if change in {"paused", "resume"}:
                reply = await asyncio.wait_for(context.runtime.wait_for_user_reply(), 4)
                seen.append(reply["text"])
            for event in finish("Done"):
                yield event

        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        monkeypatch.setattr(TurnRuntimeManager, "_maybe_generate_session_title", noop)
        monkeypatch.setattr("deeptutor.services.llm.config.get_llm_config", lambda: SimpleNamespace())
        monkeypatch.setattr("deeptutor.services.memory.get_memory_store",
                            lambda: SimpleNamespace(read_l3_concat=lambda: "", emit=noop))
        command = {"type": "start_turn", "content": "Study", "skills": [NAME],
                   "config": {"_camus_skill_choices": [CHOICE]}, "language": "en"}
        run = runtime._run_turn

        async def dispatch(execution):
            if change == "queued":
                path.write_text(TEXT + "Changed.")
            await run(execution)

        monkeypatch.setattr(runtime, "_run_turn", dispatch)
        if change == "edited":
            path.write_text(TEXT + "Changed.")
        if change == "withdrawn":
            sources.clear()
        if change == "shadow":
            sources[0] = (service, None, "workspace")
        if change in {"edited", "withdrawn", "shadow"}:
            with pytest.raises(RuntimeError, match="A selected skill changed"):
                await runtime.start_turn(command)
            assert not seen
            return
        session, turn = await runtime.start_turn(command)
        if change in {"paused", "resume"}:
            for _ in range(300):
                if runtime._executions[turn["id"]].awaiting_user_reply:
                    break
                await asyncio.sleep(.01)
            else:
                pytest.fail("Turn did not pause")
            if change == "paused":
                path.write_text(TEXT + "Changed.")
            assert await runtime.submit_user_reply(turn["id"], "Continue")
        events = [event async for event in runtime.subscribe_turn(turn["id"], after_seq=0)]
        detail = await store.get_session_with_messages(session["id"])
        assert detail["preferences"]["skills"] == [NAME]
        assert "_camus_skill" not in repr(detail)
        if change == "reopen":
            sid = session["id"]
            preferences = detail["preferences"]
            assert list(preferences["camus_skill_versions"]) == [guard._digest(NAME)]
            assert BODY not in repr(preferences)
            await store.update_session_preferences(sid, {"untouched": "kept"})
            reopened = TurnRuntimeManager(SQLiteSessionStore(tmp_path / "history.sqlite3"))

            async def submit(**extra):
                _, job = await reopened.start_turn(dict(content="Continue", session_id=sid,
                                                        language="en", **extra))
                async for _ in reopened.subscribe_turn(job["id"], after_seq=0):
                    pass

            await submit()
            assert len(seen) == 4
            path.write_text(TEXT + "Changed.")
            for fields in ({}, {"skills": [NAME]}, {"skills": [NAME], "config": command["config"]}):
                with pytest.raises(RuntimeError, match="A selected skill changed"):
                    await submit(**fields)
            assert len(seen) == 4
            assert (await store.get_session(sid))["preferences"]["camus_skill_versions"] == preferences["camus_skill_versions"]
            updated = dict(CHOICE, versionRef=guard._version(service.get_detail(NAME)))
            await submit(skills=[NAME], config={"_camus_skill_choices": [updated]})
            await submit()
            assert len(seen) == 8 and seen[-1].endswith("Changed.")
            await submit(skills=[])
            current = (await store.get_session(sid))["preferences"]
            assert current["skills"] == [] and current["camus_skill_versions"] == {}
            assert current["untouched"] == "kept"
            return
        if change == "queued":
            assert not seen and "A selected skill changed" in str(events)
        elif change == "paused":
            assert len(seen) == 2 and "A selected skill changed" in str(events)
        elif change == "resume":
            assert len(seen) == 3 and seen[-1] == "Continue"
        else:
            assert len(seen) == 2 and NAME in seen[0] and BODY in seen[1], str(events)[-500:]

    @pytest.mark.asyncio
    async def test_old_client_and_concurrent_reselection(tmp_path):
        old = guard.reconcile_chat(("scope", {"a":"one","b":"two"}), ["a","b"], None, {})
        preferences = {"skills":["a","b"], "camus_skill_versions":old}
        updated = ("scope", {"a":"three","b":"four"})
        with pytest.raises(RuntimeError, match="changed"):
            guard.reconcile_chat(updated, ["a","b"], [{"id":"a"}], preferences)
        with pytest.raises(RuntimeError, match="changed"):
            guard.reconcile_chat(updated, ["a"], [{"id":"a", "layer":"account", "versionRef":None}], preferences)
        new = guard.reconcile_chat(updated, ["a"], [{"id":"a", "versionRef":"reviewed"}], preferences)
        assert list(new) == [guard._digest("a")]
        store = SQLiteSessionStore(tmp_path / "shared.db")
        sid = (await store.create_session(title="Study"))["id"]
        await store.update_session_preferences(sid, {"skills":["a"], "camus_skill_versions":new})
        with pytest.raises(RuntimeError, match="changed"):
            await guard.retain_chat(store, sid, preferences, {}, old)
        assert (await store.get_session(sid))["preferences"]["camus_skill_versions"] == new

    @pytest.fixture
    def learner(partners_root, tmp_path, monkeypatch):
        from deeptutor.multi_user import grants, paths
        from deeptutor.multi_user.context import user_from_token_payload
        from deeptutor.services.skill.service import get_admin_skill_service
        monkeypatch.setattr(grants, "GRANTS_DIR", tmp_path / "grants")
        user = user_from_token_payload(SimpleNamespace(user_id="u_student", username="student", role="user"))
        path = write_skill(get_admin_skill_service().root)

        def assign(enabled, *, reading=None, teaching="9-12", tools=None):
            grant = grants.empty_grant(user.id)
            if reading is not None:
                grant = grants.learner_grant(user.id)
                grant["learning_policy"]["reading"]["material_ids"] = reading
                grant["learning_policy"]["age_band"] = teaching
            if tools:
                grant.update(tools)
            if enabled:
                grant["skills"] = [{"skill_id": NAME, "access": "use", "source": "admin"}]
            file = grants.grant_path(user.id)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(json.dumps(grant), encoding="utf-8")

        assign(True)
        with paths.user_context(user):
            service = get_content_workspace_service()
            workspace = service.create_workspace("Seminar")
            yield SimpleNamespace(assign=assign, admin=path, service=service,
                                  wid=workspace["workspace_id"], root=Path(workspace["path"]) / "skills")

    @pytest.mark.asyncio
    async def test_native_publication_account_and_workspace_isolation(learner):
        from deeptutor.api.routers.workspace import read_workspace_item
        from deeptutor.multi_user import paths
        from deeptutor.multi_user.context import get_current_user, user_from_token_payload
        from deeptutor.services.workspace.context import workspace_context
        from fastapi import HTTPException

        service = learner.service
        owner = get_current_user()
        other = user_from_token_payload(SimpleNamespace(user_id="u_guest", username="guest", role="user"))
        with workspace_context(learner.wid):
            binding = service.binding_by_id(learner.wid)
            (binding.root / "example.md").write_text("Study", encoding="utf-8")
            item, = service.publish(binding, [{"path":"example.md"}])
        another = service.create_workspace("Second")["workspace_id"]
        with paths.user_context(other):
            same_name = service.create_workspace("Seminar")["workspace_id"]

        async def open_item(user, workspace, allowed):
            with paths.user_context(user), workspace_context(workspace):
                await asyncio.sleep(0)
                if allowed:
                    response = await read_workspace_item(item.workspace_id,item.workspace_item_id)
                    assert Path(response.path).read_text(encoding="utf-8") == "Study"
                else:
                    with pytest.raises(HTTPException) as exc:
                        await read_workspace_item(item.workspace_id,item.workspace_item_id)
                    assert exc.value.status_code == 404

        await asyncio.gather(open_item(owner,learner.wid,True), open_item(other,same_name,False),
                             open_item(owner,another,False), open_item(owner,"",False))
        await open_item(owner,learner.wid,True)

    @pytest.mark.asyncio
    async def test_shared_partner_publication_rechecks_the_current_grant(learner,monkeypatch):
        from deeptutor.api.routers.workspace import read_workspace_item
        from deeptutor.multi_user import grants, partner_access, paths
        from deeptutor.multi_user.context import get_current_user, user_from_token_payload
        from deeptutor.services.partners.scope import partner_user
        from deeptutor.services.workspace.context import workspace_context
        from fastapi import HTTPException

        owner = get_current_user()
        guest = user_from_token_payload(SimpleNamespace(user_id="u_guest",username="guest",role="user"))
        manager = SimpleNamespace(owner_id=lambda pid:owner.id,
            list_partners=lambda:[{"partner_id":"seminar","name":"Seminar"}])
        monkeypatch.setattr(partner_access,"_manager",lambda:manager)
        with paths.user_context(partner_user("seminar")), workspace_context(""):
            binding = learner.service.current_binding(ensure_output=True)
            file = binding.root / "shared.md"
            file.write_text("Exercise",encoding="utf-8")
            item, = learner.service.publish(binding,[{"path":"shared.md"}])

        async def open_current(user, allowed, scope=""):
            with paths.user_context(user), workspace_context(scope):
                await asyncio.sleep(0)
                if allowed:
                    response = await read_workspace_item(item.workspace_id,item.workspace_item_id)
                    assert Path(response.path).read_text(encoding="utf-8") == "Exercise"
                else:
                    with pytest.raises(HTTPException) as exc:
                        await read_workspace_item(item.workspace_id,item.workspace_item_id)
                    assert exc.value.status_code == 404

        for enabled in (False,True,False,True):
            grant = grants.empty_grant(guest.id)
            if enabled:
                grant["partners"] = [{"partner_id":"seminar","access":"use","source":"admin"}]
            grants.grant_path(guest.id).write_text(json.dumps(grant),encoding="utf-8")
            await asyncio.gather(open_current(owner,True),open_current(guest,enabled),
                                 open_current(guest,enabled),open_current(owner,False,learner.wid))
        assert file.read_text(encoding="utf-8") == "Exercise"

    def tool_fixture(name, calls, kind="", provider="", owner="_shared", during=None):
        from deeptutor.core.tool_protocol import ToolResult

        async def execute(**kwargs):
            calls.append((name, kwargs))
            if during:
                await during()
            return ToolResult(content="fixture output")

        return SimpleNamespace(name=name, execute=execute, provider_kind=kind, provider_id=provider,
                               owner=owner, deferred=bool(kind))

    @pytest.mark.asyncio
    async def test_real_tool_dispatch_intersects_parent_turn_workspace_and_account(learner):
        from deeptutor.runtime.registry.tool_registry import ToolRegistry
        from deeptutor.runtime.registry.scoped_registry import ScopedToolRegistry
        from deeptutor.runtime.providers.allowlist import Allowlist
        from deeptutor.services.workspace.context import workspace_context
        from deeptutor.services.workspace.resources import turn_resource_selection
        from deeptutor.multi_user.paths import current_owner_id

        calls = []
        base = ToolRegistry()
        for name in ("web_search", "brainstorm", "exec", "rag"):
            base.register(tool_fixture(name, calls))
        base.register(tool_fixture("server_tool", calls, "mcp", "study"))
        base.register(tool_fixture("other_tool", calls, "mcp", "other"))
        overlay = [tool_fixture("private", calls, "mcp", "mine", current_owner_id()),
                   tool_fixture("foreign", calls, "mcp", "mine", "another-account"),
                   tool_fixture("cli_read", calls, "cli", "reader"),
                   tool_fixture("cli_write", calls, "cli", "writer")]
        registry = ScopedToolRegistry(base=base, overlay=overlay)
        restricted = ScopedToolRegistry(base=base, overlay=overlay, allowed=Allowlist.of([]))
        tools = dict(enabled_tools=["web_search"], mcp_tools=["server_tool","other_tool"],
                     cli_apps=["reader"], exec_enabled=True)
        learner.assign(True, tools=tools)
        capture = lambda:guard.watch_chat(guard.capture_chat([NAME], None),[NAME],guard.policy_stamp())
        with workspace_context(learner.wid), turn_resource_selection(mcp=["deployment:study","account:mine"]), capture():
            assert (await registry.execute("rag_hybrid", name="book")).success
            assert (await registry.execute("web_search", name="brainstorm")).success
            assert (await registry.execute("server_tool")).success
            assert (await registry.execute("private")).success
            assert (await registry.execute("cli_read")).success
            assert not (await restricted.execute("server_tool")).success
            assert not (await restricted.execute("private")).success
            for name in ("brainstorm", "other_tool", "foreign", "cli_write"):
                assert not (await registry.execute(name)).success
            with turn_resource_selection(mcp=["deployment:other"]), capture():
                assert not (await registry.execute("other_tool")).success
                assert not (await registry.execute("server_tool")).success
            with pytest.raises(KeyError):
                await base.execute("not-a-tool")
        learner.assign(True, tools={**tools, "exec_enabled":False})
        with workspace_context(learner.wid), capture():
            assert not (await base.execute("exec")).success
            assert not (await registry.execute("cli_read")).success
        assert calls == [("rag", {"mode":"hybrid","name":"book"}), ("web_search", {"name":"brainstorm"}),
                         ("server_tool", {}), ("private", {}), ("cli_read", {})]
        assert (await base.execute("brainstorm")).success  # native callers outside this turn

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["grant", "workspace", "registry", "cancel", "closed"])
    async def test_tool_result_rechecks_live_grant_and_identity(learner, change):
        from deeptutor.runtime.registry.tool_registry import ToolRegistry
        from deeptutor.services.workspace.context import workspace_context
        calls, started, release = [], asyncio.Event(), asyncio.Event()

        async def during():
            started.set()
            await release.wait()

        base = ToolRegistry()
        base.register(tool_fixture("server_tool", calls, "mcp", "study", during=during))
        learner.assign(True, tools={"mcp_tools":["server_tool"]})
        with workspace_context(learner.wid), guard.watch_chat(guard.capture_chat([NAME], None),[NAME],guard.policy_stamp()):
            task = asyncio.create_task(base.execute("server_tool"))
            await asyncio.wait_for(started.wait(), 4)
            if change == "grant":
                learner.assign(True, tools={"mcp_tools":[]})
            elif change == "workspace":
                learner.service.update_workspace(learner.wid, resources={"mcp":[]})
            elif change == "registry":
                base.register(tool_fixture("server_tool", calls, "mcp", "study"))
            elif change == "cancel":
                task.cancel()
            if change != "closed":
                release.set()
                with pytest.raises(asyncio.CancelledError if change=="cancel" else RuntimeError):
                    await task
        if change == "closed":
            release.set()
            with pytest.raises(RuntimeError):
                await task
        assert len(calls) == 1

    @pytest.mark.asyncio
    async def test_partner_private_tools_use_live_human_owner(learner, partners_root, fake_orchestrator, monkeypatch):
        from deeptutor.multi_user.context import get_current_user
        from deeptutor.services.partners import workspace_binding
        from deeptutor.runtime.registry.tool_registry import ToolRegistry

        owner = get_current_user()
        monkeypatch.setattr(workspace_binding, "actor_for_account", lambda uid: owner if uid == owner.id else None)
        learner.assign(True, tools={"mcp_tools":["study_lookup"]})
        runner = _runner(partners_root, PartnerConfig(name="Ada", owner_id=owner.id,
                         mcp_tools=["study_lookup","other_lookup"], llm_selection={"profile_id":"p1","model_id":"m1"}))
        calls, seen = [], []
        base = ToolRegistry()
        for name in ("study_lookup","other_lookup"):
            base.register(tool_fixture(name, calls, "mcp", "study"))

        async def handle(self, context):
            assert get_current_user().id != owner.id
            seen.append((await base.execute("study_lookup")).success)
            seen.append((await base.execute("other_lookup")).success)
            learner.assign(True, tools={"mcp_tools":[]})
            with pytest.raises(RuntimeError):
                await base.execute("study_lookup")
            seen.append("changed")
            for output in finish("not delivered"):
                yield output

        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        assert "not delivered" not in await runner.process_message(_msg(channel="telegram"))
        assert seen == [True,False,"changed"]
        assert calls == [("study_lookup", {})]

    @pytest.mark.asyncio
    async def test_partner_tool_dispatch_and_child_turn(partners_root, fake_orchestrator, monkeypatch):
        from deeptutor.runtime.registry.tool_registry import ToolRegistry
        calls, seen = [], []
        base = ToolRegistry()
        for name in ("web_search", "brainstorm", "read_memory", "rag"):
            base.register(tool_fixture(name, calls))
        base.register(tool_fixture("server_tool", calls, "mcp", "study"))
        base.register(tool_fixture("cli_read", calls, "cli", "reader"))
        base.register(tool_fixture("other_server_tool", calls, "mcp", "study"))
        runner = _runner(partners_root, PartnerConfig(name="Ada", enabled_tools=["web_search"], builtin_tools=[],
                         mcp_tools=["other_server_tool"],
                         llm_selection={"profile_id":"p1","model_id":"m1"}))

        async def handle(self, context):
            for name in ("web_search","brainstorm","read_memory","server_tool","cli_read","other_server_tool","rag_hybrid"):
                seen.append((await base.execute(name)).success)
            with guard.watch_chat(guard.capture_chat([], None),[],guard.policy_stamp()):
                seen.append((await base.execute("read_memory")).success)
            runner.config.enabled_tools = []
            with pytest.raises(RuntimeError):
                await base.execute("web_search")
            seen.append("changed")
            for output in finish("not delivered"):
                yield output

        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        assert "not delivered" not in await runner.process_message(_msg(channel="telegram"))
        assert seen == [True,False,False,False,False,True,False,False,"changed"]
        assert calls == [("web_search", {}), ("other_server_tool", {})]

    @pytest.mark.parametrize("field", ["enabled_tools","mcp_tools","cli_apps","exec_enabled"])
    def test_native_tool_withdrawal_nested_and_reopened_schedule(learner, tmp_path, field):
        from dataclasses import asdict
        from deeptutor.services.camus_skill_schedule import Occurrence
        from deeptutor.services.cron.service import CronService, CronOwner, CronSchedule
        from deeptutor.services.workspace.context import workspace_context
        from deeptutor.multi_user import tool_access

        path = tmp_path / "authorized.sqlite3"
        read = {"enabled_tools": tool_access.allowed_optional_tools, "mcp_tools": tool_access.allowed_mcp_tools,
                "cli_apps": tool_access.allowed_cli_apps, "exec_enabled": tool_access.exec_override}[field]
        names = ["one","two"]
        learner.assign(True,tools={field:True if field=="exec_enabled" else names})
        assert read() == (True if field=="exec_enabled" else set(names))
        with workspace_context(learner.wid):
            capture = lambda:guard.watch_chat(guard.capture_chat([NAME], None),[NAME],guard.policy_stamp())
            service = CronService(store_path=path)
            with capture() as parent:
                job = service.add_job(name="Lesson", message="Review",
                    owner=CronOwner(kind="chat",session_id="lesson",workspace_id=learner.wid),
                    schedule=CronSchedule(kind="every", every_seconds=60))
                saved = asdict(job)
                restored = CronService(store_path=path)
                current = Occurrence(restored.repository,restored.get_job(job.id))
                current.bind(parent)
                with capture() as nested:
                    nested.check()
                    learner.assign(True,tools={field:False if field=="exec_enabled" else []})
                    assert read() == (False if field=="exec_enabled" else set())
                    for lease in (nested,parent):
                        with pytest.raises(RuntimeError,match="access changed"):
                            lease.check()
            # A fresh execution has the new permissions, but cannot take over
            # the old schedule's recorded identity. No job or history edits.
            reopened = CronService(store_path=path)
            with capture() as fresh:
                fresh.check()
                with pytest.raises(RuntimeError,match="changed"):
                    Occurrence(reopened.repository,reopened.get_job(job.id)).bind(fresh)
            assert asdict(reopened.get_job(job.id)) == saved

    @pytest.mark.parametrize("layer", ["admin", "account", "workspace"])
    def test_native_layer_precedence_and_exact_draft(learner, layer):
        from deeptutor.services.skill import get_skill_service
        from deeptutor.services.workspace.context import workspace_context
        from deeptutor.services.workspace.resources import turn_resource_selection
        path = learner.admin
        if layer != "admin":
            path = write_skill(get_skill_service().root)
        if layer == "workspace":
            path = write_skill(learner.root)
        with workspace_context(learner.wid):
            version = guard.choice_version(NAME, layer)
            pick = dict(CHOICE, layer=layer, versionRef=version)
            snapshot = guard.capture_chat([NAME], [pick])
            assert BODY not in repr(snapshot) and str(path.parent) not in repr(snapshot)
            with turn_resource_selection(skills=[NAME]), guard.watch_chat(snapshot, [NAME]) as lease:
                assert BODY in resolve_runtime_skill(NAME).read_skill_file(NAME)
                if layer != "admin":
                    learner.assign(False)
                    lease.check()  # withdrawing a hidden grant cannot remove the effective copy
                path.write_text(TEXT.replace("description:", "always: true\ndescription:"), encoding="utf-8")
                with pytest.raises(RuntimeError, match="changed"):
                    lease.check()
            with pytest.raises(RuntimeError, match="changed"):
                guard.capture_chat([NAME], [pick])
            fresh = guard.choice_version(NAME, layer)
            assert fresh != version
            path.rename(path.with_suffix(".old"))
            with pytest.raises(RuntimeError, match="changed"):
                guard.capture_chat([NAME], [dict(pick, versionRef=fresh)])
            assert path.with_suffix(".old").exists()

    @pytest.mark.parametrize("change", ["assignment", "ceiling", "shadow", "other-workspace", "inherit-more"])
    def test_native_inheritance_rechecks_the_live_ceiling(learner, change):
        from deeptutor.services.workspace.context import workspace_context
        update = lambda skills: learner.service.update_workspace(learner.wid, resources={"skills": skills})
        update([NAME])
        with workspace_context(learner.wid):
            snapshot = guard.capture_chat([], None)
            assert set(snapshot[1]) == {NAME}
            with guard.watch_chat(snapshot, []) as lease:
                assert BODY in resolve_runtime_skill(NAME).read_skill_file(NAME)
                if change == "assignment":
                    learner.assign(False)
                elif change == "ceiling":
                    update([])
                    assert not guard.capture_chat([], None)[1]
                    with pytest.raises(RuntimeError, match="changed"):
                        guard.choice_version(NAME, "admin")
                elif change == "shadow":
                    write_skill(learner.root)
                elif change == "inherit-more":
                    other = learner.root / "other"
                    other.mkdir(parents=True, exist_ok=True)
                    (other / "SKILL.md").write_text(TEXT.replace(NAME, "other"))
                    lease.check()
                    update(None)
                else:
                    with workspace_context(""), pytest.raises(RuntimeError, match="changed"):
                        lease.check()
                    lease.check()
                    return
                with pytest.raises(RuntimeError, match="changed"):
                    lease.check()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("explicit", [True, False])
    @pytest.mark.parametrize("when", ["queue", "wait"])
    @pytest.mark.parametrize("change", ["unchanged", "unrelated", "grant", "workspace", "material",
                                         "teaching", "passage", "selection", "combined",
                                         "enabled_tools", "mcp_tools", "cli_apps", "exec_enabled", "reordered"])
    async def test_unscoped_client_rechecks_combined_access(learner, fake_orchestrator,
                                                             tmp_path, monkeypatch, when, change, explicit):
        from deeptutor.services.workspace.context import get_workspace_scope
        assert get_workspace_scope() is None
        selected = [NAME] if explicit else []
        replacement = [] if explicit else [NAME]
        material = "a"*16
        # Names only. No configured tool, external MCP server, application or
        # command is invoked. Read the actual native grant at both boundaries.
        permissions = {"enabled_tools":["study-a","study-b"], "mcp_tools":["study-server"],
                       "cli_apps":["reader"],"exec_enabled":True}
        tools = permissions if change in permissions or change=="reordered" else None
        learner.assign(True, reading=[material], tools=tools)
        workspace = learner.wid
        learner.service.update_workspace(workspace, resources={"skills": [NAME]})
        store = SQLiteSessionStore(tmp_path / "scoped.db")
        manager = TurnRuntimeManager(store)
        seen = []

        async def change_access(sid):
            if tools:
                update = dict(tools)
                if change == "reordered":
                    update["enabled_tools"] = list(reversed(update["enabled_tools"]))
                else:
                    update[change] = False if change=="exec_enabled" else []
                learner.assign(True, reading=[material], tools=update)
            if change in {"grant", "material", "teaching", "combined"}:
                learner.assign(change not in {"grant", "combined"},
                               reading=[] if change in {"material", "combined"} else [material],
                               teaching="13-15" if change in {"teaching", "combined"} else "9-12")
            if change in {"workspace", "combined"}:
                learner.service.update_workspace(workspace, resources={"skills": []})
            if change == "selection":
                await store.update_session_preferences(sid, {"skills": replacement})
            if change in {"passage", "combined"}:
                await store.update_session_preferences(sid, {"camus_passage": "c"*64})
            if change == "unrelated":
                await store.update_session_preferences(sid, {"unrelated": "kept"})

        async def noop(*args, **kwargs):
            pass

        async def handle(self, context):
            assert get_workspace_scope().workspace_id == workspace
            service = resolve_runtime_skill(NAME)
            assert BODY in service.read_skill_file(NAME)
            seen.append("start")
            if when == "wait":
                answer = await asyncio.wait_for(context.runtime.wait_for_user_reply(), 6)
                seen.append(answer["text"])
            for event in finish("Done"):
                yield event

        run = manager._run_turn
        async def dispatch(execution):
            if when == "queue":
                await change_access(execution.session_id)
            await run(execution)

        monkeypatch.setattr(manager, "_run_turn", dispatch)
        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        monkeypatch.setattr(TurnRuntimeManager, "_maybe_generate_session_title", noop)
        monkeypatch.setattr("deeptutor.services.llm.config.get_llm_config", lambda: SimpleNamespace())
        monkeypatch.setattr("deeptutor.services.memory.get_memory_store",
                            lambda: SimpleNamespace(read_l3_concat=lambda: "", emit=noop))
        # Isolate only provider selection. Real grants, material checks, the
        # teaching policy and native skill resolution remain in the path.
        monkeypatch.setattr("deeptutor.multi_user.model_access.apply_allowed_llm_selection", lambda v: v)
        monkeypatch.setattr("deeptutor.services.model_selection.apply_llm_selection_to_catalog", lambda *a: None)
        monkeypatch.setattr("deeptutor.services.model_selection.runtime.activate_llm_selection",
                            lambda _: (SimpleNamespace(), None))
        command = dict(content="Study", workspace_id=workspace, skills=selected, language="en",
                       llm_selection={"profile_id":"offline", "model_id":"fixture"},
                       capability="chat", reading_material_id=material)
        session, turn = await manager.start_turn(command)
        if when == "wait":
            execution = manager._executions[turn["id"]]
            for _ in range(500):
                if execution.awaiting_user_reply or execution.task.done():
                    break
                await asyncio.sleep(.01)
            if execution.awaiting_user_reply:
                await change_access(session["id"])
                assert await manager.submit_user_reply(turn["id"], "Continue")
        events = [event async for event in manager.subscribe_turn(turn["id"], after_seq=0)]
        detail = await store.get_session_with_messages(session["id"])
        assert detail["preferences"]["skills"] == (replacement if change == "selection" else selected)
        assert "_camus_" not in repr(detail) and "age_band" not in repr(detail)
        assert get_workspace_scope() is None
        assert "study-server" not in repr(detail) and "study-a" not in repr(detail)
        if change in {"unchanged", "unrelated", "reordered"}:
            assert seen == (["start", "Continue"] if when == "wait" else ["start"]), str(events)[-500:]
            assert (await store.get_turn(turn["id"]))["status"] == "completed"
        else:
            assert seen == (["start"] if when == "wait" else []), str(events)[-500:]
            assert (await store.get_turn(turn["id"]))["status"] != "completed"
            assert any(key in str(events) for key in ("access changed", "skill changed",
                "Resume this passage", "is not assigned")), str(events)[-500:]
        await manager.close()

    @pytest.mark.parametrize("selected", [[], [NAME]])
    def test_detached_worker_needs_original_decision(library, selected):
        with pytest.raises(RuntimeError, match="changed"), guard.watch_chat(None, selected):
            pytest.fail("A disconnected worker inferred a new selection")
        with guard.watch_chat(guard.capture_chat(selected, None), selected):
            assert BODY in resolve_runtime_skill(NAME).read_skill_file(NAME)

    def test_multiple_skills_grants_and_shadowing(library):
        path, service, sources = library
        second = path.parent.parent / "other"
        second.mkdir()
        (second / "SKILL.md").write_text(TEXT.replace(NAME, "other"), encoding="utf-8")
        selected = [NAME, "other"]
        other = {"id": "other", "layer": "account", "versionRef": None}
        snapshot = guard.capture_chat(selected, [CHOICE, other])
        with guard.watch_chat(snapshot, selected) as lease:
            assert BODY in service.read_skill_file("other")
            sources[0] = (service, {NAME}, "account")
            with pytest.raises(RuntimeError, match="changed"):
                lease.check()
            sources[0] = (service, None, "workspace")
            with pytest.raises(RuntimeError, match="changed"):
                lease.check()
        for malformed in [[CHOICE, CHOICE], [dict(CHOICE, id="absent")], [dict(CHOICE, grant=True)]]:
            with pytest.raises(RuntimeError, match="changed"):
                guard.capture_chat(selected, malformed)

    @pytest.mark.asyncio
    async def test_concurrent_turns_and_late_reads(library):
        path, service, sources = library
        from contextvars import copy_context
        independent = copy_context()
        old = guard.capture_chat([NAME], [CHOICE])
        assert BODY not in repr(old)
        with guard.watch_chat(old, [NAME]) as lease:
            assert BODY in await asyncio.to_thread(service.read_skill_file, NAME)
            path.write_text(TEXT + "Edit")
            with pytest.raises(RuntimeError, match="changed"):
                lease.check()
            current = guard.capture_chat([NAME], None)

            async def other():
                with guard.watch_chat(current, [NAME]):
                    assert "Edit" in service.read_skill_file(NAME)

            # A copied task is still a child. A separately admitted concurrent
            # turn has its own context and may select the new version.
            with pytest.raises(RuntimeError, match="changed"):
                await asyncio.create_task(other())
            await asyncio.create_task(other(), context=independent)
            with pytest.raises(RuntimeError, match="changed"):
                service.read_skill_file(NAME)
        assert "Edit" in service.read_skill_file(NAME)
        sources.clear()
        with pytest.raises(RuntimeError, match="changed"):
            with guard.watch_chat(current, [NAME]):
                pytest.fail("A revoked skill ran")

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["none", "edited", "revoked"])
    async def test_partner_retry_keeps_first_scope(partners_root, fake_orchestrator, monkeypatch, change):
        from deeptutor.core.stream import StreamEventType
        from tests.services.partners.scripts import event
        workspaces = get_content_workspace_service()
        workspace = workspaces.create_workspace("Study")
        path = write_skill(Path(workspace["path"]) / "skills")
        config = PartnerConfig(name="Ada", workspace_id=workspace["workspace_id"],
                               llm_selection={"profile_id": "p1", "model_id": "m1"},
                               backup_llm_selection={"profile_id": "p2", "model_id": "m2"})
        runner = _runner(partners_root, config)
        seen = []

        async def handle(self, context):
            seen.append(context.skills_manifest)
            if len(seen) == 1:
                if change == "edited":
                    path.write_text(TEXT + "Changed.")
                if change == "revoked":
                    workspaces.update_workspace(workspace["workspace_id"], resources={"skills": []})
                yield event(StreamEventType.ERROR, content="rate limited")
                yield event(StreamEventType.RESULT, metadata={"response": ""})
                yield event(StreamEventType.DONE)
            else:
                for output in finish("backup answer"):
                    yield output

        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        final = await runner.process_message(_msg(channel="telegram"))
        assert NAME in seen[0]
        if change == "none":
            assert len(seen) == 2 and final == "backup answer"
        else:
            assert len(seen) == 1 and "A selected skill changed" in final
        assert guard._active.get() is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", ["same", "queue-edit", "restart-edit", "torn", "new-message", "no-id", "scope",
                                      "queue-tools", "restart-tools", "restart-widen",
                                      "legacy-receipt", "reordered-tools"])
    @pytest.mark.parametrize(("channel", "field", "identifier"), [
        ("telegram", "message_id", 192),
        ("matrix", "event_id", "$private-event"),
        ("web", "client_submission_id", "private-submission"),
        ("slack", "slack", {"thread_ts":"parent", "event":{"ts":"505.001"}}),
        ("msteams", "msteams", {"activity_id":"activity", "conversation_id":"thread"}),
        ("mattermost", "mattermost", {"post_id":"first", "root_id":"thread"}),
    ])
    async def test_delivery(partners_root, fake_orchestrator, case, channel, field, identifier):
        from deeptutor.multi_user.paths import SYSTEM_ROOT
        service = get_content_workspace_service()
        workspace = service.create_workspace("Study")
        path = write_skill(Path(workspace["path"]) / "skills")
        config = PartnerConfig(name="Ada", workspace_id=workspace["workspace_id"])
        runner = _runner(partners_root, config)
        if case == "reordered-tools":
            config.mcp_tools = ["study", "archive"]
        msg = _msg(content="private question", channel=channel)
        if case != "no-id":
            msg.metadata[field] = identifier
        original = dict(msg.metadata)
        await runner.bus.publish_inbound(msg)
        assert msg.metadata == original
        if case != "no-id":
            receipt, = (SYSTEM_ROOT / "camus-skill-deliveries").iterdir()
            assert len(receipt.name) == 64 and len(receipt.read_bytes()) == 64
            assert int(receipt.name, 16) and int(receipt.read_bytes(), 16)
        msg = await runner.bus.consume_inbound()
        if case in {"queue-edit", "restart-edit", "new-message", "no-id"}:
            path.write_text(TEXT + "Changed.")
        if case == "torn":
            receipt.write_bytes(b"partial")
        if case == "scope":
            config = PartnerConfig(name="Ada", workspace_id=service.create_workspace("Other")["workspace_id"])
        if case in {"queue-tools","restart-tools"}:
            config.enabled_tools = []
        if case == "restart-widen":
            config.mcp_tools = None
        if case == "reordered-tools":
            config.mcp_tools.reverse()
        if case == "legacy-receipt":
            actor, (scope, pins), _ = msg._camus_delivery
            old = guard._digest(scope, actor, msg.session_key, sorted(pins.items()))[7:].encode()
            receipt.write_bytes(old)
        if case not in {"queue-edit", "queue-tools", "no-id"}:
            runner = _runner(partners_root, config)
            msg = _msg(content="private question", channel=channel)
            msg.metadata[field] = original[field]
            if case == "new-message":
                msg.metadata[field] = ({"thread_ts":"parent", "event":{"ts":"505.002"}} if field=="slack"
                                       else {"activity_id":"next", "conversation_id":"thread"} if field=="msteams"
                                       else {"post_id":"second", "root_id":"thread"} if field=="mattermost"
                                       else "next")
                previous = _msg(content="private question", channel=channel)
                previous.metadata.update(original)
                assert guard._delivery_key(runner, msg)
                assert guard._delivery_key(runner, msg) != guard._delivery_key(runner, previous)
        fake_orchestrator.script = finish("Done")
        result = await runner.process_message(msg)
        if case == "legacy-receipt":
            assert receipt.read_bytes() == old
        if case in {"same", "new-message", "reordered-tools"}:
            assert result == "Done" and len(fake_orchestrator.seen_contexts) == 1
        else:
            assert "A selected skill changed" in result and not fake_orchestrator.seen_contexts
        if case == "torn":
            assert receipt.read_bytes() == b"partial"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["narrow", "widen", "parent-edit", "parent-ended", "cancelled"])
    async def test_nested_reads_and_detached_children(library, change):
        from deeptutor.services.workspace.resources import turn_resource_selection
        path, service, sources = library
        sibling = path.parents[1] / "other" / "SKILL.md"
        sibling.parent.mkdir()
        sibling.write_text(TEXT.replace(NAME, "other"))
        selected = [NAME] if change == "widen" else [NAME, "other"]
        ready, release = asyncio.Event(), asyncio.Event()

        async def child():
            names = ["other"] if change == "widen" else [NAME]
            with turn_resource_selection(skills=names):
                with guard.watch_chat(guard.capture_chat(names, None), names):
                    ready.set()
                    try:
                        await release.wait()
                    except asyncio.CancelledError:
                        pass  # Even a late read in cleanup must be refused.
                    return await asyncio.to_thread(service.read_skill_file, names[0])

        with turn_resource_selection(skills=selected):
            with guard.watch_chat(guard.capture_chat(selected, None), selected):
                task = asyncio.create_task(child())
                if change == "widen":
                    release.set()
                    with pytest.raises(RuntimeError, match="changed"):
                        await task
                    return
                await asyncio.wait_for(ready.wait(), 3)
                if change == "parent-edit":
                    sibling.write_text(TEXT.replace(NAME, "other") + "Changed.")
                if change == "cancelled":
                    task.cancel()
                if change != "parent-ended":
                    release.set()
                    if change == "narrow":
                        assert BODY in await task
                    else:
                        with pytest.raises(RuntimeError, match="changed"):
                            await task
                    return
        release.set()
        with pytest.raises(RuntimeError, match="changed"):
            await task

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["cancel", "edit", "disable", "stop", "once", "repeat"])
    async def test_schedule_interruption(partners_root, tmp_path, change):
        from dataclasses import asdict
        from deeptutor.services.cron.service import CronService, CronOwner, CronSchedule
        db = tmp_path / "jobs.sqlite3"
        ready, cleaned, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def handle(job):
            try:
                ready.set()
                await release.wait()
                return "ok", None
            finally:
                cleaned.set()

        service = CronService(store_path=db, on_job=handle)
        other = CronService(store_path=db)
        job = service.add_job(name="Study", message="private study", owner=CronOwner(kind="chat"),
                              schedule=CronSchedule(kind="every", every_seconds=60),
                              delete_after_run=change == "once")
        old = asdict(job)
        task = asyncio.create_task(service._run_job(job))
        await asyncio.wait_for(ready.wait(), 3)
        if change == "cancel":
            assert not other.cancel_job(job.id, owner_key="other")
            assert other.cancel_job(job.id, owner_key=job.owner.key)
        elif change in ("edit", "disable"):
            other.repository.upsert({**old, "message": "replacement", "enabled": change == "edit"})
        elif change == "stop":
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert cleaned.is_set() and asdict(other.get_job(job.id)) == old
            return
        else:
            release.set()
        await asyncio.wait_for(task, 4)
        assert cleaned.is_set()
        saved = CronService(store_path=db).get_job(job.id)
        if change in ("once", "cancel"):
            assert saved is None
        elif change == "repeat":
            assert saved.state.last_status == "ok" and len(saved.state.run_history) == 1
        else:
            assert saved.message == "replacement" and not saved.state.run_history
            assert saved.enabled == (change == "edit")

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["ok", "revoked", "edited", "reselected", "passage", "restart",
                                        "unavailable", "bound", "withdraw", "cancel", "next", "update", "before", "interrupted-save", "admitted", "published"])
    async def test_chat_reminder(partners_root, tmp_path, library, monkeypatch, change):
        from deeptutor.services.cron import executor
        from deeptutor.services.cron.service import CronService, CronOwner, CronSchedule
        from deeptutor.services.session.turns.executor import TurnExecutor
        path, service, sources = library
        store = SQLiteSessionStore(tmp_path / "sessions.sqlite3")
        sid = (await store.create_session(title="Scheduled study"))["id"]
        prefs = {"skills": [NAME], "untouched": "kept"}
        if change in ("bound", "unavailable", "withdraw"):
            prefs["camus_skill_chat"] = {"bindings": [{"status": "active"}]}
        if change == "passage":
            prefs["camus_passage"] = "a" * 64
        await store.update_session_preferences(sid, prefs)
        monkeypatch.setattr("deeptutor.services.session.get_sqlite_session_store", lambda: store)
        db = tmp_path / "jobs.sqlite3"
        cron = CronService(store_path=db, on_job=executor.execute_job)
        def add():
            return cron.add_job(name="Study", message="private study", owner=CronOwner(kind="chat", session_id=sid),
                                schedule=CronSchedule(kind="every", every_seconds=60))
        if change in ("before", "admitted"):
            with guard.watch_chat(guard.capture_chat([NAME], None), [NAME],
                                  guard.policy_stamp(), guard.session_stamp(prefs)):
                job = add()
            if change == "before":
                path.write_text(TEXT + "Changed before first run.")
        else:
            job = add()
        seen, notifications, checks = [], [], []

        async def check(store, session_id, turn, pin=None, *, schedule_id):
            assert session_id == sid and schedule_id == job.id and turn.startswith("cron-")
            assert pin == ("p" if checks else None)
            checks.append(turn)
            if seen and change == "withdraw":
                raise RuntimeError("withdrawn")
            return "p"

        async def extend(store, session_id, manifest):
            return manifest + " kept"

        if change in ("bound", "withdraw"):
            monkeypatch.setattr(TurnExecutor, "camus_check_skill_job", staticmethod(check), raising=False)
            monkeypatch.setattr(TurnExecutor, "skill_manifest_extension", staticmethod(extend), raising=False)

        async def notify(job, text):
            notifications.append(text)
            if change == "published":
                raise asyncio.CancelledError

        async def execute(context):
            seen.append(context.skills_manifest)
            assert NAME in context.skills_manifest
            assert BODY in service.read_skill_file(NAME)
            if change == "edited":
                path.write_text(TEXT + "Changed.")
            if change == "reselected":
                await store.update_session_preferences(sid, {"skills": []})
            if change == "revoked":
                sources.clear()
            if change == "cancel":
                CronService(store_path=db).cancel_job(job.id)
            if change == "restart":
                raise asyncio.CancelledError
            for event in finish("Scheduled answer"):
                yield event

        monkeypatch.setattr(executor, "_maybe_send_desktop_notification", notify)
        monkeypatch.setattr("deeptutor.runtime.turn_engine.get_turn_engine",
                            lambda: SimpleNamespace(execute=execute))
        if change == "interrupted-save":
            native_append = SQLiteSessionStore._add_message_sync
            def interrupted(self, session, role, *args, **kwargs):
                if role == "assistant":
                    raise OSError("synthetic write interruption")
                return native_append(self, session, role, *args, **kwargs)
            monkeypatch.setattr(SQLiteSessionStore, "_add_message_sync", interrupted)
        if change in ("restart", "published"):
            with pytest.raises(asyncio.CancelledError):
                await cron._run_job(job)
            if change == "restart":
                path.write_text(TEXT + "Changed.")
            cron = CronService(store_path=db, on_job=executor.execute_job)
        await cron._run_job(cron.get_job(job.id))
        if change in ("next", "update"):
            if change == "update":
                path.write_text(TEXT + "New selection.")
            await cron._run_job(cron.get_job(job.id))
        count = 2 if change == "next" else int(change in ("ok", "bound", "update", "admitted", "published"))
        assert len(seen) == (0 if change in ("passage", "unavailable", "before") else max(1, count))
        assert notifications == ["Scheduled answer"] * count
        if change == "published":
            assert cron.get_job(job.id).state.last_status == "ok"
        if change == "bound":
            assert len(checks) >= 3 and len(set(checks)) == 1 and " kept" in seen[0]
        detail = await store.get_session_with_messages(sid)
        assert detail["preferences"]["untouched"] == "kept"
        assert len(detail["messages"]) == 2 * count
        assert guard._active.get() is guard._occurrence.get() is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["ok", "cancel", "edit", "permission", "later", "uncertain", "published", "tools"])
    async def test_partner_reminder(partners_root, fake_orchestrator, tmp_path, monkeypatch, change):
        from deeptutor.services.cron import executor
        from deeptutor.services.cron.service import CronService, CronOwner, CronSchedule
        workspaces = get_content_workspace_service()
        workspace = workspaces.create_workspace("Study")
        path = write_skill(Path(workspace["path"]) / "skills")
        config = PartnerConfig(name="Ada", workspace_id=workspace["workspace_id"])
        runner = _runner(partners_root, config)
        instance = SimpleNamespace(runner=runner, running=True)
        manager = SimpleNamespace(get_partner=lambda partner: instance)
        monkeypatch.setattr("deeptutor.services.partners.get_partner_manager", lambda: manager)
        monkeypatch.setattr("deeptutor.modules.catalog.require_module", lambda name: None)
        db = tmp_path / "jobs.sqlite3"
        cron = CronService(store_path=db, on_job=executor.execute_job)
        owner = CronOwner(kind="partner", partner_id="ada", channel="telegram", chat_id="group",
                          channel_meta={"message_id": 19})
        job = cron.add_job(name="Practice", message="Review", owner=owner,
                           schedule=CronSchedule(kind="every", every_seconds=60))
        sent, seen = [], []

        async def send(message):
            sent.append(message.content)
            if change == "uncertain":
                raise asyncio.CancelledError

        async def handle(self, context):
            seen.append(context.skills_manifest)
            if change == "edit":
                path.write_text(TEXT + "new instructions")
            elif change == "cancel":
                CronService(store_path=db).cancel_job(job.id)
            elif change == "permission":
                workspaces.update_workspace(workspace["workspace_id"], resources={"skills": []})
            for event in finish("Partner answer"):
                yield event

        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        monkeypatch.setattr(runner.bus, "publish_outbound", send)
        if change in ("uncertain", "published"):
            from deeptutor.services.camus_skill_schedule import Occurrence
            def stop(*args):
                raise asyncio.CancelledError
            with monkeypatch.context() as context:
                context.setattr(Occurrence, "finish", stop)
                with pytest.raises(asyncio.CancelledError):
                    await cron._run_job(job)
            cron = CronService(store_path=db, on_job=executor.execute_job)
            job = cron.get_job(job.id)
        await cron._run_job(job)
        if change == "uncertain":
            assert "Delivery uncertain" in cron.get_job(job.id).state.last_error
        if change in ("later", "tools"):
            if change == "later":
                path.write_text(TEXT + "changed")
            else:
                config.builtin_tools = []
                cron = CronService(store_path=db, on_job=executor.execute_job)
            await cron._run_job(cron.get_job(job.id))
        assert len(seen) == 1 and NAME in seen[0]
        if change in ("ok", "later", "uncertain", "published", "tools"):
            assert sent == ["Partner answer"]
        else:
            assert not sent
        if change == "cancel":
            assert cron.get_job(job.id) is None
        else:
            assert cron.get_job(job.id).state.last_status == ("ok" if change in ("ok", "published") else "error")

    @pytest.mark.asyncio
    async def test_unstable_delivery_metadata_is_not_a_message_id():
        runner = SimpleNamespace(partner_id="ada")
        for channel, metadata in (
            ("slack", {"slack":{"thread_ts":"shared", "event":{"thread_ts":"shared"}}}),
            ("msteams", {"msteams":{"conversation_id":"topic"}}),
            ("mattermost", {"mattermost":{"root_id":"topic"}}),
            ("dingtalk", {"sender_name":"sender", "conversation_type":"group"}),
            ("email", {"uid":"17", "message_id":""}),
            ("telegram", {"_cron_job_id":"recurring", "message_id":19}),
            ("web", {"client_submission_id":True}),
        ):
            msg = _msg(channel=channel)
            msg.metadata.update(metadata)
            assert guard._delivery_key(runner, msg) is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize("network", [
        "telegram","slack","mattermost","feishu","napcat","whatsapp","zulip","discord",
        "matrix","mochat","dingtalk","msteams","qq","weixin","wecom","email",
    ])
    async def test_ordinary_inbound_turn_needs_no_private_writer(
            partners_root, fake_orchestrator, monkeypatch, network):
        import httpx
        from deeptutor.partners.channels.registry import discover_channel_names

        def unexpected(*args, **kwargs):
            pytest.fail("An ordinary inbound question attempted private coaching or saving")

        assert network in discover_channel_names()
        monkeypatch.setattr(httpx.Client, "post", unexpected)
        runner = _runner(partners_root, PartnerConfig(name="Ada"))
        fake_orchestrator.script = finish("Ordinary answer")
        question = _msg(content="Help me study", channel=network)
        await runner.bus.publish_inbound(question)
        inbound = await runner.bus.consume_inbound()
        assert await runner.process_message(inbound) == "Ordinary answer"
        assert not getattr(inbound, "_camus_coach", None)
        assert len(fake_orchestrator.seen_contexts) == 1

    @pytest.mark.asyncio
    async def test_native_manager_installs_observers_for_each_new_channel_bus(partners_root,monkeypatch):
        from deeptutor.services.partners.manager import PartnerManager
        from deeptutor.partners.bus.queue import MessageBus
        from deeptutor.services.camus_skill_channels import event_for, bind_origin
        manager = PartnerManager()
        monkeypatch.setattr(manager,"_rehome_shared_channel_state",lambda:None)
        config = PartnerConfig(name="Seminar",channels={
            name:{"enabled":True,"allow_from":["student"]} for name in ("qq","wecom","msteams","dingtalk")
        })
        received = []
        for current in ("1","1","0"):
            monkeypatch.setenv("CAMUS_LOCAL_WORKSPACE", current)
            bus = MessageBus()
            async def accept(msg):
                bind_origin(bus,msg)
                received.append(event_for(msg))
            bus.publish_inbound = accept
            live = manager._build_channel_manager(config,bus,partner_id="seminar")
            assert set(live.channels) == set(config.channels)
            assert all(getattr(adapter,"_camus_observed",False) == (current=="1")
                       for adapter in live.channels.values())
            await live.channels["qq"]._on_message(SimpleNamespace(id="qq-private",content="Hello",
                author=SimpleNamespace(id="student")),is_group=False)
        assert received == [("qq-private",),("qq-private",),None]

    @pytest.mark.asyncio
    async def test_channel_defaults_are_not_direct_message_evidence(monkeypatch):
        from deeptutor.services.camus_skill_channels import observe_channels, bind_origin, event_for, _ding
        from deeptutor.partners.bus.queue import MessageBus
        from deeptutor.partners.channels.msteams import MSTeamsChannel
        from deeptutor.partners.channels.qq import QQChannel
        from deeptutor.partners.channels.wecom import WecomChannel
        from unittest.mock import AsyncMock
        config = {"allow_from":["*"], "enabled":True}
        bus, other = MessageBus(), MessageBus()
        received = []
        async def inbound(msg):
            bind_origin(other,msg)
            assert event_for(msg) is None
            bind_origin(bus,msg)
            received.append((msg.content,event_for(msg)))
        bus.publish_inbound = inbound
        teams = MSTeamsChannel(config,bus)
        monkeypatch.setattr(teams,"_save_refs_locked",lambda:None)
        monkeypatch.setattr(teams,"_validate_inbound_auth",AsyncMock())
        qq, wecom = QQChannel(config,bus), WecomChannel(config,bus)
        observe_channels(SimpleNamespace(channels=dict(msteams=teams,qq=qq,wecom=wecom)))
        activity = {"type":"message","serviceUrl":"https://smba.trafficmanager.net/amer/",
            "id":"event-91","from":{"aadObjectId":"student","id":"senderid"},
            "recipient":{"id":"bot"},"conversation":{"id":"direct"},
            "channelData":{"tenant":{"id":"tenant-id"}},"text":"Question"}
        await teams._validate_inbound_auth("fixture",activity)
        await teams._handle_activity(activity)  # default personal
        activity["conversation"]["conversationType"]="personal"
        await teams._handle_activity(activity)  # no successful callback for this delivery
        await teams._validate_inbound_auth("fixture",activity)
        activity["from"]["aadObjectId"]="another"
        await teams._handle_activity(activity)
        teams.config.validate_inbound_auth=False
        await teams._validate_inbound_auth("fixture",activity)
        await teams._handle_activity(activity)
        await qq._on_message(SimpleNamespace(id="qq-event",content="Question",author=SimpleNamespace(id="student")))
        await qq._on_message(SimpleNamespace(id="qq-group",content="Question",group_openid="group",
                                             author=SimpleNamespace(id="student")),is_group=False)
        frame={"from":{"userid":"student"},"chatid":"student","text":{"content":"Question"}}
        await wecom._process_message({"body":dict(frame,msgid="wc")},"text")
        await wecom._process_message({"body":dict(frame,chattype="single",sendertime="1")},"text")
        assert received == [("Question",None)] * 8
        data = dict(msgId="ding",conversationType="2",conversationId="group",senderStaffId="student",msgtype="text")
        assert _ding(SimpleNamespace(data=data)) is None
        await asyncio.gather(*(qq._on_message(SimpleNamespace(id=str(i),content=str(i),
            author=SimpleNamespace(id="student")),is_group=False) for i in range(10)))
        assert sorted(received[8:]) == [(str(i),(str(i),)) for i in range(10)]

    @pytest.mark.asyncio
    async def test_ambiguous_native_envelopes_keep_ordinary_delivery_only(partners_root, fake_orchestrator, monkeypatch):
        import httpx
        from unittest.mock import AsyncMock
        from deeptutor.partners.channels import discord, email, mochat, weixin
        try:
            from deeptutor.partners.channels.matrix import MatrixChannel
        except ImportError as error:
            if "Matrix dependencies not installed" not in str(error):
                raise
            # The offline image lacks the optional Matrix SDK and renderer.
            # Exercise only native room policy and text-to-bus conversion.
            # Do not install a substitute adapter into the channel registry.
            import runpy, sys
            from types import ModuleType
            nio = ModuleType("nio")
            for name in ("AsyncClient AsyncClientConfig DownloadError InviteEvent JoinError MatrixRoom "
                         "MemoryDownloadResponse RoomEncryptedMedia RoomMessage RoomMessageMedia RoomMessageText "
                         "RoomSendError RoomTypingError SyncError UploadError").split():
                setattr(nio,name,type(name,(),{}))
            with monkeypatch.context() as optional:
                optional.setitem(sys.modules,"nio",nio)
                optional.setitem(sys.modules,"nh3",SimpleNamespace(Cleaner=lambda **kw:None))
                optional.setitem(sys.modules,"mistune",SimpleNamespace(create_markdown=lambda **kw:None))
                MatrixChannel = runpy.run_module("deeptutor.partners.channels.matrix")["MatrixChannel"]
        from deeptutor.services.camus_skill_channels import event_for

        runner = _runner(partners_root,PartnerConfig(name="Seminar"))
        bus = runner.bus
        cfg = {"enabled":True,"allow_from":["*"]}
        alias = "@cs-save-qq-"+"3"*20+" Review"
        def unexpected(*args, **kwargs):
            pytest.fail("A message without a verified audience reached a private worker")
        monkeypatch.setattr(httpx.Client,"post",unexpected)
        monkeypatch.setattr(fake_orchestrator,"handle",unexpected)
        async def receive(channel):
            item = await asyncio.wait_for(bus.consume_inbound(),timeout=1)
            assert item.channel == channel and item.content == alias
            assert event_for(item) is None
            assert await runner.process_message(item) == guard._STOP
            return item.metadata

        # No guild, a two-member room and a group-less session are each
        # insufficient to establish the private audience of a submission.
        chat = discord.DiscordChannel(cfg,bus)
        monkeypatch.setattr(chat,"_start_typing",AsyncMock())
        await chat._handle_message_create(dict(author=dict(id="student"),channel_id="direct",content=alias,id="91"))
        assert (await receive("discord"))["guild_id"] is None
        room = MatrixChannel(cfg,bus)
        monkeypatch.setattr(room,"_start_typing_keepalive",AsyncMock())
        await room._on_message(SimpleNamespace(member_count=2,room_id="room"),
                               SimpleNamespace(sender="student",body=alias,event_id="91",source={}))
        assert (await receive("matrix"))["event_id"] == "91"
        panel = mochat.MochatChannel(cfg,bus)
        await panel._process_inbound_event("direct",dict(payload=dict(author="student",
            messageId="91",content=alias)),"session")
        assert (await receive("mochat"))["buffered_count"] == 1
        # A generated event ID and a From header do not establish identity.
        mobile = weixin.WeixinChannel(cfg,bus)
        monkeypatch.setattr(mobile,"_start_typing",AsyncMock())
        await mobile._process_message(dict(from_user_id="student",create_time_ms=12,
            item_list=[dict(type=weixin.ITEM_TEXT,text_item=dict(text=alias))]))
        assert (await receive("weixin"))["message_id"] == "student_12"
        mailbox = email.EmailChannel(dict(cfg,consent_granted=True),bus)
        monkeypatch.setattr(mailbox,"_validate_config",lambda:True)
        def local_mail():
            mailbox._running = False
            return [dict(sender="student@example.invalid",message_id="91",content=alias,metadata={"message_id":"91"})]
        monkeypatch.setattr(mailbox,"_fetch_new_messages",local_mail)
        monkeypatch.setattr(email,"asyncio",SimpleNamespace(to_thread=asyncio.to_thread,sleep=AsyncMock()))
        await asyncio.wait_for(mailbox.start(),timeout=2)
        assert (await receive("email"))["message_id"] == "91"

    @pytest.mark.asyncio
    async def test_unassigned_native_destinations_cannot_inherit_a_private_writer(
            partners_root, fake_orchestrator, monkeypatch):
        import httpx
        from deeptutor.partners.channels.registry import discover_channel_names
        from deeptutor.multi_user.context import get_current_user

        # No channel startup or optional platform imports. Every discovered
        # transport outside the reviewed set must refuse an existing alias.
        runner = _runner(partners_root, PartnerConfig(name="Ada"))
        def unexpected(*args, **kwargs):
            pytest.fail("An unassigned destination reached a worker or publisher")
        monkeypatch.setattr(httpx.Client, "post", unexpected)
        monkeypatch.setattr(fake_orchestrator, "handle", unexpected)
        direct = {"telegram","slack","mattermost","feishu","napcat","whatsapp","zulip","msteams","wecom","qq","dingtalk"}
        discovered = set(discover_channel_names())
        assert direct <= discovered
        others = discovered - direct
        assert {"discord","matrix","email"} <= others
        for channel in sorted(others):
            for prefix in ("save","save-card", *("save-"+ch for ch in sorted(direct)),
                           *("save-card-"+ch for ch in sorted(direct))):
                msg = _msg("@cs-"+prefix+"-"+"4"*20+" Help",channel=channel)
                msg.actor = get_current_user()
                assert await runner.process_message(msg) == guard._STOP, (channel,prefix)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("network", ["telegram","slack","mattermost","feishu","napcat","whatsapp","zulip","msteams","wecom","qq","dingtalk"])
    @pytest.mark.parametrize("case", ["save","failed-write","write-revoked","channel","group","unlinked",
                                      "wrong-chat","web-prefix","missing-event","ambiguous-event","unlink","relink","channel-save",
                                      "outbound","late-unlink","queued-relink","cancel-write","error-write","linked-write","linked-cancel",
                                      "linked-withdraw","other-channel","linked-other-channel","card:linked-other-channel","event-change",
                                      "card:linked-write","card:linked-cancel","card:linked-withdraw",
                                      "card:save","card:write-revoked","card:cancel-write","card:error-write"])
    async def test_partner_restricted_workers(partners_root, fake_orchestrator, monkeypatch, case, network):
        import httpx
        from deeptutor.multi_user.context import get_current_user
        from deeptutor.services.partners import links, interaction
        from deeptutor.multi_user import identity
        actor = get_current_user()
        runner = _runner(partners_root, PartnerConfig(name="Ada"))
        card = case.startswith("card:")
        case = case.removeprefix("card:")
        writing = case in ("save","failed-write","write-revoked","cancel-write","error-write")
        saving, web = writing or case == "channel-save", writing or case == "web-prefix"
        channel = ("slack" if network != "slack" else "telegram") if case in ("other-channel","linked-other-channel") else network
        prefix = "save" if saving else ("save-" if case.startswith("linked-") else "") + channel
        if card:
            prefix = prefix.replace("save","save-card",1)
        alias = "cs-" + prefix + "-" + "4"*20
        msg = _msg("@"+alias+" Help", channel="web" if web else network)
        msg.sender_id = "web" if web else "42|student"
        msg.chat_id = "46" if case == "wrong-chat" else "42"
        msg.metadata.update(user_id=42, is_group=case == "group", message_id=91)
        if case == "missing-event":
            del msg.metadata["message_id"]
        if not web and network == "telegram" and case in (
                "linked-write","linked-withdraw","linked-cancel","outbound","late-unlink","queued-relink",
                "linked-other-channel"):
            from datetime import datetime, timezone
            from telegram import Chat, Message, Update, User
            from deeptutor.partners.channels.telegram import TelegramChannel
            from deeptutor.partners.bus.queue import MessageBus
            bus = MessageBus()
            channel_input = TelegramChannel({"allow_from":["42"],"enabled":True},bus)
            # Exercise the actual inbound adapter. Keep typing and transport offline.
            monkeypatch.setattr(channel_input,"_start_typing",lambda chat_id:None)
            user = User(id=42,first_name="Student",username="student",is_bot=False)
            telegram_message = Message(message_id=91,date=datetime.now(timezone.utc),from_user=user,
                                       chat=Chat(id=42,type="private"),text=msg.content)
            await channel_input._on_message(Update(1,message=telegram_message),None)
            msg = await asyncio.wait_for(bus.consume_inbound(),timeout=1)
            assert msg.channel == network and msg.content == "@"+alias+" Help"
        if not web and network != "telegram":
            msg.sender_id, msg.chat_id = "student", "direct"
            if network in ("feishu","napcat","whatsapp","zulip","msteams","wecom","qq","dingtalk"):
                # Feed the exact native adapter, including group DM and identity evidence.
                from deeptutor.partners.bus.queue import MessageBus
                from unittest.mock import AsyncMock
                bus = MessageBus()
                config = {"allow_from":["*"], "enabled":True}
                if network in ("msteams","wecom","qq","dingtalk"):
                    from deeptutor.services.camus_skill_channels import observe_channels, bind_origin
                    if case == "linked-write":
                        # Through the real runner bus with the link already in place.
                        record = identity.save_user("learner", "fixture", "admin")
                        actor = interaction.actor_for_account(record["id"])
                        code = links.issue_link_code(runner.partner_id, actor.id)
                        assert links.redeem_link_code(runner.partner_id, code.code, channel=network,
                                                      sender_id="student") == actor.id
                        bus = runner.bus
                    else:
                        publish = bus.publish_inbound
                        async def inbound(item):
                            bind_origin(bus,item)
                            await publish(item)
                        bus.publish_inbound = inbound

                    def observe(adapter):
                        manager = SimpleNamespace(channels={network:adapter})
                        observe_channels(manager)
                        observe_channels(manager)
                        return adapter

                    if network == "msteams":
                        from deeptutor.partners.channels.msteams import MSTeamsChannel
                        adapter = MSTeamsChannel(config,bus)
                        monkeypatch.setattr(adapter,"_save_refs_locked",lambda:None)
                        monkeypatch.setattr(adapter,"_validate_inbound_auth",AsyncMock())
                        observe(adapter)
                        activity = {"type":"message","serviceUrl":"https://smba.trafficmanager.net/amer/",
                            "id":"event-91","from":{"aadObjectId":"student","id":"senderid"},
                            "recipient":{"id":"bot"},"conversation":{"id":"direct","conversationType":"personal"},
                            "channelData":{"tenant":{"id":"tenant-id"}},"text":msg.content}
                        await adapter._validate_inbound_auth("fixture",activity)
                        await adapter._handle_activity(activity)
                    elif network == "wecom":
                        from deeptutor.partners.channels.wecom import WecomChannel
                        await observe(WecomChannel(config,bus))._process_message({"body":{
                            "msgid":"wc123","from":{"userid":"student"},"chattype":"single",
                            "chatid":"student","text":{"content":msg.content}}},"text")
                    elif network == "qq":
                        from deeptutor.partners.channels.qq import QQChannel
                        await observe(QQChannel(config,bus))._on_message(SimpleNamespace(
                            id="qq-event",content=msg.content,author=SimpleNamespace(id="student")),is_group=False)
                    else:
                        from deeptutor.partners.channels import dingtalk as ding
                        def parse(data):
                            return SimpleNamespace(text=SimpleNamespace(content=data["text"]["content"]),
                                sender_staff_id=data["senderStaffId"],sender_nick="Learner")
                        monkeypatch.setattr(ding,"ChatbotMessage",SimpleNamespace(from_dict=parse),raising=False)
                        monkeypatch.setattr(ding,"AckMessage",SimpleNamespace(STATUS_OK=200),raising=False)
                        handler = ding.NanobotDingTalkHandler(observe(ding.DingTalkChannel(config,bus)))
                        await handler.process(SimpleNamespace(data=dict(msgId="ding-event",msgtype="text",
                            conversationType="1",conversationId="direct",senderStaffId="student",
                            text={"content":msg.content})))
                elif network == "feishu":
                    from deeptutor.partners.channels.feishu import FeishuChannel
                    adapter = FeishuChannel(config, bus)
                    monkeypatch.setattr(adapter, "_add_reaction", AsyncMock())
                    message = SimpleNamespace(message_id="om_012345", chat_type="p2p", chat_id="oc_0123",
                        content=json.dumps({"text":msg.content}), message_type="text")
                    sender = SimpleNamespace(sender_type="user", sender_id=SimpleNamespace(open_id="ou_012345"))
                    await adapter._on_message(SimpleNamespace(event=SimpleNamespace(message=message,sender=sender)))
                elif network == "napcat":
                    from deeptutor.partners.channels.napcat import NapcatChannel
                    await NapcatChannel(config, bus)._on_message(
                        dict(message_id=91, user_id=42, message_type="private",message=msg.content))
                elif network == "whatsapp":
                    from deeptutor.partners.channels.whatsapp import WhatsAppChannel
                    await WhatsAppChannel(config, bus)._handle_bridge_message(json.dumps(
                        dict(type="message",id="ABC123",sender="42@lid",content=msg.content,isGroup=False)))
                else:
                    from deeptutor.partners.channels.zulip import ZulipChannel
                    adapter = ZulipChannel(config, bus)
                    adapter._loop = asyncio.get_running_loop()
                    monkeypatch.setattr(adapter, "_start_typing_async", AsyncMock())
                    adapter._on_message(dict(type="private",id=91,sender_id=42,content=msg.content,
                        display_recipient=[{"id":42},{"id":81}]))
                msg = await asyncio.wait_for(bus.consume_inbound(),timeout=1)
                assert msg.channel == network and msg.content == "@"+alias+" Help"
                if case=="group":
                    if network=="zulip":
                        msg.metadata["display_recipient"].append({"id":84})
                    elif network=="feishu":
                        msg.metadata["chat_type"]="group"
                    else:
                        msg.metadata["is_group"]=True
                elif case=="wrong-chat":
                    msg.chat_id = "other"
                elif case=="missing-event":
                    if network == "msteams":
                        del msg.metadata["msteams"]["activity_id"]
                    elif network == "dingtalk":
                        del msg._camus_origin
                    else:
                        del msg.metadata["message_id"]
            elif network == "slack":
                event = dict(user="other" if case == "wrong-chat" else msg.sender_id, channel=msg.chat_id,
                             type="message",channel_type="im",ts="" if case=="missing-event" else "1234.560000")
                msg.metadata = dict(slack=dict(event=event,channel_type="channel" if case=="group" else "im"))
            else:
                msg.metadata = dict(mattermost=dict(channel_type="G" if case=="group" else "D",
                                                    post_id=None if case=="missing-event" else "f"*26))
                if case=="wrong-chat":
                    msg.metadata["message_id"] = "ambiguous"
            if network in ("slack","mattermost") and case in (
                    "linked-write","linked-withdraw","linked-cancel","outbound","late-unlink","queued-relink","linked-other-channel"):
                # Exercise the actual inbound adapters without starting any
                # client. Capture their envelopes exactly as the bus sees them.
                from deeptutor.partners.bus.queue import MessageBus
                from unittest.mock import AsyncMock
                bus = MessageBus()
                config = {"allow_from":[msg.sender_id], "enabled":True}
                if network == "slack":
                    from deeptutor.partners.channels.slack import SlackChannel
                    socket = AsyncMock()
                    request = SimpleNamespace(type="events_api",envelope_id="sample",
                        payload={"event":{**event, "text":msg.content}})
                    await SlackChannel(config,bus)._on_socket_request(socket, request)
                    socket.send_socket_mode_response.assert_awaited_once()
                else:
                    from deeptutor.partners.channels.mattermost import MattermostChannel
                    post = dict(id="f"*26,user_id=msg.sender_id,channel_id=msg.chat_id,message=msg.content)
                    await MattermostChannel(config,bus)._handle_posted({"channel_type":"D","post":json.dumps(post)})
                msg = await asyncio.wait_for(bus.consume_inbound(),timeout=1)
                assert msg.channel == network and msg.content == "@"+alias+" Help"
        if case == "ambiguous-event":
            msg.metadata["event_id"] = "conflicting"
        def link():
            code = links.issue_link_code(runner.partner_id, actor.id)
            assert links.redeem_link_code(runner.partner_id, code.code, channel=network,
                                          sender_id=msg.sender_id) == actor.id
        if case == "linked-write" and network in ("msteams","wecom","qq","dingtalk"):
            assert msg._camus_origin and msg._camus_delivery
        elif not web and case != "unlinked":
            record = identity.save_user("learner", "fixture", "admin")
            actor = interaction.actor_for_account(record["id"])
            link()
            msg.actor = None
        else:
            msg.actor = actor
        monkeypatch.setenv("GATEWAY_INTERNAL_SECRET","test-reader")
        writes, calls = [], []
        def request(client, path, *, headers, json):
            assert headers == {"X-Camus-Reader":"test-reader"}
            code = 200
            if path == "/internal/skills/partner-answer":
                assert runner._store_for(msg).conversation_history(msg.session_key)
                writes.append(json)
                code = 409 if case == "failed-write" else 200
                value = {"saved":True}
            else:
                assert path == "/internal/skills/instructions/partner"
                assert json == {"owner":actor.username, "ids":[alias]}
                if case in ("write-revoked","linked-withdraw") and calls:
                    code = 409
                value = [dict(id=alias,versionRef="sha256:"+"4"*64,body="Ask.")]
            return httpx.Response(code, request=httpx.Request("POST","http://gateway"), json=value)
        async def handle(self, context):
            assert "Ask." in context.skills_manifest
            calls.append(1)
            if case in ("cancel-write","linked-cancel"):
                raise asyncio.CancelledError
            if case == "error-write":
                raise RuntimeError("Simulated model error")
            if case == "event-change":
                if network in ("telegram","napcat","zulip"):
                    msg.metadata["message_id"] += 1
                elif network == "msteams":
                    msg.metadata["msteams"]["activity_id"] = "changed"
                elif network == "dingtalk":
                    msg.metadata["message_id"] = "different"
                elif network in ("feishu","whatsapp","qq","wecom"):
                    msg.metadata["message_id"] += "2"
                elif network=="slack":
                    msg.metadata["slack"]["event"]["ts"] = "4321.987654"
                else:
                    msg.metadata["mattermost"]["post_id"] = "c"*26
            if case in ("unlink","relink"):
                links.remove_link(runner.partner_id, actor.id, links.link_key(network, msg.sender_id))
                if case == "relink":
                    link()
                # An adapter may still be inside a model turn when the account
                # is disconnected. Do not start a tool for that old sender.
                from deeptutor.runtime.registry.tool_registry import ToolRegistry
                registry = ToolRegistry()
                registry.register(tool_fixture("web_search", calls))
                with pytest.raises(RuntimeError):
                    await registry.execute("web_search")
                calls.append("withdrawn")
            for item in finish("One answer"):
                yield item
        monkeypatch.setattr(httpx.Client, "post", request)
        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        guard.stage_delivery(runner, msg)
        if case in ("cancel-write","linked-cancel"):
            with pytest.raises(asyncio.CancelledError):
                await runner.process_message(msg)
            assert not writes and not runner._store_for(msg).conversation_history(msg.session_key)
            return
        if case == "error-write":
            assert "Simulated model error" in await runner.process_message(msg)
            assert not writes
            return
        if case in ("outbound","late-unlink","queued-relink"):
            published = []
            async def send(frame):
                published.append(frame.content)
            async def mirror(inbound, frame):
                if case == "late-unlink" and frame["type"] == "done":
                    links.remove_link(runner.partner_id, actor.id, links.link_key(network, msg.sender_id))
            monkeypatch.setattr(runner.bus, "publish_outbound", send)
            runner.on_channel_activity = mirror
            if case == "queued-relink":
                links.remove_link(runner.partner_id, actor.id, links.link_key(network, msg.sender_id))
                link()
            await runner._handle_inbound(msg)
            assert ("One answer" in str(published)) == (case == "outbound")
            assert bool(calls) == (case != "queued-relink")
            assert not writes
            return
        answer = await runner.process_message(msg)
        if case in ("save","failed-write","linked-write"):
            row, = writes
            assert len(row["run"]) == 64 and row == dict(owner=actor.username,id=alias,run=row["run"],text="One answer")
            assert answer.startswith("One answer") and ("saved items" in answer) == (case=="failed-write")
        else:
            assert not writes
            assert answer == ("One answer" if case == "channel" else guard._STOP)
        if case in ("unlink","relink"):
            assert calls == [1,"withdrawn"]
        assert bool(calls) == (case in ("save","failed-write","write-revoked","channel","unlink","relink",
                                       "event-change","linked-write","linked-withdraw"))

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["none","queued","stream","missing","channel","group","shared",
                                         "changed","offline","actor","revoked","ordinary","empty","dispatch","cancel"])
    async def test_partner_direct_approval(partners_root, fake_orchestrator, monkeypatch, change):
        import httpx
        from deeptutor.multi_user.context import get_current_user
        from deeptutor.services.partners.runtime import PartnerTurnOptions
        actor = get_current_user()
        alias = "cs-coach-" + "7"*20
        content = "@" + alias + " Help me learn"
        if change == "ordinary":
            content = "@another-partner Hi"
        if change == "empty":
            content = "@" + alias
        msg = _msg(content, channel="web" if change != "channel" else "telegram")
        msg.sender_id = "web"
        msg.actor = actor if change != "actor" else None
        workspace = get_content_workspace_service().create_workspace("Study") if change == "shared" else None
        config = PartnerConfig(name="Ada", workspace_id=workspace["workspace_id"] if workspace else "")
        runner = _runner(partners_root, config)
        monkeypatch.setenv("GATEWAY_INTERNAL_SECRET", "test-reader")
        calls, attempts = [], []
        def request(client, path, *, headers, json):
            assert path == "/internal/skills/instructions/partner"
            assert headers == {"X-Camus-Reader":"test-reader"}
            assert json == {"owner":actor.username, "ids":[alias]}
            calls.append(alias)
            if change == "offline":
                raise httpx.ConnectError("offline")
            deny = (change == "missing" or (change == "revoked" and attempts)
                    or (change == "dispatch" and len(calls) > 1))
            body = "changed" if change == "changed" and attempts else "Teach with questions."
            return httpx.Response(409 if deny else 200, request=httpx.Request("POST","http://gateway"),
                json=[dict(id=alias,versionRef="sha256:"+"7"*64,body=body)])
        async def handle(self, context):
            attempts.append(context.skills_manifest)
            if change == "cancel":
                raise asyncio.CancelledError()
            assert context.user_message == content
            if change == "stream":
                msg.chat_id = "elsewhere"
            for item in finish("Done"):
                yield item
        monkeypatch.setattr(httpx.Client, "post", request)
        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        guard.stage_delivery(runner, msg)
        if change == "queued":
            msg.content = "@" + "cs-coach-" + "6"*20 + " Help"
        options = PartnerTurnOptions(group_id="group") if change == "group" else None
        if change == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await runner.process_message(msg, options=options)
            assert not runner._store_for(msg).conversation_history(msg.session_key)
            assert guard._active.get() is None
            return
        answer = await runner.process_message(msg, options=options)
        if change in {"ordinary","none"}:
            assert answer == "Done"
            assert ("Teach with questions." in attempts[0]) == (change == "none")
            history = runner._store_for(msg).conversation_history(msg.session_key)
            assert "Teach with questions." not in str(history) and content in str(history)
        else:
            assert answer == guard._STOP
            assert not runner._store_for(msg).conversation_history(msg.session_key)
        assert bool(attempts) == (change in {"ordinary","none","stream","changed","revoked"})
        assert bool(calls) == (change in {"none","stream","missing","changed","offline","revoked","dispatch"})
        assert guard._active.get() is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize("change", ["none", "queued", "stream", "callback", "route", "final"])
    async def test_partner_delivery_boundaries(partners_root, fake_orchestrator, monkeypatch, change):
        from deeptutor.core.stream import StreamEventType
        from tests.services.partners.scripts import event
        workspace = get_content_workspace_service().create_workspace("Study")
        path = write_skill(Path(workspace["path"]) / "skills")
        runner = _runner(partners_root, PartnerConfig(name="Ada", workspace_id=workspace["workspace_id"]))
        msg = _msg(channel="telegram")
        # A buffered final can still be stopped after the activity mirror.
        # A token already streamed before withdrawal cannot be recalled.
        msg.metadata["_wants_stream"] = change != "final"
        guard.stage_delivery(runner, msg)
        published, activity = [], []
        async def send(frame):
            published.append(frame.content)
        async def mirror(inbound, frame):
            activity.append(str(frame))
            if change == "callback" and "trace fragment" in str(frame):
                path.write_text(TEXT + "Changed.")
            if change == "final" and frame["type"] == "done":
                path.write_text(TEXT + "Changed.")
        async def handle(self, context):
            if change == "stream":
                path.write_text(TEXT + "Changed.")
            if change == "route":
                msg.chat_id = "another-room"
            yield event(StreamEventType.CONTENT, content="trace fragment", metadata={"call_id":"c"})
            for item in finish("final answer"):
                yield item
        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        monkeypatch.setattr(runner.bus, "publish_outbound", send)
        runner.on_channel_activity = mirror
        if change == "queued":
            path.write_text(TEXT + "Changed.")
        await runner._handle_inbound(msg)
        if change in {"queued", "stream", "route"}:
            assert "trace fragment" not in str(activity)
        if change == "none":
            assert "trace fragment" in published
        else:
            assert "trace fragment" not in published
        assert ("final answer" in str(published)) == (change == "none")
        assert guard._active.get() is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize("channel", ["web", "web_group", "telegram", "feishu"])
    @pytest.mark.parametrize("shared", [False, True])
    async def test_bound_agent(partners_root, fake_orchestrator, monkeypatch, channel, shared):
        workspace = get_content_workspace_service().create_workspace("Study") if shared else None
        config = PartnerConfig(name="Ada", workspace_id=workspace["workspace_id"] if shared else "")
        runner = _runner(partners_root, config)
        with partner_content_context("ada", config):
            from deeptutor.services.skill import get_skill_service
            root = Path(workspace["path"]) / "skills" if shared else get_skill_service().root
            path = write_skill(root)
        seen = []

        async def handle(self, context):
            service = resolve_runtime_skill(NAME)
            assert NAME in context.skills_manifest and BODY in service.read_skill_file(NAME)
            path.write_text(TEXT + "Unreviewed edit")
            with pytest.raises(RuntimeError, match="changed"):
                await asyncio.to_thread(service.read_skill_file, NAME)
            seen.append(service.root)
            for event in finish("Done"):
                yield event

        monkeypatch.setattr(fake_orchestrator, "handle", handle)
        await runner.process_message(_msg(channel=channel))
        assert seen == [root]
        assert guard._active.get() is None
