"""Native selections only narrow access. Re-resolve the actor and grants at use."""
from contextlib import asynccontextmanager, contextmanager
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


@asynccontextmanager
async def watch_agent():
    # Primary and backup model attempts are the same inbound message.
    lease = _AgentLease(None, ())
    token = _active.set(lease)
    try:
        yield lease
    finally:
        _active.reset(token)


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
