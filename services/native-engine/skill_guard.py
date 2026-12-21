"""Native selections only narrow access. Re-resolve the actor and grants at use."""
from contextlib import contextmanager
from copy import copy
from contextvars import ContextVar
from functools import wraps
from hashlib import sha256
import json
import os


_STOP = "A selected skill changed or is unavailable. Reopen Skills and select it again."
_active = ContextVar("camus_active_skill_lease", default=None)


def _digest(*values):
    return "sha256:" + sha256(json.dumps(values, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


def _version(detail):
    # Same canonical instructions as the gateway's personal_skills.version_of.
    text = detail.content.replace("\r\n", "\n")
    if text.startswith("---\n"):
        _, separator, text = text[4:].partition("\n---\n")
        if not separator:
            raise RuntimeError(_STOP)
    return _digest(detail.name, detail.description, text.strip())


def _resolve():
    from deeptutor.multi_user.context import get_current_user
    from deeptutor.services.skill.runtime import runtime_skills, skill_sources
    from deeptutor.services.workspace.context import current_workspace_id

    actor = get_current_user().id
    workspace = current_workspace_id()
    resolved = runtime_skills()
    layers = {service.root: layer for service, _, layer in skill_sources(workspace_id=workspace)}
    return _digest(actor, workspace), {name: (layers[service.root], service)
                                       for name, service in resolved.items()}


def _snapshot(selected, choices=None):
    """No paths, instruction text or permission claims in the execution payload."""
    try:
        scope, available = _resolve()
        expected = {}
        if choices is not None:
            if not isinstance(choices, list) or len(choices) > len(selected):
                raise RuntimeError(_STOP)
            for item in choices:
                if set(item) != {"id", "layer", "versionRef"} or item["id"] in expected or item["id"] not in selected:
                    raise RuntimeError(_STOP)
                expected[item["id"]] = item
        pins = {}
        for name in selected or available:
            layer, service = available[name]
            choice = expected.get(name)
            if choice and choice["layer"] != layer:
                raise RuntimeError(_STOP)
            # Builtins in an inherited catalog are immutable application files.
            # Keep their provenance so a later shadow cannot replace them.
            body = None
            if selected or layer != "builtin":
                detail = service.get_detail(name)
                if detail.name != name:
                    raise RuntimeError(_STOP)
                if choice and choice["versionRef"] is not None:
                    if layer != "account" or choice["versionRef"] != _version(detail):
                        raise RuntimeError(_STOP)
                body = detail.content
            pins[name] = _digest(layer, str(service.root), body)
        return scope, pins
    except Exception:
        raise RuntimeError(_STOP) from None


def capture_chat(selected, choices):
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" and choices is None:
        return None
    return _snapshot(selected, choices)


_SAVED = "camus_skill_versions"


def reconcile_chat(snapshot, selected, choices, previous):
    """Match saved names one by one. A new pick can only replace its own pin."""
    if snapshot is None:
        return None
    scope, pins = snapshot
    prior = previous.get(_SAVED, {})
    if not isinstance(prior, dict):
        if selected:
            raise RuntimeError(_STOP)
        prior = {}
    picked = {item["id"] for item in choices or ()}
    current = {}
    for name in selected:
        key = _digest(name)
        current[key] = _digest(scope, pins[name])
        if key in prior and prior[key] != current[key] and name not in picked:
            raise RuntimeError(_STOP)
    return current


async def retain_chat(store, session_id, previous, update, versions):
    """Under the native turn lease, reject stale writes without replacing preferences."""
    if versions is None or (not versions and _SAVED not in previous):
        return
    latest = await store.get_session(session_id)
    if not latest or any((latest.get("preferences") or {}).get(key) != previous.get(key)
                         for key in ("skills", _SAVED)):
        raise RuntimeError(_STOP)
    update[_SAVED] = versions


class _Lease:
    def __init__(self, snapshot, selected):
        self.snapshot = snapshot
        self.selected = tuple(selected)

    def check(self, service=None, name=None):
        if self.snapshot is None:
            return
        if _snapshot(self.selected) != self.snapshot:
            raise RuntimeError(_STOP)
        if service is not None:
            live = _resolve()[1].get(name)
            if not live or live[1].root != service.root or name not in self.snapshot[1]:
                raise RuntimeError(_STOP)


@contextmanager
def watch_chat(snapshot, selected):
    if snapshot is None and os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
        # Standalone workers cannot reconstruct the original decision on resume.
        if selected:
            raise RuntimeError(_STOP)
        snapshot = _snapshot([])
    lease = _Lease(snapshot, selected)
    token = _active.set(lease)
    try:
        lease.check()
        yield lease
    finally:
        _active.reset(token)


class _AgentLease(_Lease):
    """The channel sender is not necessarily the Partner's content owner."""


def _delivery_key(runner, msg):
    metadata = msg.metadata or {}
    # Scheduled reminders may inherit routing metadata from the message
    # that created them. That message does not identify a particular firing.
    if "_cron_job_id" in metadata:
        return None
    event = next(((field, metadata[field]) for field in ("message_id", "event_id", "client_submission_id")
                  if type(metadata.get(field)) in (int, str) and str(metadata[field]).strip()), None)
    if event is None and msg.channel in ("slack", "msteams"):
        # Native adapters nest message identities. Thread and conversation
        # IDs belong to many submissions and cannot identify one delivery.
        nested = metadata.get(msg.channel)
        if isinstance(nested, dict):
            if msg.channel == "slack":
                item = nested.get("event")
                value = item.get("ts") if isinstance(item, dict) else None
                field = "slack.event.ts"
            else:
                value = nested.get("activity_id")
                field = "msteams.activity_id"
            if isinstance(value, str) and value.strip():
                event = (field, value)
    if event is None:
        return None
    return _digest(runner.partner_id, msg.channel, msg.chat_id, msg.sender_id, event)[7:]


def _receipt(key, stamp):
    """No message content, paths, room IDs or credentials in the persisted receipt."""
    from deeptutor.multi_user.paths import SYSTEM_ROOT

    directory = SYSTEM_ROOT / "camus-skill-deliveries"
    if directory.is_symlink():
        raise RuntimeError(_STOP)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = directory / key
    try:
        fd = os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        if file.is_symlink() or not file.is_file() or file.stat().st_size != len(stamp) or file.read_bytes() != stamp:
            raise RuntimeError(_STOP) from None
    else:
        with os.fdopen(fd, "wb") as stream:
            stream.write(stamp)
            stream.flush()
            os.fsync(stream.fileno())


def stage_delivery(runner, msg):
    """Capture before waiting for the bus or session lock, without touching channel metadata."""
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" or hasattr(msg, "_camus_delivery"):
        return
    from deeptutor.services.partners.workspace_binding import partner_content_context

    try:
        identity = copy(msg)
        runner._identify(identity)
        actor = getattr(identity.actor, "id", None)
        with partner_content_context(runner.partner_id, runner.config):
            scope, pins = _snapshot([])
        key = _delivery_key(runner, msg)
        if key:
            stamp = _digest(scope, actor, msg.session_key, sorted(pins.items()))[7:].encode()
            _receipt(key, stamp)
        msg._camus_delivery = (actor, (scope, pins))
    except Exception:
        # Keep routing and non-model commands available. Orchestration fails
        # closed inside the ordinary Partner error and channel delivery path.
        msg._camus_delivery = None


def attach_inbox(runner):
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1":
        return
    publish = runner.bus.publish_inbound

    @wraps(publish)
    async def enqueue(msg):
        stage_delivery(runner, msg)
        await publish(msg)
    runner.bus.publish_inbound = enqueue


def watch_agent(run):
    @wraps(run)
    async def invoke(runner, msg, *args, **kwargs):
        # A primary attempt and fallback belong to the same inbound message.
        stage_delivery(runner, msg)
        saved = getattr(msg, "_camus_delivery", None)
        lease = _AgentLease(None, ())
        if os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
            lease.snapshot = saved[1] if saved and saved[0] == getattr(msg.actor, "id", None) else ()
        token = _active.set(lease)
        try:
            return await run(runner, msg, *args, **kwargs)
        finally:
            _active.reset(token)
    return invoke


def bind_agent():
    # The Partner enters the native private/shared scope here, then enters
    # the same scope again for its orchestrator, tools and channel replies.
    lease = _active.get()
    if isinstance(lease, _AgentLease) and os.environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
        if lease.snapshot is None:
            lease.snapshot = _snapshot([])
        else:
            lease.check()


def checked_read(reader):
    """Guard read_skill without changing the catalog or non-turn editor reads."""
    @wraps(reader)
    def read(service, name, *args, **kwargs):
        lease = _active.get()
        if lease:
            lease.check(service, name)
        result = reader(service, name, *args, **kwargs)
        if lease:
            lease.check(service, name)
        return result
    return read
