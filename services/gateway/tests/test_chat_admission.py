"""Exercise the admission policy without importing the full native learning runtime."""
import asyncio
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

spec = importlib.util.spec_from_file_location(
    "source_chat", Path(__file__).resolve().parents[2]/"native-engine/source_chat.py")
chat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chat)
memory_spec = importlib.util.spec_from_file_location(
    "source_memory", Path(spec.origin).with_name("source_memory.py"))
memory = importlib.util.module_from_spec(memory_spec)
memory_spec.loader.exec_module(memory)


class Admission(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.handle = "d"*64
        self.payload = dict(session_id="question", workspace_id="", content="What happened?")
        self.native = SimpleNamespace(StreamEvent=SimpleNamespace,
                                      StreamEventType=SimpleNamespace(CONTENT="content", DONE="done"))
        modules = patch.dict(sys.modules, {"deeptutor.core.stream":self.native})
        modules.start()
        self.addCleanup(modules.stop)
        self.store = SimpleNamespace(get_session=AsyncMock(), add_message=AsyncMock(side_effect=["q","a"]),
                                     link_turn_message=AsyncMock())
        self.store.get_session.return_value = {"preferences":{chat.KEY:self.handle}}
        self.manager = SimpleNamespace(store=self.store, _publish_live_event=AsyncMock(),
            _flush_buffered_events=AsyncMock(), _transition_execution=AsyncMock(return_value=True))
        self.turn = SimpleNamespace(session_id="question",turn_id="turn",capability="chat",
            lease_lost=False,payload=dict(self.payload,_camus_passage=self.handle))

    def test_partial_runtime_cannot_advertise_binding(self):
        class Supported:
            def start_turn(self):
                return self.restrict_turn()
            def _run_turn(self):
                return getattr(self,"source_execution_extension",None)
            def _collect(self):
                return self.preferences.get("camus_passage")
        from functools import wraps
        class Wrapped(Supported):
            @wraps(Supported.start_turn)
            def start_turn(self):
                return super().start_turn()
        self.assertTrue(chat.supports_binding(Wrapped, Supported, Supported))
        for index in range(3):
            modules = [Supported]*3
            modules[index] = object()
            self.assertFalse(chat.supports_binding(*modules))

    def test_account_memory_projection_retains_unrestricted_history(self):
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"history.sqlite3"
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE sessions(id,title,updated_at);
                CREATE TABLE messages(session_id,id,role,content,created_at,metadata_json);
                INSERT INTO sessions VALUES('s','Study',15);
                INSERT INTO messages VALUES('s',1,'user','old',1,'{}');
                INSERT INTO messages VALUES('s',2,'user','ask',2,'{"camus_source_turn":true}');
                INSERT INTO messages VALUES('s',3,'assistant','excerpt',3,'{"camus_source_turn":true}');
                INSERT INTO messages VALUES('s',4,'user','new',4,'{"other":true}');
            """)
            db.close()
            adapters = SimpleNamespace(Entity=SimpleNamespace,_iso=str,_sha1=lambda *args:args,
                                       _iter_chat_dbs=lambda:[("ws:math:",path)])
            data = path.read_bytes()
            row, = memory.memory_chats(adapters)
            self.assertEqual(row.label, "Chat")
            self.assertEqual(row.id,"ws:math:s")
            self.assertEqual(row.metadata,dict(session_id="s",workspace_id="math",message_count=2))
            self.assertEqual(row.content,"### user\nold\n\n### user\nnew")
            self.assertEqual(row.fingerprint,(4,15))
            self.assertEqual(data,path.read_bytes())

    def test_scoped_text_has_no_native_agent_context(self):
        request = dict(self.payload, auto_route=True, persona="secret", skills=["call"], mcp=["web"],
                       tools=["save"], memory_references=["m"], config={"messages":["history"]},
                       knowledge_bases=["other"], partner_group_references=["agent"])
        cleaned = chat.restrict(request,self.handle)
        self.assertEqual(self.payload["content"],cleaned["content"])
        self.assertTrue(cleaned["preserve_session_preferences"])
        self.assertFalse(cleaned["auto_route"])
        for key in ("tools","skills","mcp","config","memory_references","knowledge_bases",
                    "partner_group_references","persona"):
            self.assertFalse(cleaned.get(key))
        for key in ("regenerate","attachments","side_chat_context","reading_material_id","tool_choice"):
            with self.assertRaises(RuntimeError):
                chat.restrict({**self.payload,key:True},self.handle)
        with self.assertRaises(RuntimeError):
            chat.restrict(dict(self.payload,capability="research"),self.handle)

    def test_bound_route_refuses_side_effects_before_preparing_a_turn(self):
        for replacement, config in [(17,{}),(None,{"linked_task_ids":["other"]})]:
            with self.assertRaises(RuntimeError):
                chat.restrict_turn(dict(self.payload,config=config),self.handle,replacement)
        clean, config, route = chat.restrict_turn(dict(self.payload,config={"untrusted":"value"}),self.handle,None)
        self.assertEqual(clean["_camus_passage"],self.handle)
        self.assertEqual(clean["tools"],[])
        self.assertFalse(route)
        self.assertEqual(config,{})

    async def test_unbound_falls_through_only_if_still_unbound(self):
        self.turn.payload = self.payload
        with self.assertRaises(RuntimeError):
            await chat.execute(self.manager,self.turn)
        self.store.get_session.return_value = {"preferences":{}}
        self.assertFalse(await chat.execute(self.manager,self.turn))
        self.store.add_message.assert_not_called()

    async def test_completed_turn_retains_native_message_ids(self):
        with patch.object(chat,"ask",new=AsyncMock(return_value="checked")) as ask:
            self.assertTrue(await chat.execute(self.manager,self.turn))
            ask.assert_awaited_once_with(self.handle,"question","What happened?")
        self.store.link_turn_message.assert_awaited_once_with("turn","a")
        events = [args.args[-1] for args in self.manager._publish_live_event.await_args_list]
        self.assertEqual([e.type for e in events],["content","done"])
        self.assertEqual(events[-1].metadata,
                         {"status":"completed","user_message_id":"q","assistant_message_id":"a"})

    async def test_source_change_after_answer_does_not_save_or_stream(self):
        self.store.get_session.side_effect = [{"preferences":{chat.KEY:self.handle}},{"preferences":{}}]
        with patch.object(chat,"ask",new=AsyncMock(return_value="stale")):
            with self.assertRaises(RuntimeError):
                await chat.execute(self.manager,self.turn)
        self.store.add_message.assert_not_called()
        self.manager._publish_live_event.assert_not_called()

    async def test_stopped_or_replaced_chat_worker_cannot_deliver(self):
        for state in ("lease_lost", "shutdown_requested"):
            setattr(self.turn,state,True)
            with patch.object(chat,"ask",new=AsyncMock()) as ask:
                with self.assertRaises(asyncio.CancelledError):
                    await chat.execute(self.manager,self.turn)
                ask.assert_not_called()
            setattr(self.turn,state,False)

        def stop_after_question(*args, **kwargs):
            self.turn.lease_lost = True
            return "q"

        self.store.add_message.side_effect = stop_after_question
        with patch.object(chat,"ask",new=AsyncMock(return_value="checked")):
            with self.assertRaises(asyncio.CancelledError):
                await chat.execute(self.manager,self.turn)
        self.store.add_message.assert_awaited_once()
        self.assertEqual(self.store.add_message.await_args.kwargs["metadata"],{"camus_source_turn":True})
        self.manager._publish_live_event.assert_not_called()

    async def test_failed_assistant_link_never_publishes_success(self):
        self.store.link_turn_message.return_value = False
        with patch.object(chat,"ask",new=AsyncMock(return_value="checked")):
            with self.assertRaises(asyncio.CancelledError):
                await chat.execute(self.manager,self.turn)
        self.manager._publish_live_event.assert_not_called()

    async def test_cancelled_turn_has_no_model_fallback(self):
        with patch.object(chat,"ask",new=AsyncMock(side_effect=asyncio.CancelledError)):
            with self.assertRaises(asyncio.CancelledError):
                await chat.execute(self.manager,self.turn)
        self.store.add_message.assert_not_called()
        self.manager._publish_live_event.assert_not_called()
