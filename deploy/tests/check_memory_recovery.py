"""Two isolated native Memory jobs. Synthetic chats only, no server or model."""
from pathlib import Path
import os
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


async def interrupted_chat(directory, adapters, phase):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import patch, AsyncMock
    from deeptutor.services.session._turn_runtime_shared import _TurnExecution
    from deeptutor.services.session.sqlite_store import SQLiteSessionStore
    from deeptutor.services.session.turn_runtime import TurnRuntimeManager
    from deeptutor.services.session.turns import TurnExecutor, TurnRequestPreparer

    sys.path.insert(0,str(ROOT/"services/native-engine"))
    import source_chat
    store = SQLiteSessionStore(directory/"synthetic"/"sessions.sqlite3")
    manager = TurnRuntimeManager(store=store,turn_engine=SimpleNamespace())
    sid, handle = "isolated-chat", "e"*64
    if phase=="first":
        await store.create_session(session_id=sid)
        assert not await manager.source_execution_extension(
            _TurnExecution("ordinary",sid,"chat",{}))
        assert await store.update_session_preferences(sid,{"camus_passage":handle})
    else:
        assert (await store.get_session(sid))["preferences"]["camus_passage"]==handle
        assert not await store.get_messages(sid)
        assert not await store.get_active_turn(sid)
    text = {"session_id":sid, "content":"private question", "skills":["other"]}
    for queued in (text,dict(text,_camus_passage=handle)):
        try:
            await manager.source_execution_extension(_TurnExecution("queued",sid,"chat",queued))
        except RuntimeError as err:
            assert "Camus Station" in str(err)
        else:
            raise AssertionError("Unconfigured worker admitted a restricted turn")
    try:
        manager.restrict_turn(text,handle,None)
    except RuntimeError as err:
        assert "Camus Station" in str(err)
    else:
        raise AssertionError("Unconfigured admission did not refuse")

    TurnExecutor.source_execution_extension = source_chat.execute
    TurnRequestPreparer.restrict_turn = staticmethod(source_chat.restrict_turn)
    async def start():
        _, row = await manager.start_turn(dict(text, language="en", auto_route=False,
            tools=["search"], mcp=["web"], memory_references=["profile"], knowledge_bases=["other"]))
        execution = manager._executions[row["id"]]
        for field in ("skills","mcp","tools","knowledge_bases","memory_references","auto_route"):
            assert not execution.payload.get(field), field
        return row,execution.task

    if phase=="first":
        started = asyncio.Event()
        async def hold(*_):
            started.set()
            await asyncio.Event().wait()

        with patch.object(source_chat,"ask",new=hold):
            row,task = await start()
            async with asyncio.timeout(12):
                await asyncio.wait([asyncio.create_task(started.wait()),task],return_when=asyncio.FIRST_COMPLETED)
                if not started.is_set():
                    await task
                    raise AssertionError("Native turn ended before reaching the source handler")
                assert await manager.cancel_turn(row["id"])
                await asyncio.gather(task,return_exceptions=True)
        assert not await store.get_messages(sid)
        assert (await store.get_turn(row["id"]))["status"] in ("canceled","cancelled")
    else:
        # A recovered passage keeps the saved selection without executing it.
        # A policy change during generation must not land an answer in history.
        from deeptutor.multi_user import learning_access
        saved = {"skills":["existing"], "camus_skill_versions":{"previous":"kept"}}
        assert await store.update_session_preferences(sid, saved)
        with patch.dict(os.environ, {"CAMUS_LOCAL_WORKSPACE":"1"}), patch.object(
                learning_access, "current_learning_policy", return_value=None) as policy:
            async def restrict_while_away(*args):
                policy.return_value = {"allowed_capabilities":["immersive_reading"]}
                return "no longer allowed"

            with patch.object(source_chat, "ask", new=AsyncMock(side_effect=restrict_while_away)) as ask:
                row, task = await start()
                await task
                ask.assert_awaited_once_with(handle, sid, "private question")
            assert (await store.get_turn(row["id"]))["status"] != "completed"
            assert not await store.get_messages(sid)
            prefs = (await store.get_session(sid))["preferences"]
            assert all(prefs.get(k)==v for k,v in saved.items()) and prefs["camus_passage"]==handle
        with patch.object(source_chat,"ask",new=AsyncMock(return_value="private answer")) as ask:
            row,task = await start()
            await task
            ask.assert_awaited_once_with(handle,sid,"private question")
        assert (await store.get_turn(row["id"]))["status"]=="completed"
        messages = await store.get_messages(sid)
        assert [m["content"] for m in messages]==["private question","private answer"]
        assert await store.update_session_preferences(sid,{"camus_passage":None})
        adapters._iter_chat_dbs = lambda: [("",store.db_path)]
        assert not adapters.read_chat_entities() and not adapters.read_stamps("chat")
        assert await store.get_messages(sid)==messages
    await manager.close()
    print("PASS",phase,"native turn lifecycle and standalone admission")


