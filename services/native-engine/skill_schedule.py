"""Local scheduled work. Keep the native schedule, history and delivery APIs."""
import asyncio
from contextvars import ContextVar
from dataclasses import asdict
from functools import wraps
import json
import os

from deeptutor.services import camus_skill_guard as guard


class _Changed(RuntimeError):
    pass


def _identity(job):
    return guard._digest("schedule-owner", job.id, job.created_at_ms, asdict(job.owner))[7:]


def _bind(key, lease):
    # Separate the permission to recur from the receipt for each occurrence.
    # A verified native turn can install the first pin at creation. Legacy
    # schedules start with their first observed, validated selection.
    scope, pins = lease.snapshot
    stamp = guard._digest(scope, sorted(pins.items()), lease.policy, lease.state)[7:].encode()
    guard._receipt(key, stamp)


def admit(job):
    if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1":
        return
    if guard._occurrence.get() is not None:
        raise ValueError("A scheduled task cannot schedule another task.")
    lease = guard._active.get()
    if lease is not None:
        try:
            lease.check()
            _bind(_identity(job), lease)
        except (RuntimeError, OSError) as exc:
            raise ValueError("Review this conversation before scheduling.") from exc


class Occurrence:
    """One firing, even across a worker restart. Never reuse an inbound message ID."""

    def __init__(self, repository, job):
        self.repository = repository
        self.job_type = type(job)
        self.id = job.id
        self.origin = _identity(job)
        self.key = guard._digest("schedule", job.owner.key, job.id, job.created_at_ms,
                                 job.state.next_run_at_ms)[7:]
        self.closed = False
        with repository._connect() as db:
            self.row = self._read(db)
        if (not self.row or not job.enabled
                or asdict(self.job_type.from_dict(json.loads(self.row[0]))) != asdict(job)):
            raise _Changed("Schedule cancelled or changed.")

    def bind(self, lease):
        _bind(self.origin, lease)

    def _read(self, db):
        return db.execute("SELECT payload, updated_at_ms FROM cron_jobs WHERE id=?", (self.id,)).fetchone()

    def check(self):
        with self.repository._connect() as db:
            if self.closed or self._read(db) != self.row:
                raise _Changed("Schedule cancelled or changed.")

    async def invoke(self, callback, job):
        async def run():
            token = guard._occurrence.set(self)
            try:
                self.check()
                guard._receipt(self.key, guard._digest(*self.row)[7:].encode())
                return await callback(job)
            finally:
                guard._occurrence.reset(token)

        task = asyncio.create_task(run())
        try:
            while not task.done():
                await asyncio.wait({task}, timeout=0.25)
                self.check()
            return task.result()
        finally:
            self.closed = True
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    def finish(self, service, job, next_run, now):
        """Compare and complete under one write lock. Don't revive a removed row."""
        remove = job.delete_after_run or job.schedule.kind == "at"
        if not remove:
            job.state.next_run_at_ms = next_run(job.schedule, now)
            remove = job.state.next_run_at_ms is None
        with self.repository._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._read(db) != self.row:
                db.execute("ROLLBACK")
                service.reload()
                return
            if remove:
                db.execute("DELETE FROM cron_jobs WHERE id=?", (self.id,))
            else:
                self.repository._upsert_row(db, asdict(job))
            db.execute("UPDATE cron_meta SET revision=revision+1 WHERE singleton=1")
            db.execute("COMMIT")
        service._changed()
        service.reload()


def scheduled(run):
    @wraps(run)
    async def execute(service, job):
        from deeptutor.services.cron.repository import SQLiteCronRepository
        if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" or not isinstance(
                service.repository, SQLiteCronRepository):
            return await run(service, job)
        try:
            occurrence = Occurrence(service.repository, job)
        except _Changed:
            service.reload()
            return
        try:
            return await run(service, job, occurrence)
        finally:
            occurrence.closed = True
    return execute


_chat = ContextVar("camus_scheduled_chat", default=None)


