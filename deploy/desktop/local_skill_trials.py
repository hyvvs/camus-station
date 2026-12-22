"""Explicitly enabled development-only adapter for Camus's local gateway."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import hashlib
import secrets
from sqlite3 import Error as StorageError
import threading
import time
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, Response

from app import require_gateway_csrf, require_gateway_session
from local_skill_runner import ContainerError, LocalSkillRunner, IMAGES, LIMIT
from personal_skills import instructions
from skill_imports import handle, origin_for, require
from skill_outputs import KEY, KIND, OUTPUTS, store, summary, text_only
from skill_permissions import SkillPermissions, _LOCK as policy_lock
from skill_registry import SkillRegistry, SkillNotFound, _LOCK as packages_lock

SPACE = "personal"
LIFETIME = 120
STALE = "The package, permission or selected result changed. Review again."


def entry_for(row):
    candidates = row["executableCandidates"]
    if len(candidates) != 1 or candidates[0] not in IMAGES:
        return None
    entry = candidates[0]
    prefix = row["selectedSkillFile"][:-8]
    notices = {path[len(prefix):] for path in row["reviewedLicenseFiles"] if path.startswith(prefix)}
    if set(row["files"]) - notices != {"SKILL.md", entry}:
        return None
    return entry


@dataclass
class Ticket:
    session: tuple
    selection: dict
    text: str
    saved: dict | None
    expires: float
    stamp: tuple | None = None
    state: str = "review"
    stopped: threading.Event = field(default_factory=threading.Event)
    output: str | None = None


def attach_local_trials(app, runner):
    """Call only from an opted-in host process. There is no HTTP enable operation."""
    cfg = app.state.gateway_config
    host = urlsplit(cfg.authority_origin).hostname or ""
    if (not cfg.local_workspace or not cfg.continuous_frontend or hasattr(app.state, "local_trial_entry")
            or not (host in ("127.0.0.1", "::1", "localhost") or host.endswith(".localhost"))):
        raise ValueError("Requires a single local workspace")
    app.state.local_trial_entry = entry_for
    registry = SkillRegistry(cfg.state_dir / "skills")
    policy = SkillPermissions(cfg.state_dir / "skill-permissions")
    vault = app.state.connection_vault
    tickets = {}
    lock = threading.RLock()

    def discard(token):
        with lock:
            ticket = tickets.pop(token, None)
            if ticket:
                ticket.stopped.set()
                ticket.output = None

    def snapshot(request, ticket, *, verify=True, saving=False):
        owner, session = ticket.session
        actor = require_gateway_session(request)
        require((actor.owner_id, actor.session_hash) == (owner, session), "Session changed.", 401)
        require(not ticket.stopped.is_set() and time.monotonic() < ticket.expires,
                "This request was cancelled or expired. Review again.", 409)
        selection = ticket.selection
        with packages_lock, policy_lock:
            row = registry.detail(owner, selection["skillId"], workspace=SPACE)
            origin = origin_for(registry, owner, row)
            entry = entry_for(row)
            require(entry and origin and selection == handle(row, origin) and row["enabled"], STALE, 409)
            paused = policy.paused_operations(owner, SPACE)
            needed = {"exec"}
            if ticket.saved is not None:
                needed.add("workspace-read")
            if saving:
                needed.add("workspace-write")
            require(not needed.intersection(paused), "This operation is paused in Skills.", 409)
            # No trusted-source, starter, prior chat or workspace grant substitutes
            # for confirming this individual run. Also notice pause/resume cycles.
            _, review = policy.review_state(owner, SPACE)
            epochs = tuple(policy._withdrawal(owner, SPACE, policy._pause_key(op))
                           for op in ("exec", "workspace-read") if op in needed)
            saved = None
            if ticket.saved is not None:
                ref = ticket.saved
                value = vault.get(owner, KIND, ref["id"])
                require(value and value.get("revision") == ref["revision"] and
                        value.get("kind") in OUTPUTS | {"trial", "partner", "card"}, STALE, 409)
                saved = text_only(value["text"])
            stamp = (row["revision"], row["enablementRevision"], entry, review, epochs,
                     hashlib.sha256(saved.encode()).digest() if saved is not None else None)
            require(ticket.stamp is None or ticket.stamp == stamp, STALE, 409)
            if not verify:
                return
            body = registry.verified_package(owner, row["skillId"], row["versionRef"])[entry]
            require(0 < len(body) <= LIMIT, "Select a script up to 128 KiB.")
            source = body.decode("utf-8-sig")
            require(source.strip() and "\x00" not in source, "Choose a UTF-8 entry file.")
            ticket.stamp = stamp
            return entry, source, ticket.text, saved

    async def execute(request, token, ticket):
        try:
            def handoff():
                snapshot(request, ticket)
            if await request.is_disconnected():
                raise HTTPException(409, "Request disconnected.")
            entry, source, text, saved = snapshot(request, ticket)
            task = asyncio.create_task(asyncio.to_thread(
                runner, entry, source, text, saved, ticket.stopped, handoff))
            try:
                while not task.done():
                    await asyncio.wait({task}, timeout=.25)
                    if await request.is_disconnected():
                        raise HTTPException(409, "Request disconnected.")
                    snapshot(request, ticket, verify=False)
                result = task.result()
                snapshot(request, ticket)
                ticket.output = text_only(result)
                ticket.state = "complete"
                return {"text": ticket.output}
            finally:
                if not task.done():
                    ticket.stopped.set()
                # Observe finished exceptions even if a simultaneous policy
                # change already invalidated the request.
                await asyncio.gather(task, return_exceptions=True)
        except BaseException:
            discard(token)
            raise

    @app.post("/gateway/skill-library/local-trials/{action}", include_in_schema=False)
    async def trial(action: str, request: Request, response: Response, principal=Depends(require_gateway_csrf)):
        response.headers["Cache-Control"] = "private, no-store"
        require(request.client and request.client.host in ("127.0.0.1", "::1") and
                not request.query_params and principal.origin == cfg.authority_origin and
                principal.owner_id == cfg.local_subject, "Open your personal Skills library.", 403)
        session = (principal.owner_id, principal.session_hash)
        body = await instructions(request, limit=280*1024)
        token = body.get("token")
        try:
            with lock:
                for key, old in tuple(tickets.items()):
                    if time.monotonic() >= old.expires:
                        discard(key)
                if action == "review":
                    require(set(body) == {"selection", "text", "saved"} and
                            isinstance(body["selection"], dict) and isinstance(body["selection"].get("skillId"), str),
                            "Review one installed package.")
                    ref, text = body["saved"], body["text"]
                    if ref is not None:
                        require(isinstance(ref, dict) and set(ref) == {"id", "revision"} and
                                isinstance(ref["id"], str) and KEY.fullmatch(ref["id"]) and
                                type(ref["revision"]) is int, "Choose one saved text result.")
                    if ref is None or text != "":
                        text_only(text)
                    require(len(tickets) < 8, "Close an earlier trial or wait two minutes.", 429)
                    ticket = Ticket(session, body["selection"], text, ref, time.monotonic() + LIFETIME)
                    entry, _, _, saved = snapshot(request, ticket)
                    token = secrets.token_hex(32)
                    tickets[token] = ticket
                    asyncio.get_running_loop().call_later(LIFETIME, discard, token)
                    return dict(token=token, entry=entry, version=ticket.selection["versionRef"],
                                text=text, saved=saved)
                require(isinstance(token, str) and KEY.fullmatch(token), "Review this request again.")
                ticket = tickets.get(token)
                require(ticket and ticket.session == session, "This request expired. Review again.", 409)
                if action == "cancel" and set(body) == {"token"}:
                    discard(token)
                    return {"cancelled": True}
                require(set(body) == {"token", "confirmed"} and body["confirmed"] is True,
                        "Confirm this action first.")
                if action == "save":
                    require(ticket.state == "complete", "Run and review this result first.", 409)
                    try:
                        with packages_lock, policy_lock:
                            snapshot(request, ticket, saving=True)
                            fields = dict(kind="replies", text=text_only(ticket.output))
                            return summary(store(vault, session[0], secrets.token_hex(32), fields))
                    finally:
                        discard(token)
                require(action == "run" and ticket.state == "review", "Review a new request.", 409)
                ticket.state = "running"
            return await execute(request, token, ticket)
        except ContainerError as exc:
            message = {"limit": "The skill exceeded the time, memory or output limit.",
                       "unavailable": "The isolated runner is busy or unavailable.",
                       "cleanup": "Cleanup could not be verified. Local trials are paused.",
                       "cancelled": "Trial cancelled."}.get(str(exc), "This skill did not finish.")
            raise HTTPException(409, message) from None
        except (ValueError, KeyError, OSError, StorageError, SkillNotFound):
            raise HTTPException(409, STALE) from None


def create_local_app():
    """Explicit local development factory. The ordinary gateway never imports this module."""
    from app import create_app
    app = create_app()
    attach_local_trials(app, LocalSkillRunner())
    return app
