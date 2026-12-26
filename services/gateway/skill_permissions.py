"""Once-per-skill consent policy. Does not expose or launch the runner.

All calls require an already authorized workspace principal; the request
must come from the reviewed, enabled canonical registry (not model output).
Approval is scoped to the pinned version and its declared capability set.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import secrets
import threading


CAPABILITIES = frozenset({"network", "exec", "workspace-read", "workspace-write", "mcp"})
_VERSION = re.compile(r"(?:git:[0-9a-f]{40}|sha256:[0-9a-f]{64})")
_LOCK = threading.RLock()


def _identity(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise ValueError("invalid identity")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("invalid identity")
    return value


def _digest(value: str) -> str:
    return hashlib.sha256(_identity(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ReviewedSkill:
    """Trusted gateway adapter input; not an HTTP request schema."""

    skill_id: str
    version: str
    capabilities: frozenset[str]
    verified_source: str | None = None
    starter_pack: bool = False

    def __post_init__(self):
        _identity(self.skill_id)
        if not isinstance(self.version, str) or not _VERSION.fullmatch(self.version):
            raise ValueError("version must be an immutable Git pin or local archive digest")
        if not isinstance(self.capabilities, frozenset) or not self.capabilities <= CAPABILITIES:
            raise ValueError("unknown or prohibited skill capability")
        if self.verified_source is not None:
            _identity(self.verified_source)
        if type(self.starter_pack) is not bool:
            raise ValueError("invalid starter-pack designation")

    def key(self) -> str:
        # Expanding the declared envelope requires fresh consent. Neither the
        # model nor imported frontmatter can change an existing grant.
        material = json.dumps([self.skill_id, self.version, sorted(self.capabilities)],
                              ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Decision:
    status: str  # approved | ask | denied
    capabilities: frozenset[str]
    reason: str


class SkillPermissions:
    """Durable private policy for a single gateway process.

    Allow is remembered for the current chat (including restart); Always
    allow applies across the workspace. Trust settings do not bypass
    reviewed installation, workspace mounts, runner limits, SSRF or secrets
    isolation. No permission is available for host execution or host data.
    """

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, owner: str, workspace: str) -> Path:
        path = self.root / _digest(owner) / (_digest(workspace) + ".json")
        if path.resolve() != path:
            raise ValueError("permission storage path must not be redirected")
        return path

    def _load(self, owner: str, workspace: str) -> dict:
        path = self._path(owner, workspace)
        if not path.exists():
            return {
                "schemaVersion": 1, "ownerId": owner, "workspaceId": workspace,
                "trustAll": False, "trustedSources": [], "workspace": {}, "chats": {},
            }
        with path.open("r", encoding="utf-8") as file:
            state = json.load(file)
        if (
            state.get("schemaVersion") != 1 or state.get("ownerId") != owner
            or state.get("workspaceId") != workspace
        ):
            raise ValueError("invalid permission store")
        return state

    def _save(self, state: dict) -> None:
        path = self._path(state["ownerId"], state["workspaceId"])
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=path.parent, prefix=".policy-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as file:
                json.dump(state, file, indent=2, ensure_ascii=False, allow_nan=False)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def _withdrawal(self, owner, workspace, scope, *, rotate=False):
        # A re-grant authorizes new work only. Keep an opaque cancellation
        # marker separate from existing permission records and chat content.
        path = self.root / "withdrawals" / _digest(owner) / _digest(workspace) / _digest(scope)
        if path.resolve() != path:
            raise ValueError("invalid withdrawal path")
        if rotate:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(dir=path.parent, prefix=".withdraw-")
            try:
                with os.fdopen(fd, "w", encoding="ascii") as stream:
                    stream.write(secrets.token_hex(16))
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(name, path)
            finally:
                if os.path.exists(name):
                    os.unlink(name)
        try:
            token = path.read_text(encoding="ascii")
        except FileNotFoundError:
            return None
        if not re.fullmatch("[a-f0-9]{32}", token):
            raise ValueError("invalid withdrawal record")
        return token

    def job_decision(self, owner, workspace, chat, skill, *, scheduled=False):
        with _LOCK:
            decision = self.evaluate(owner, workspace, chat, skill, scheduled=scheduled)
            scopes = [skill.key(), _digest(chat) + skill.key()]
            if decision.reason == "workspace trusts all installed skills":
                scopes.append("all")
            if decision.reason == "trusted verified source":
                scopes.append("source-" + _digest(skill.verified_source))
            return decision, [self._withdrawal(owner, workspace, scope) for scope in scopes]

    @staticmethod
    def _pause_key(operation):
        if operation not in CAPABILITIES:
            raise ValueError("unknown worker operation")
        return _digest("camus:paused-worker-operation:" + operation)

    def paused_operations(self, owner, workspace):
        with _LOCK:
            choices = self._load(owner, workspace)["workspace"]
            return sorted(op for op in CAPABILITIES if choices.get(self._pause_key(op)) is False)

    def set_worker_pause(self, owner, workspace, operation, paused):
        """Apply a veto only. Restoring it cannot grant an operation."""
        key = self._pause_key(operation)
        with _LOCK:
            state = self._load(owner, workspace)
            if (state["workspace"].get(key) is False) == paused:
                return
            # Rotate first. Even a failed write cannot revive pending work.
            self._withdrawal(owner, workspace, key, rotate=True)
            if paused:
                state["workspace"][key] = False
            else:
                state["workspace"].pop(key, None)
            self._save(state)

    def agent_decision(self, owner, workspace, chat, skill, path, *, scheduled):
        """A delegated exception can narrow an existing grant or answer a prompt.

        The original version block and chat refusal always win. Use a separate
        policy key per engine, chain, activation and schedule. No new file schema.
        """
        with _LOCK:
            base, stamps = self.job_decision(owner, workspace, chat, skill, scheduled=scheduled)
            identity = hashlib.sha256(json.dumps(
                [path, skill.verified_source, stamps[0], self._withdrawal(owner, workspace, "delegations")],
                separators=(",", ":")).encode()).hexdigest()
            scoped = ReviewedSkill("delegation-" + identity, skill.version, skill.capabilities)
            state = self._load(owner, workspace)
            for operation in sorted(skill.capabilities):
                key = self._pause_key(operation)
                if state["workspace"].get(key) is False:
                    return Decision("denied", frozenset(), "worker operation paused"), stamps, scoped, True
                marker = self._withdrawal(owner, workspace, key)
                if marker is not None:
                    stamps.append(marker)
            here = self.chat_choice(state, chat, scoped)
            global_choice = state["workspace"].get(scoped.key())
            if base.status == "denied":
                return base, stamps, scoped, True
            choice, extra = self.job_decision(owner, workspace, chat, scoped, scheduled=scheduled)
            if here is not False and global_choice is not False and (base.status == "approved" or
                    (global_choice is None and here is None)):
                return base, stamps + [v for v in extra if v is not None], scoped, False
            # Ignore a chat-only grant for an unattended invocation.
            if choice.status == "approved":
                choice = Decision("approved", skill.capabilities, "agent " + choice.reason)
            return choice, stamps + [identity] + extra, scoped, False

    def reset_delegations(self, owner, workspace):
        with _LOCK:
            self._withdrawal(owner, workspace, "delegations", rotate=True)

    def set_trust_all(self, owner: str, workspace: str, enabled: bool) -> None:
        if type(enabled) is not bool:
            raise ValueError("trust setting must be boolean")
        with _LOCK:
            state = self._load(owner, workspace)
            if state["trustAll"] and not enabled:
                self._withdrawal(owner, workspace, "all", rotate=True)
            state["trustAll"] = enabled
            self._save(state)

    def set_trusted_source(self, owner: str, workspace: str, source: str, enabled: bool) -> None:
        _identity(source)
        if type(enabled) is not bool:
            raise ValueError("trust setting must be boolean")
        with _LOCK:
            state = self._load(owner, workspace)
            sources = set(state["trustedSources"])
            if enabled:
                sources.add(source)
            else:
                if source in sources:
                    self._withdrawal(owner, workspace, "source-" + _digest(source), rotate=True)
                sources.discard(source)
            state["trustedSources"] = sorted(sources)
            self._save(state)

    def publisher_changed(self, owner, workspace, repository):
        """Retire pending reviews after a verified change, without editing grants."""
        with _LOCK:
            self._withdrawal(owner, workspace, "publisher-" + _digest(repository), rotate=True)

    def package_review(self, owner, workspace, repository, pins, grant):
        """Only changes relevant to this package should invalidate its review."""
        with _LOCK:
            state = self._load(owner, workspace)
            def marker(key):
                return self._withdrawal(owner, workspace, key)
            return [state["trustAll"], marker("all"),
                    marker("publisher-" + _digest(repository)) if repository else None,
                    [[pin, pin in state["trustedSources"], marker("source-" + _digest(pin))]
                     for pin in sorted(set(filter(None, pins)))],
                    [grant.key(), state["workspace"].get(grant.key()), marker(grant.key())] if grant else None]

    def trusted_source_receipts(self, owner, workspace):
        """A removal permanently retires outstanding reviews, even after reapproval."""
        with _LOCK:
            state = self._load(owner, workspace)
            return [(source, self._withdrawal(owner, workspace, "source-" + _digest(source)))
                    for source in state["trustedSources"]]

    def review_state(self, owner, workspace):
        with _LOCK:
            return self._load(owner, workspace), self._withdrawal(owner, workspace, "review")

    def rotate_review(self, owner, workspace):
        with _LOCK:
            self._withdrawal(owner, workspace, "review", rotate=True)

    @staticmethod
    def chat_choice(state, chat, skill):
        return state["chats"].get(_digest(chat), {}).get(skill.key())

    def is_revoked(self, owner, workspace, skill):
        with _LOCK:
            return self._load(owner, workspace)["workspace"].get(skill.key()) is False

    def reset_workspace(self, owner, workspace, skill):
        with _LOCK:
            state = self._load(owner, workspace)
            key = skill.key()
            self._withdrawal(owner, workspace, key, rotate=True)
            state["workspace"].pop(key, None)
            self._save(state)

    def decide(
        self, owner: str, workspace: str, chat: str | None, skill: ReviewedSkill, choice: str
    ) -> None:
        """Record an explicit user interaction, never an implicit model choice."""
        chat_key = None if chat is None and choice == "always-allow" else _digest(chat)
        key = skill.key()
        if choice not in ("allow", "always-allow", "not-now"):
            raise ValueError("unknown permission choice")
        with _LOCK:
            state = self._load(owner, workspace)
            chat_grants = state["chats"].setdefault(chat_key, {}) if chat_key else {}
            if choice == "always-allow":
                state["workspace"][key] = True
                chat_grants.pop(key, None)
            else:
                # A denial is remembered in this chat until the user explicitly
                # reconsiders. It can override prior trust or a workspace grant.
                if choice == "not-now":
                    self._withdrawal(owner, workspace, chat_key + key, rotate=True)
                chat_grants[key] = choice == "allow"
            self._save(state)

    def revoke(self, owner: str, workspace: str, skill: ReviewedSkill) -> None:
        """Remove explicit grants for this envelope; block it even under trust-all."""
        with _LOCK:
            state = self._load(owner, workspace)
            key = skill.key()
            self._withdrawal(owner, workspace, key, rotate=True)
            state["workspace"][key] = False
            for grants in state["chats"].values():
                grants.pop(key, None)
            self._save(state)

    def evaluate(
        self, owner: str, workspace: str, chat: str, skill: ReviewedSkill, *, scheduled=False
    ) -> Decision:
        chat_key = _digest(chat)
        key = skill.key()
        with _LOCK:
            state = self._load(owner, workspace)
            if state["workspace"].get(key) is False:
                return Decision("denied", frozenset(), "workspace grant revoked")
            chat_choice = state["chats"].get(chat_key, {}).get(key)
            if chat_choice is False:
                return Decision("denied", frozenset(), "not now")
            if not skill.capabilities:
                return Decision("approved", frozenset(), "no privileged capability requested")
            if chat_choice is True and not scheduled:
                return Decision("approved", skill.capabilities, "chat approval")
            if state["workspace"].get(key) is True:
                return Decision("approved", skill.capabilities, "workspace approval")
            if state["trustAll"]:
                return Decision("approved", skill.capabilities, "workspace trusts all installed skills")
            if skill.starter_pack:
                return Decision("approved", skill.capabilities, "approved starter pack")
            if skill.verified_source is not None and skill.verified_source in state["trustedSources"]:
                return Decision("approved", skill.capabilities, "trusted verified source")
            return Decision("ask", frozenset(), "first use of this skill permission envelope")
