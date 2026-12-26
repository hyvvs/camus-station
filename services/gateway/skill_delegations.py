"""Bounded review of trusted, local dispatch attempts. No public job registration."""
from dataclasses import dataclass
import hashlib
import json
import secrets
import sqlite3
from threading import RLock
import time

from cryptography.exceptions import InvalidTag

from skill_chats import ChatNotFound
from skill_registry import SkillNotFound

_LOCK = RLock()
_requests = {}
_KIND = "skill-request"
_LIMIT = 128
_TTL = 900
_now = time.time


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


def _active(store, owner, now):
    # Single gateway writer under _LOCK. The encrypted rows are only review
    # hints. They can neither admit a job nor supply a reviewed manifest.
    active = {}
    for row in store.list(owner, _KIND):
        then = row.get("created")
        if isinstance(then, (int, float)) and 0 <= now - then < _TTL:
            active[row["id"]] = row
        else:
            store.delete(owner, _KIND, row["id"], row["revision"])
    return active


def _save(store, scope, engine, steps, stamp):
    owner, workspace, chat = scope
    key = hashlib.sha256(json.dumps([workspace, chat, engine, steps[-1].job_id]).encode()).hexdigest()
    data = dict(workspace=workspace, chat=chat, engine=engine, stamp=stamp,
                steps=[dict(job_id=s.job_id, agent_id=s.agent_id, skill_id=s.skill_id,
                            version_ref=s.version_ref, ceiling=sorted(s.ceiling),
                            schedule_id=s.schedule_id) for s in steps])
    if len(json.dumps(data).encode()) > 65536:
        raise ValueError("Skill review request is too large")
    now = _now()
    active = _active(store, owner, now)
    old = active.get(key)
    if old and all(old.get(k) == v for k, v in data.items()):
        return
    if not old and len(active) >= _LIMIT:
        oldest = min(active.values(), key=lambda row: row["created"])
        store.delete(owner, _KIND, oldest["id"], oldest["revision"])
    store.put(owner, _KIND, key, dict(data, created=now, nonce=secrets.token_hex(16)),
              old["revision"] if old else 0)


def _recover(turns, owner, workspace, chat_id):
    from skill_turns import SkillDispatch

    for row in _active(turns.review_store, owner, _now()).values():
        try:
            if row["workspace"] != workspace or (chat_id is not None and chat_id != row["chat"]):
                continue
            if not 1 <= len(row["steps"]) <= 16:
                continue
            steps = tuple(SkillDispatch(**dict(s, ceiling=frozenset(s["ceiling"]))) for s in row["steps"])
            # A new worker must issue a new review, even in a restored browser.
            token = "agent:" + hashlib.sha256((turns.review_epoch + row["nonce"]).encode()).hexdigest()[:32]
            yield Request(token, row["created"] + _TTL, turns, (owner, workspace, row["chat"]),
                          row["engine"], steps, row["stamp"])
        except (TypeError, KeyError, ValueError):
            continue


def remember(turns, scope, engine, steps, stamp):
    with _LOCK:
        if turns.review_store is not None:
            try:
                return _save(turns.review_store, scope, engine, steps, stamp)
            except (InvalidTag, sqlite3.Error) as exc:
                raise ValueError("Could not save this skill review.") from exc
        # Standalone callers without a configured vault retain volatile review.
        _expire()
        key = (turns.permissions.root, scope, engine, steps[-1].job_id)
        old = _requests.get(key)
        if old and old.steps == steps and old.stamp == stamp:
            return
        if len(_requests) >= _LIMIT:
            _requests.pop(next(iter(_requests)))
        _requests[key] = Request("agent:" + secrets.token_hex(16),
                                 time.monotonic() + _TTL, turns, scope, engine, steps, stamp)


def pending(policy, owner, workspace, chat_id, runner=None):
    with _LOCK:
        _expire()
        rows = [r for (root, scope, _, _), r in _requests.items()
                if root == policy.root and scope[:2] == (owner, workspace)
                and (chat_id is None or chat_id == scope[2])]
        if runner is not None and runner.review_store is not None and runner.permissions.root == policy.root:
            try:
                rows.extend(_recover(runner, owner, workspace, chat_id))
            except (InvalidTag, sqlite3.Error, ValueError):
                # Leave unrelated permission controls and revocation available.
                pass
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
