"""Bounded review of trusted, local dispatch attempts. No public job registration."""
from dataclasses import dataclass
import hashlib
import secrets
from threading import RLock
import time

from skill_chats import ChatNotFound
from skill_registry import SkillNotFound

_LOCK = RLock()
_requests = {}


@dataclass(frozen=True)
class Request:
    token: str
    expires: float
    turns: object
    scope: tuple
    engine: str
    steps: tuple
    stamp: str


def _expire():
    for key, row in list(_requests.items()):
        if row.expires <= time.monotonic():
            _requests.pop(key)


def remember(turns, scope, engine, steps, stamp):
    # A worker must re-present unfinished requests after a restart. Persistent
    # approvals and cancellations remain in their original stores.
    with _LOCK:
        _expire()
        key = (turns.permissions.root, scope, engine, steps[-1].job_id)
        old = _requests.get(key)
        if old and old.steps == steps and old.stamp == stamp:
            return
        if len(_requests) >= 128:
            _requests.pop(next(iter(_requests)))
        _requests[key] = Request("agent:" + secrets.token_hex(16),
                                 time.monotonic() + 900, turns, scope, engine, steps, stamp)


def pending(policy, owner, workspace, chat_id):
    with _LOCK:
        _expire()
        rows = [r for (root, scope, _, _), r in _requests.items()
                if root == policy.root and scope[:2] == (owner, workspace)
                and (chat_id is None or chat_id == scope[2])]
    for row in rows:
        try:
            # Recheck parent receipts, actor, ceiling, activation and current
            # cancellation under the gateway's normal decision locks.
            info, grant, stamp = row.turns._dispatch(*row.scope, row.engine, row.steps,
                                                    resume=False, reviewing=True)
        except (ChatNotFound, SkillNotFound, OSError, ValueError):
            continue
        if row.stamp != stamp:
            continue
        leaf = row.steps[-1]
        yield dict(info, token=row.token, agent=leaf.agent_id, engine=row.engine,
                   parents=[step.agent_id for step in row.steps[:-1]],
                   schedule=hashlib.sha256(row.steps[0].schedule_id.encode()).hexdigest()[:12]
                   if row.steps[0].schedule_id else None), row.scope[2], grant