def worker(phase):
    # Load exactly the two modules that the private image copies into the
    # native package, without editing that package or touching an installation.
    import importlib.util
    from types import SimpleNamespace
    directory = Path.cwd()
    files = directory/"hooks/memory/snapshot"

    class Packaged:
        @staticmethod
        def find_spec(fullname, path=None, target=None):
            if fullname in ("deeptutor.services.camus_skill_guard",
                            "deeptutor.services.skill.service",
                            "deeptutor.services.partners.runtime"):
                file = (directory/"hooks").joinpath(*fullname.split(".")[2:]).with_suffix(".py")
                return importlib.util.spec_from_file_location(fullname, file)
            if fullname in ("deeptutor.services.session.turns.executor",
                            "deeptutor.services.session.turns.request_preparer"):
                file = directory/"hooks/session/turns"/(fullname.split(".")[-1]+".py")
                return importlib.util.spec_from_file_location(fullname,file)
            if fullname in ("deeptutor.services.memory.snapshot.adapters",
                            "deeptutor.services.memory.snapshot.camus_source_memory"):
                return importlib.util.spec_from_file_location(
                    fullname, files/(fullname.split(".")[-1]+".py"))

    sys.meta_path.insert(0, Packaged)
    sys.path.insert(0, str(ROOT/"upstream/deeptutor"))
    from deeptutor.services.memory import memory_path_service_override, snapshot
    from deeptutor.services.memory.consolidator.references import render_traces_for_concat
    from deeptutor.services.memory.snapshot import adapters
    from deeptutor.services.memory.snapshot.adapters import read_chat_entities, probe_chat_entities
    assert "source_chat" not in sys.modules and "camus_tutor" not in sys.modules
    assert Path(adapters.__file__).resolve().parent == files
    history = directory/"history.sqlite3"
    legacy = directory/"legacy.sqlite3"
    adapters._iter_chat_dbs = lambda: [("ws:math:",history), ("",legacy)]
    profiles = SimpleNamespace(get_memory_dir=lambda: directory/"memory")
    with memory_path_service_override(profiles):
        rows = snapshot.read_snapshot("chat")
        stamps = snapshot.read_stamps("chat")
        assert rows == read_chat_entities() and stamps == probe_chat_entities()
        assert [(r.id,r.label,r.ts,r.fingerprint) for r in rows] == [
            (r.id,r.label,r.ts,r.fingerprint) for r in stamps]
        assert {r.id for r in rows} == {"ws:math:mixed","ws:math:normal","legacy"}
        mixed = next(r for r in rows if r.id=="ws:math:mixed")
        assert mixed.label=="Chat" and mixed.metadata["message_count"]==2
        assert mixed.content=="### user\nprior\n\n### assistant\nafter"
        prompt = render_traces_for_concat(rows, surface="chat")
        assert "ordinary" in prompt and "historic" in prompt and "private" not in prompt
        changes = snapshot.refresh_snapshot("chat")
        assert len(changes)==(3 if phase=="first" else 0)
        assert not snapshot.pending_changes("chat",rows)
        for f in (directory/"memory").rglob("*"):
            if f.is_file():
                assert b"private" not in f.read_bytes()
    print("PASS", phase, "native Memory projection, stamps, refresh, L2 input")
    import asyncio
    asyncio.run(interrupted_chat(directory, adapters, phase))


