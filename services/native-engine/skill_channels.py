"""Retain direct-message evidence the native adapters normalize or discard."""
import os
from collections import OrderedDict
from contextvars import ContextVar
from functools import partial, wraps
from inspect import signature
from threading import Lock
from time import monotonic

_pending = ContextVar("camus_channel_origin", default=None)
_install = Lock()


def _direct(channel, sender, chat, event, *scope):
    fields = (channel, sender, chat, event, *scope)
    if all(isinstance(v, str) and v and v == v.strip() and v != "unknown" for v in fields):
        return fields


def _teams(activity):
    room, info = activity["conversation"], activity["channelData"]
    author = activity["from"]
    if (activity["type"] == "message" and room["conversationType"] == "personal"
            and room.get("isGroup", False) is False and not info.get("team") and not info.get("channel")
            and author.get("role", "user") == "user"):
        return _direct("msteams", author.get("aadObjectId") or author["id"], room["id"],
                       activity["id"], info["tenant"]["id"], activity["recipient"]["id"])


def _qq(data, is_group=None):
    if is_group is False and not getattr(data, "group_openid", None):
        sender = getattr(data.author, "id", None) or data.author.user_openid
        return _direct("qq", sender, sender, data.id)


def _wecom(adapter, frame, msg_type):
    body = adapter._frame_body(frame)
    if msg_type == "text" and body["chattype"] == "single":
        sender = body["from"]["userid"]
        if body.get("chatid", sender) == sender:
            return _direct("wecom", sender, sender, body["msgid"])


def _ding(message):
    data = message.data
    if data["conversationType"] == "1" and data["msgtype"] == "text":
        sender = data.get("senderStaffId") or data["senderId"]
        return _direct("dingtalk", sender, sender, data["msgId"], data["conversationId"])


def _read(reader, *args, **kwargs):
    try:
        return reader(*args, **kwargs)
    except (AttributeError, KeyError, TypeError, ValueError):
        # Let the original adapter handle malformed or older payloads.
        return None


async def _dispatch(adapter, proof, callback, *args, **kwargs):
    # A child task (DingTalk) inherits the same single-use envelope.
    token = _pending.set([adapter.bus, proof])
    try:
        return await callback(*args, **kwargs)
    finally:
        _pending.reset(token)


def _observe_teams(adapter):
    validated = OrderedDict()
    verify = adapter._validate_inbound_auth
    receive = adapter._handle_activity

    @wraps(verify)
    async def authenticate(auth_header, activity):
        result = await verify(auth_header, activity)
        proof = _read(_teams, activity)
        if proof and adapter.config.validate_inbound_auth:
            # The webhook schedules validation and delivery as separate tasks.
            validated[id(activity)] = (proof, monotonic())
            if len(validated) > 256:
                validated.popitem(last=False)
        return result

    @wraps(receive)
    async def deliver(activity):
        proof, start = validated.pop(id(activity), (None, 0))
        if (not adapter.config.validate_inbound_auth or monotonic() - start > 30
                or proof != _read(_teams, activity)):
            proof = None
        return await _dispatch(adapter, proof, receive, activity)

    adapter._validate_inbound_auth = authenticate
    adapter._handle_activity = deliver


def _observe_ding():
    # The SDK handler is constructed inside start(), including on reconnect.
    from deeptutor.partners.channels.dingtalk import NanobotDingTalkHandler
    original = NanobotDingTalkHandler.process
    if getattr(original, "_camus_observed", False):
        return

    @wraps(original)
    async def process(self, message):
        if not getattr(self.channel, "_camus_observed", False):
            return await original(self, message)
        return await _dispatch(self.channel, _read(_ding, message), original, self, message)

    process._camus_observed = True
    NanobotDingTalkHandler.process = process


def _observe(adapter, name, reader):
    original = getattr(adapter, name)
    parameters = signature(original)

    @wraps(original)
    async def dispatch(*args, **kwargs):
        proof = _read(reader, **parameters.bind(*args, **kwargs).arguments)
        return await _dispatch(adapter, proof, original, *args, **kwargs)

    setattr(adapter, name, dispatch)


def observe_channels(manager):
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1":
        return
    with _install:
        for name, adapter in manager.channels.items():
            if getattr(adapter, "_camus_observed", False):
                continue
            if name == "msteams":
                _observe_teams(adapter)
            elif name == "qq":
                _observe(adapter, "_on_message", _qq)
            elif name == "wecom":
                _observe(adapter, "_process_message", partial(_wecom, adapter))
            elif name == "dingtalk":
                _observe_ding()
            else:
                continue
            adapter._camus_observed = True


def bind_origin(bus, msg):
    pending = _pending.get()
    if pending and pending[0] is bus and pending[1] and pending[1][:3] == (
            msg.channel, msg.sender_id, msg.chat_id):
        msg._camus_origin = pending[1]
        pending.clear()


def event_for(msg):
    proof = getattr(msg, "_camus_origin", None)
    if not proof or proof[:3] != (msg.channel, msg.sender_id, msg.chat_id):
        return None
    meta, event = msg.metadata or {}, proof[3]
    if msg.channel == "msteams":
        info = meta.get("msteams")
        if (isinstance(info, dict) and "message_id" not in meta and info.get("activity_id") == event
                and info.get("conversation_type") == "personal" and info.get("conversation_id") == msg.chat_id):
            return proof[3:]
    elif msg.channel == "dingtalk":
        if ("message_id" not in meta and meta.get("platform") == "dingtalk"
                and meta.get("conversation_type") == "1"):
            return proof[3:]
    elif meta.get("message_id") == event and (msg.channel == "qq" or (
            msg.channel == "wecom" and meta.get("chat_type") == "single" and meta.get("msg_type") == "text")):
        return proof[3:]