def chat_turn(run):
    @wraps(run)
    async def execute(job, prompt):
        if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1":
            return await run(job, prompt)
        from deeptutor.multi_user.learning_access import apply_learning_policy, assert_learning_material
        from deeptutor.services.session import get_sqlite_session_store
        from deeptutor.services.session.turns.executor import TurnExecutor
        from deeptutor.services.skill.runtime import skill_manifest
        from deeptutor.services.workspace.resources import turn_resource_selection

        occurrence = guard._occurrence.get()
        if not occurrence or job.id != occurrence.id:
            return "error", "Reopen the scheduled task in Camus Station."
        occurrence.check()
        store, sid = get_sqlite_session_store(), job.owner.session_id
        session = await store.get_session(sid)
        if session is None:
            return "error", "session no longer exists"
        prefs = session.get("preferences") or {}
        if prefs.get("camus_passage") is not None:
            return "error", "Resume this passage in Camus Station."
        if (prefs.get("workspace_id") or "") != (job.owner.workspace_id or ""):
            raise RuntimeError(guard._LIMIT)
        selected = prefs.get("skills") or []
        mcp = prefs.get("mcp") or []
        for items in (selected, mcp):
            if not isinstance(items, list) or not all(isinstance(s, str) and s.strip() for s in items):
                raise RuntimeError(guard._LIMIT)
        policy = guard.policy_stamp()
        limits = apply_learning_policy({"capability": "chat"})
        material = prefs.get("reading_material_id")
        if material:
            assert_learning_material(material)
        with turn_resource_selection(skills=selected, mcp=mcp):
            snapshot = guard.capture_chat(selected, None)
            guard.reconcile_chat(snapshot, selected, None, prefs)
            state = guard.session_stamp(prefs)
            stamp = guard._digest(snapshot[0], sorted(snapshot[1].items()), policy, state, mcp)[7:].encode()
            guard._receipt(guard._digest("chat", occurrence.key)[7:], stamp)
            with guard.watch_chat(snapshot, selected, policy, state) as lease:
                occurrence.bind(lease)
                check = getattr(TurnExecutor, "camus_check_skill_job", None)
                extend = getattr(TurnExecutor, "skill_manifest_extension", None)
                if (prefs.get("camus_skill_chat") or {}).get("bindings") and not (check and extend):
                    raise RuntimeError(guard._STOP)
                job_id = "cron-" + occurrence.key
                pin = await check(store, sid, job_id, schedule_id=job.id) if check else None
                manifest = skill_manifest()
                if extend:
                    manifest = await extend(store, sid, manifest)

                async def verify():
                    if check and await check(store, sid, job_id, pin, schedule_id=job.id) != pin:
                        raise RuntimeError(guard._STOP)
                    if material:
                        assert_learning_material(material)
                    await lease.current(store, sid)
                    lease.check()

                options = {"skills_manifest": manifest}
                if "enabled_tools" in limits:
                    options["enabled_tools"] = limits["enabled_tools"]
                token = _chat.set((verify, options))
                try:
                    return await run(job, prompt)
                finally:
                    _chat.reset(token)
    return execute


async def validate_chat():
    active = _chat.get()
    if active is None:
        return {}
    verify, options = active
    await verify()
    return options


async def save_exchange(store, job, prompt, answer):
    """Use the pinned native writer twice within a single local SQLite transaction."""
    if _chat.get() is None:
        return False
    from contextlib import nullcontext
    from types import SimpleNamespace
    from deeptutor.services.session.sqlite_store import SQLiteSessionStore

    await validate_chat()
    firing = guard._occurrence.get()
    lease = guard._active.get()
    sid = job.owner.session_id

    def append():
        # Serialize cancellation and publication. There are no network calls,
        # awaits, or model/tool operations under either database lock.
        with firing.repository._connect() as schedules:
            schedules.execute("BEGIN IMMEDIATE")
            if firing.closed or firing._read(schedules) != firing.row:
                raise _Changed("Schedule cancelled or changed.")
            with store._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT preferences_json FROM sessions WHERE id=?", (sid,)).fetchone()
                if not row or guard.session_stamp(json.loads(row[0] or "{}")) != lease.state:
                    raise RuntimeError(guard._LIMIT)
                # The native writer calls commit per message. Supply only the
                # transaction's execute and defer commit to the outer context.
                connection = SimpleNamespace(execute=db.execute, commit=lambda: None)
                pair = SimpleNamespace(_connect=lambda: nullcontext(connection))
                for role, content in (("user", prompt), ("assistant", answer)):
                    SQLiteSessionStore._add_message_sync(pair, sid, role, content, capability="chat",
                                                         metadata={"cron_job_id": job.id})
                lease.check()
            schedules.execute("COMMIT")

    await store._run(append)
    return True
