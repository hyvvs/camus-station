"""Gateway-owned persistent skill-chat bindings, independent of upstream stores.

The caller must authenticate the owner and authorize the workspace, and resolve
the enabled skill and pinned revision before attaching it. This module neither
grants permissions nor executes skills. Keep its root private to the gateway;
workspace execution mounts must not include these metadata files.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any


class ChatNotFound(LookupError):
    """No chat under this owner/workspace."""


class RevisionConflict(ValueError):
    """The caller edited a stale chat revision."""


_LOCK = threading.RLock()
_VERSION = re.compile(r"(?:git:[a-f0-9]{40}|sha256:[a-f0-9]{64})")
_SKILL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,199}")


def _identifier(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise ValueError(f"invalid {label}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError(f"invalid {label}")
    return value


def _key(value: str, label: str) -> str:
    return hashlib.sha256(_identifier(value, label).encode("utf-8")).hexdigest()


def _chat_id(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid chat ID")
    try:
        if str(uuid.UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise ValueError("invalid chat ID")


def _binding(skill_id: str, version_ref: str) -> dict[str, str]:
    if not isinstance(skill_id, str) or not _SKILL.fullmatch(skill_id):
        raise ValueError("invalid canonical skill ID")
    if not isinstance(version_ref, str) or not _VERSION.fullmatch(version_ref):
        raise ValueError("an immutable Git commit or local content digest is required")
    return {"skillId": skill_id, "versionRef": version_ref, "status": "active"}


class SkillChats:
    """Single-gateway-process durable JSON repository.

    Every mutation is atomic and revision-checked. All instances in this
    process share one lock. A multi-process gateway needs a cross-process
    transaction mechanism before exposing this store to concurrent workers.
    Owner and workspace IDs are hashed rather than used as filesystem paths.
    Skill-created notes and outputs belong in the separately authorized
    workspace content mount, not in this control-plane directory.
    """

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _directory(self, owner: str, workspace: str) -> Path:
        expected = self.root / _key(owner, "owner") / _key(workspace, "workspace")
        # Fail closed if a symlink/junction aliases even another in-root owner.
        if expected.resolve() != expected:
            raise ValueError("skill-chat storage path must not be redirected")
        return expected

    def _path(self, owner: str, workspace: str, chat_id: str) -> Path:
        expected = self._directory(owner, workspace) / (_chat_id(chat_id) + ".json")
        if expected.resolve() != expected:
            raise ValueError("skill-chat storage path must not be redirected")
        return expected

    def _read(self, owner: str, workspace: str, chat_id: str) -> dict[str, Any]:
        path = self._path(owner, workspace, chat_id)
        try:
            with path.open("r", encoding="utf-8") as stream:
                record = json.load(stream)
        except FileNotFoundError:
            raise ChatNotFound("chat not found") from None
        if (
            record.get("schemaVersion") != 1
            or record.get("ownerId") != owner
            or record.get("workspaceId") != workspace
            or record.get("chatId") != chat_id
        ):
            raise ValueError("invalid skill-chat storage record")
        return record

    def _job_path(self, owner, workspace, chat_id, engine, job_id):
        if engine not in ("tutor", "classroom") or not isinstance(job_id, str) or not job_id:
            raise ValueError("invalid skill job")
        self._read(owner, workspace, chat_id)
        path = self._directory(owner, workspace) / "jobs" / chat_id / engine / _key(job_id, "job")
        if path.resolve() != path:
            raise ValueError("invalid skill job storage")
        return path

    def check_request(self, owner, workspace, chat_id, engine, job_id):
        """Review cannot create a receipt or admit a cancelled job."""
        with _LOCK:
            path = self._job_path(owner, workspace, chat_id, engine, job_id)
            cancelled = path.with_suffix(".cancelled")
            if cancelled.is_symlink() or cancelled.exists():
                raise RevisionConflict("skill job cancelled")
            return path.exists()

    def cancel_job(self, owner, workspace, chat_id, engine, job_id):
        """Keep cancellation across worker restarts, including before first admission."""
        with _LOCK:
            path = self._job_path(owner, workspace, chat_id, engine, job_id)
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                with path.with_suffix(".cancelled").open("xb") as stream:
                    os.fsync(stream.fileno())
            except FileExistsError:
                pass

    def check_job(self, owner, workspace, chat_id, engine, job_id, pin, *, resume=False):
        """Keep the original opaque pin even when a worker loses its in-memory state."""
        if engine not in ("tutor", "classroom") or not re.fullmatch("[a-f0-9]{64}", pin):
            raise ValueError("invalid skill job")
        with _LOCK:
            path = self._job_path(owner, workspace, chat_id, engine, job_id)
            cancelled = path.with_suffix(".cancelled")
            if cancelled.is_symlink() or cancelled.exists():
                raise RevisionConflict("skill job cancelled")
            if resume:
                if not path.is_file() or path.read_text(encoding="ascii") != pin:
                    raise RevisionConflict("missing or changed skill job")
                return
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                # A torn checkpoint is deliberately unusable. Never overwrite an
                # existing pin with the latest selection on worker recovery.
                with path.open("x", encoding="ascii") as stream:
                    stream.write(pin)
                    stream.flush()
                    os.fsync(stream.fileno())
            except FileExistsError:
                if path.read_text(encoding="ascii") != pin:
                    raise RevisionConflict("skill selection changed since this job started")
            if cancelled.exists():
                raise RevisionConflict("skill job cancelled")

    def _write(self, record: dict[str, Any]) -> None:
        path = self._path(record["ownerId"], record["workspaceId"], record["chatId"])
        path.parent.mkdir(parents=True, exist_ok=True)
        # Named temporary file must be closed before replace on Windows.
        descriptor, name = tempfile.mkstemp(prefix=".chat-", dir=path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def create(
        self, owner: str, workspace: str, *,
        skill_id: str | None = None, version_ref: str | None = None,
        model_id: str | None = None,
    ) -> dict[str, Any]:
        """Create an empty chat or a Hub-started chat with a kept-active skill."""
        _identifier(owner, "owner")
        _identifier(workspace, "workspace")
        if (skill_id is None) != (version_ref is None):
            raise ValueError("skill and pinned version must be supplied together")
        if model_id is not None:
            _identifier(model_id, "model")
        record = {
            "schemaVersion": 1,
            "chatId": str(uuid.uuid4()),
            "ownerId": owner,
            "workspaceId": workspace,
            "revision": 1,
            "modelId": model_id,
            "bindings": [] if skill_id is None else [_binding(skill_id, version_ref)],
        }
        with _LOCK:
            self._write(record)
        return record

    def get(self, owner: str, workspace: str, chat_id: str) -> dict[str, Any]:
        with _LOCK:
            return self._read(owner, workspace, chat_id)

    def list(self, owner: str, workspace: str) -> list[dict[str, Any]]:
        with _LOCK:
            directory = self._directory(owner, workspace)
            return [
                self._read(owner, workspace, path.stem)
                for path in sorted(directory.glob("*.json"))
            ]

    def change(
        self, owner: str, workspace: str, chat_id: str, *,
        revision: int, action: str, skill_id: str | None = None,
        version_ref: str | None = None, order: list[str] | None = None,
        model_id: str | None = None,
    ) -> dict[str, Any]:
        """Apply one explicit operation; never silently replace a pinned version."""
        with _LOCK:
            record = self._read(owner, workspace, chat_id)
            if type(revision) is not int or revision != record["revision"]:
                raise RevisionConflict("chat changed; reload before editing")
            bindings = record["bindings"]
            existing = next((b for b in bindings if b["skillId"] == skill_id), None)
            if action == "attach":
                if existing is not None:
                    raise ValueError("skill already attached")
                if len(bindings) >= 3:
                    raise ValueError("at most three skill bindings per chat")
                bindings.append(_binding(skill_id, version_ref))
            elif action in ("pause", "resume", "end"):
                if existing is None:
                    raise ValueError("skill not attached")
                if action == "end":
                    bindings.remove(existing)
                else:
                    existing["status"] = "paused" if action == "pause" else "active"
            elif action == "reorder":
                ids = [b["skillId"] for b in bindings]
                if (
                    not isinstance(order, list)
                    or not all(isinstance(item, str) for item in order)
                    or len(order) != len(ids)
                    or set(order) != set(ids)
                ):
                    raise ValueError("order must contain every attached skill exactly once")
                record["bindings"] = [next(b for b in bindings if b["skillId"] == i) for i in order]
            elif action == "model":
                record["modelId"] = None if model_id is None else _identifier(model_id, "model")
            else:
                raise ValueError("unknown skill-chat action")
            record["revision"] += 1
            self._write(record)
            return record

    def active_for_turn(
        self, owner: str, workspace: str, chat_id: str
    ) -> list[dict[str, str]]:
        """Ordered selection only. Runtime must revalidate pins and permissions."""
        return [
            b for b in self.get(owner, workspace, chat_id)["bindings"]
            if b["status"] == "active"
        ]

    def bind_upstream_session(self, owner: str, workspace: str, chat_id: str,
                              native_session_id: str) -> dict[str, Any]:
        """Persist an upstream-assigned session ID, never accept it from a browser.

        The adapter must obtain this ID from an authenticated upstream stream.
        An established mapping cannot silently switch conversations.
        """
        if not isinstance(native_session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", native_session_id):
            raise ValueError("invalid upstream session ID")
        with _LOCK:
            record = self._read(owner, workspace, chat_id)
            previous = record.get("nativeSessionId")
            if previous and previous != native_session_id:
                raise RevisionConflict("upstream session changed unexpectedly")
            if not previous:
                record["nativeSessionId"] = native_session_id
                record["revision"] += 1
                self._write(record)
            return record
