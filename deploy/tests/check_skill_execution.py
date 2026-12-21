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
        subprocess.run(["docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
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
    @pytest.mark.parametrize("change", ["none", "queued", "edited", "withdrawn", "shadow", "paused", "resume"])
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
        if change == "queued":
            assert not seen and "A selected skill changed" in str(events)
        elif change == "paused":
            assert len(seen) == 2 and "A selected skill changed" in str(events)
        elif change == "resume":
            assert len(seen) == 3 and seen[-1] == "Continue"
        else:
            assert len(seen) == 2 and NAME in seen[0] and BODY in seen[1], str(events)[-500:]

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

            await asyncio.create_task(other())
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
