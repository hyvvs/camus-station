"""Camus teaching records stay out of shared Partner turns and deliveries.

Only project structured data on the way out. Native transcripts, owner
corrections, user-written text and attachment contents are never rewritten.
Keep the record tests aligned with continuous/export-sources.mjs.
"""
from copy import copy
from functools import wraps


_FIELDS = frozenset({
    "learner_profile", "learnerProfile", "teaching_preferences", "teachingPreferences",
    "teaching_observations", "teachingObservations", "camus_teaching", "camusTeaching",
})
_PROMPTS = frozenset({"learner_profile_prompt", "learnerProfilePrompt"})


def _record(value):
    return isinstance(value, dict) and (
        (type(value.get("accessRevision")) is int and
         type(value.get("enabled")) is bool and type(value.get("paused")) is bool)
        or (isinstance(value.get("window"), str) and value.get("available") is True
            and type(value.get("since")) in (float, int) and type(value.get("now")) in (float, int))
        or (type(value.get("recommendations")) is bool and type(value.get("reviewRevision")) is int)
        or (type(value.get("revision")) is int and "updated" in value and
            all(isinstance(value.get(key), dict) for key in ("general", "subjects", "assignments")))
    )


def shared(value):
    """Project JSON without dropping list positions or copying clean subtrees."""
    mapping = isinstance(value, dict)
    if not mapping and not isinstance(value, (tuple, list)):
        return value
    if _record(value):
        return {}
    result = None
    for key, child in (value.items() if mapping else enumerate(value)):
        omit = (key in _PROMPTS or (key in _FIELDS and isinstance(child, (dict, list, tuple)))
                or _record(child))
        projected = None if omit else shared(child)
        if not omit and projected is child:
            continue
        if result is None:
            result = dict(value) if mapping else list(value)
        if mapping and omit:
            del result[key]
        else:
            result[key] = projected
    if result is None:
        return value
    return tuple(result) if isinstance(value, tuple) else result


def _message(msg):
    metadata = shared(msg.metadata)
    if metadata is msg.metadata:
        return msg
    public = copy(msg)
    public.metadata = metadata
    return public


def _reader(original):
    @wraps(original)
    def read(*args, **kwargs):
        return shared(original(*args, **kwargs))
    return read


def _enqueue(original):
    @wraps(original)
    async def publish(self, msg):
        return await original(self, _message(msg))
    return publish


def install():
    from deeptutor.services.partners import runtime
    from deeptutor.services.partners.sessions import PartnerSessionStore
    from deeptutor.services.partner_groups.manager import LiveGroupTurn, PartnerGroupManager
    from deeptutor.partners.bus.queue import MessageBus

    runner = runtime.PartnerRunner
    if getattr(runner, "_camus_teaching_privacy", False):
        return

    # A branch or archive must still operate on the original records. Project
    # only public reads, and the separate private cache used to replay a turn.
    for cls, methods in (
        (PartnerSessionStore, ("messages", "messages_page", "merged_messages",
                               "conversation_history", "model_history", "previous_model_turn")),
        (PartnerGroupManager, ("history", "invocations")),
    ):
        for name in methods:
            setattr(cls, name, _reader(getattr(cls, name)))

    original_context = runner._build_context
    original_activity = runner._emit_channel_activity
    original_record = LiveGroupTurn._record
    original_hint = runtime._format_tool_hint
    original_process = runner.process_message

    @wraps(original_context)
    def context(self, msg, *, store, options=None):
        # The native builder writes attachment handles back to its input.
        # Project its output, including group members and injected history.
        turn = original_context(self, msg, store=store, options=options)
        turn.metadata = shared(turn.metadata)
        turn.conversation_history = shared(turn.conversation_history)
        return turn

    @wraps(original_process)
    async def process(self, msg, *, on_event=None, **kwargs):
        async def deliver(event):
            await on_event(_message(event))
        return await original_process(self, msg, on_event=deliver if on_event else None, **kwargs)

    @wraps(original_activity)
    async def activity(self, msg, frame):
        return await original_activity(self, _message(msg), shared(frame))

    @wraps(original_record)
    def record(self, frame):
        # Filter once before both live fanout and late-subscriber replay.
        return original_record(self, shared(frame))

    @wraps(original_hint)
    def hint(tool_name, args):
        return original_hint(tool_name, shared(args))

    runner._build_context = context
    runner.process_message = process
    runner._emit_channel_activity = activity
    LiveGroupTurn._record = record
    runtime._format_tool_hint = hint
    MessageBus.publish_inbound = _enqueue(MessageBus.publish_inbound)
    MessageBus.publish_outbound = _enqueue(MessageBus.publish_outbound)
    runner._camus_teaching_privacy = True