def contracts(folder):
    # Partner fixtures use literal ':' filenames. Use the actual Linux runtime
    # filesystem and compare every test with its tracked source before pytest.
    from check_native_rag_pipeline import IMAGE
    from prepare_continuous_context import guard_local_desktop_storage
    import hashlib
    guard_local_desktop_storage()
    names = ("snapshot_adapters", "snapshot_probes", "snapshot_connection_lifetime",
             "snapshot_workspace_aggregation", "recall", "partner_archive_snapshot",
             "partner_snapshot_records", "store", "document", "dedup_source_refs")
    paths = [f"tests/services/memory/test_{name}.py" for name in names]
    paths.extend(f"tests/api/test_{name}.py" for name in (
        "memory_router_contract", "memory_resolver", "mastery_path_reviews", "mastery_path_turn_cancellation"))
    paths.extend(f"tests/capabilities/test_mastery_{name}.py" for name in (
        "profile_continuity", "bounded_memory", "memory_route", "reviewed_revision",
        "semantic_assessment", "source_assistance", "history_sharing"))
    paths.extend(f"tests/multi_user/test_{name}.py" for name in ("learner_profile", "learning_records_isolation"))
    expected = {}
    for path in paths:
        data = (ROOT/"upstream/deeptutor"/path).read_text(encoding="utf-8")
        expected[path] = hashlib.sha256(data.encode()).hexdigest()
    mounts = []
    for path in (folder/"hooks").rglob("*.py"):
        target = "/native-tests/deeptutor/services/" + path.relative_to(folder/"hooks").as_posix()
        mounts.extend(["--mount", f"type=bind,source={path},target={target},readonly"])
    check = f"expected = {expected!r}"+"""
import hashlib, pathlib, pytest
for path, digest in expected.items():
    text = pathlib.Path(path).read_text(encoding="utf-8")
    assert hashlib.sha256(text.encode()).hexdigest()==digest, path
from deeptutor.services.memory.snapshot import adapters
assert adapters.read_chat_entities.__module__.endswith(".camus_source_memory")
raise SystemExit(pytest.main(["-q","-rs","-p","no:cacheprovider","--tb=short",*expected]))
"""
    subprocess.run(["docker","run","--rm","--pull=never","--network=none","--read-only",
                    "--log-driver=none","--cap-drop=ALL","--security-opt=no-new-privileges:true",
                    "--tmpfs","/tmp:rw,noexec,nosuid,size=256m",
                    "--tmpfs","/native-tests/data:rw,noexec,nosuid,size=128m,mode=1777",
                    *mounts,"-e","HOME=/tmp","-e","PYTHONDONTWRITEBYTECODE=1",
                    "-i","--entrypoint","python",IMAGE,"-B","-"],
                   input=check.encode(),timeout=120,check=True)


def main():
    sys.path.insert(0, str(ROOT/"deploy"))
    from source_hooks import chat_hooks
    with tempfile.TemporaryDirectory(dir=ROOT/".phase0-artifacts",prefix="memory-worker-") as work:
        folder = Path(work)
        chat_hooks(folder/"hooks")
        for legacy in (False,True):
            path = folder/("legacy.sqlite3" if legacy else "history.sqlite3")
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE sessions (id,title,updated_at)")
            if legacy:
                db.executescript("""
                    CREATE TABLE messages(session_id,id,role,content,created_at);
                    INSERT INTO sessions VALUES('legacy','Historic',12);
                    INSERT INTO messages VALUES('legacy',1,'user','historic',12);
                """)
            else:
                db.executescript("""
                    CREATE TABLE messages(session_id,id,role,content,created_at,metadata_json);
                    INSERT INTO sessions VALUES('mixed','private title',16),('normal','Ordinary',18),
                        ('only','private question',17),('invalid','private',19);
                    INSERT INTO messages VALUES('mixed',1,'user','prior',10,'{}'),
                        ('mixed',2,'user','private question',11,'{"camus_source_turn":true}'),
                        ('mixed',3,'assistant','private answer',12,'{"camus_source_turn":true}'),
                        ('mixed',4,'assistant','after',13,'{}'),
                        ('only',5,'user','private passage',14,'{"camus_source_turn":true}'),
                        ('normal',6,'assistant','ordinary',15,NULL),
                        ('invalid',7,'assistant','private',16,'invalid'),
                        ('invalid',8,'assistant','private',17,'{"camus_source_turn":null}');
                """)
            db.close()
        originals = {path:path.read_bytes() for path in folder.glob("*.sqlite3")}
        env = {k:v for k,v in os.environ.items() if k.upper() in {
            "PATH","SYSTEMROOT","WINDIR","COMSPEC","PATHEXT","SYSTEMDRIVE","PROGRAMFILES"}}
        env.update({k:work for k in ("TEMP","TMP","HOME","APPDATA","LOCALAPPDATA","USERPROFILE")})
        env["DEEPTUTOR_HOME"] = work
        for phase in ("first","replacement"):
            subprocess.run([sys.executable,"-I","-B",str(Path(__file__).resolve()),phase],
                           cwd=folder,env=env,check=True,timeout=70)
            assert all(p.read_bytes()==original for p,original in originals.items())
        if "--native-contracts" in sys.argv:
            contracts(folder)


if __name__=="__main__":
    if sys.argv[1:] in (["first"], ["replacement"]):
        worker(sys.argv[1])
    else:
        main()
