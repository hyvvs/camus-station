"""Exercise native collaboration boundaries in an offline, disposable image."""
import asyncio
import json
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from deeptutor.services.partners import runtime
from deeptutor.services.partners.sessions import PartnerSessionStore
from deeptutor.services.partner_groups.manager import LiveGroupTurn, PartnerGroupManager
from deeptutor.services.partner_groups.models import GroupMessage
from deeptutor.services.partner_groups.store import GroupTranscriptStore

from teaching_privacy import install, shared


TEXT = "Discuss a field named learner_profile without changing the quote."
PRIVATE = "PRIVATE-TEACHING-ONLY"
META = {
    "message_thread_id": 37,
    "message_id": "original-id",
    "extension": {
        "learner_profile": {"general": PRIVATE}, "source": "page 421",
        "nested": [{"reviewRevision": 3, "recommendations": False, "history": PRIVATE},
                   {"window": PRIVATE, "now": 99, "since": 88, "available": True},
                   {"accessRevision": 4, "paused": False, "enabled": True, "subject": PRIVATE},
                   {"revision": 8, "assignments": {}, "updated": None, "general": {}, "subjects": {"a": PRIVATE}}],
        "teachingObservations": [PRIVATE],
        "learnerProfilePrompt": PRIVATE,
    },
}
ORIGINAL = json.dumps(META)


def check(value):
    assert PRIVATE not in json.dumps(value, default=str)


async def main(root):
    install()
    install()
    assert shared(META)["extension"] == {"source": "page 421", "nested": [None] * 4}
    assert shared({"learner_profile": TEXT}) == {"learner_profile": TEXT}
    check(runtime._format_tool_hint("lookup", {"query": "figure", "learner_profile": {"id": PRIVATE}}))

    live = LiveGroupTurn()
    subscribed = live.subscribe()
    frame = {"type": "partner_message", "message": {"content": TEXT, "trace": META}}
    await live.emit(frame)
    for reader in (subscribed, live.subscribe()):
        event = reader.get_nowait()
        check(event)
        assert event["message"]["content"] == TEXT
        assert event["message"]["trace"]["message_thread_id"] == 37
    assert PRIVATE in str(frame)

    group_dir = root / "group"
    group_dir.mkdir()
    transcript = GroupTranscriptStore(group_dir)
    transcript.append(GroupMessage("id", "turn", "default", "partner", TEXT, "pilot", "Pilot",
                                   "2026-10-25T00:00:00", events=[frame]))
    group = object.__new__(PartnerGroupManager)
    group._require = lambda key: SimpleNamespace(group_id=key)
    group.store = SimpleNamespace(group_dir=lambda key: group_dir)
    visible = group.history("team", "default")
    check(visible)
    assert visible[0]["content"] == TEXT and visible[0]["events"]
    assert PRIVATE in str(transcript.messages("default")[0].events)

    bus = runtime.MessageBus()
    activity = []

    async def observe(msg, event):
        activity.append((msg.metadata, event))

    runner = runtime.PartnerRunner("pilot", SimpleNamespace(name="Pilot", workspace_id=""),
                                   bus, on_channel_activity=observe)
    store = PartnerSessionStore(root / "transcript")
    incoming = runtime.InboundMessage("telegram", "sender", "room", TEXT, metadata=META)
    await bus.publish_inbound(incoming)
    msg = await bus.consume_inbound()
    check(msg.metadata)
    assert msg.content == incoming.content and msg.session_key == incoming.session_key
    store.append(msg.session_key, "user", TEXT, metadata=META, events=[frame],
                 attachments=[{"name":"diagram.svg", "detail":META}])
    for records in (store.messages(msg.session_key), store.messages_page(msg.session_key)["messages"],
                    store.merged_messages(), store.conversation_history(msg.session_key),
                    store.model_history(msg.session_key)):
        check(records)
        assert TEXT in str(records)
    assert PRIVATE in str(store._read_records(msg.session_key))
    assert "diagram.svg" in str(store.messages(msg.session_key))
    # The native replay prefers its full model cache to the displayed
    # exchange. Preserve the role order, original tool protocol and source.
    from deeptutor.services.session.model_history import MODEL_TURN_KEY, MODEL_TURN_VERSION
    route = {"provider": "fixture", "model": "offline"}
    call = {"id":"lookup-1", "type":"function", "function":{"name":"lookup", "arguments":'{"page":421}'}}
    cached = [
        {"role":"user", "content":TEXT},
        {"role":"assistant", "content":None, "tool_calls":[call]},
        {"role":"tool", "tool_call_id":"lookup-1", "content":"page 421"},
        {"role":"assistant", "content":[{"type":"text", "text":"from model cache", "extension":META}]},
    ]
    store.append(msg.session_key, "assistant", "public answer", metadata={
        MODEL_TURN_KEY:{"version":MODEL_TURN_VERSION, "messages":cached, "route":route}})
    reopened = PartnerSessionStore(root / "transcript")
    previous = reopened.previous_model_turn(msg.session_key)
    check(previous)
    assert previous["route"] == route
    for target in (route, dict(route, model="other")):
        replay = reopened.model_history(msg.session_key, target)
        check(replay)
        assert replay[0:3] == cached[0:3]
        assert replay[3]["content"][0]["text"] == "from model cache"
    assert PRIVATE in str(reopened._read_records(msg.session_key)[-1])
    runner._identify = lambda msg: None
    runner._store_for = lambda msg: store
    runner._attachments_from_media = lambda media: ([], [])
    runner._source_manifest_from_records = lambda *a, **k: ("", {})
    runner._build_skills_manifest = lambda: "Public skill"
    runner._list_kb_names = lambda: []
    runner._resolved_enabled_tools = lambda: []
    runner._resolved_builtin_tools = lambda: []
    runner._language = lambda: "en"
    options = runtime.PartnerTurnOptions(group_name="Study", group_id="team",
        group_members=({"name": "Member", "extra": META},), shared_context=TEXT,
        conversation_history=[{"role":"user", "content":TEXT, "metadata":META}])
    with patch.object(runtime, "read_soul", return_value="Public role"), \
         patch.object(runtime, "partner_content_context", return_value=nullcontext()):
        original = runtime.InboundMessage("web", "sender", "team", TEXT, metadata=dict(META))
        turn = runner._build_context(original, store=store, options=options)
        check([turn.metadata, turn.conversation_history])
        assert "Member" in str(turn.metadata) and TEXT in turn.user_message
        assert turn.metadata["channel_metadata"]["message_thread_id"] == 37
        assert turn.skills_manifest == "Public skill" and "_attachment_records" in original.metadata

    async def simulate(msg, *, on_event, delivery_meta, **kwargs):
        event = runtime.StreamEvent(runtime.StreamEventType.CONTENT, content=TEXT, metadata=META)
        await on_event(event)
        assert PRIVATE in str(event.metadata)
        delivery_meta["extra"] = META
        return TEXT, [event.to_dict()], []

    runner._run_turn = simulate
    delivered = []

    async def direct(event):
        delivered.append(event.to_dict())

    await runner.process_message(msg, on_event=direct, delivery_meta={},
                                 options=runtime.PartnerTurnOptions(persist=False, allow_commands=False))
    check(delivered)
    assert delivered[0]["content"] == TEXT
    await runner._handle_inbound(msg)
    sent = await bus.consume_outbound()
    check([activity, sent.metadata])
    assert len(activity) == 4 and sent.content == TEXT
    assert sent.metadata["message_thread_id"] == 37 and "_enqueued_at" in sent.metadata
    assert sent.metadata["_web_activity_mirrored"]
    outgoing = runtime.OutboundMessage("test", "room", TEXT, reply_to="original-id",
                                       media=["diagram.svg"], metadata=META)
    await bus.publish_outbound(outgoing)
    copy = await bus.consume_outbound()
    check(copy.metadata)
    assert copy.reply_to == "original-id" and copy.media == ["diagram.svg"]
    assert json.dumps(META) == ORIGINAL
    print("PASS private teaching projections for native groups, replay, channels, skills and message history")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(main(Path(directory)))
