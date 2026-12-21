"""Persistent workspace skill configuration and rule selections.

Only a verified owner/workspace caller may change preferences. The schema
and skill/version references must come from the reviewed enabled catalog.
Preferences are not capability grants, and rule references are not loaded
or executed here.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import threading


_LOCK = threading.RLock()
_VERSION = re.compile(r"(?:git:[a-f0-9]{40}|sha256:[a-f0-9]{64})")
_KEY = re.compile(r"[a-zA-Z][a-zA-Z0-9_.-]{0,127}")


def _id(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise ValueError("invalid identifier")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("invalid identifier")
    return value


def _hash(value: str) -> str:
    return hashlib.sha256(_id(value).encode("utf-8")).hexdigest()


def _ref(skill_id: str, version_ref: str) -> dict:
    if not isinstance(version_ref, str) or not _VERSION.fullmatch(version_ref):
        raise ValueError("invalid immutable skill version")
    return {"skillId": _id(skill_id), "versionRef": version_ref}


def _typed(value, spec: dict):
    kind = spec.get("type")
    valid = (
        (kind == "string" and isinstance(value, str) and len(value) <= 4096)
        or (kind == "boolean" and type(value) is bool)
        or (kind == "integer" and type(value) is int and abs(value) <= 2**53 - 1)
        or (kind == "number" and type(value) in (int, float)
            and abs(value) <= 2**53 - 1 and math.isfinite(value))
    )
    if not valid:
        raise ValueError("configuration value does not match declared type")
    if "choices" in spec and value not in spec["choices"]:
        raise ValueError("configuration value is not an allowed choice")
    return value


class PreferencesConflict(ValueError):
    pass


class SkillPreferences:
    """Single-process atomic JSON metadata, scoped by owner and workspace."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, owner: str, workspace: str) -> Path:
        path = self.root / _hash(owner) / (_hash(workspace) + ".json")
        if path.resolve() != path:
            raise ValueError("skill preference path must not be redirected")
        return path

    def _load(self, owner: str, workspace: str) -> dict:
        path = self._path(owner, workspace)
        if not path.exists():
            return {
                "schemaVersion": 1, "ownerId": owner, "workspaceId": workspace,
                "revision": 0, "autoActivate": False, "config": {},
                "rules": [], "defaults": [], "dismissed": [],
            }
        with path.open("r", encoding="utf-8") as stream:
            state = json.load(stream)
        if (
            state.get("schemaVersion") != 1 or state.get("ownerId") != owner
            or state.get("workspaceId") != workspace
        ):
            raise ValueError("invalid skill preferences record")
        return state

    def get(self, owner: str, workspace: str) -> dict:
        with _LOCK:
            return self._load(owner, workspace)

    def _mutate(self, owner: str, workspace: str, revision: int, mutation) -> dict:
        with _LOCK:
            state = self._load(owner, workspace)
            if type(revision) is not int or state["revision"] != revision:
                raise PreferencesConflict("preferences changed; reload before editing")
            mutation(state)
            state["revision"] += 1
            path = self._path(owner, workspace)
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(dir=path.parent, prefix=".preferences-")
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                    json.dump(state, stream, indent=2, ensure_ascii=False, allow_nan=False)
                    stream.write("\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(name, path)
            finally:
                if os.path.exists(name):
                    os.unlink(name)
            return state

    def set_auto_activate(self, owner: str, workspace: str, revision: int, enabled: bool) -> dict:
        if type(enabled) is not bool:
            raise ValueError("auto activation must be boolean")
        return self._mutate(owner, workspace, revision, lambda state: state.update(autoActivate=enabled))

    def dismiss(self, owner: str, workspace: str, revision: int, skill_id: str, dismissed: bool) -> dict:
        _id(skill_id)
        if type(dismissed) is not bool:
            raise ValueError("dismissal must be boolean")
        def change(state):
            values = set(state["dismissed"])
            values.add(skill_id) if dismissed else values.discard(skill_id)
            state["dismissed"] = sorted(values)
        return self._mutate(owner, workspace, revision, change)

    def set_config(
        self, owner: str, workspace: str, revision: int, *,
        skill_id: str, version_ref: str, key: str, value,
        schema: dict,
    ) -> dict:
        """Shared typed/GUI command target, with schema supplied by trusted caller.

        Credential values are not a supported configuration type. A config
        adapter must supply only reviewed non-secret properties; values are
        persisted in private gateway metadata and never forwarded wholesale.
        """
        ref = _ref(skill_id, version_ref)
        if not isinstance(key, str) or not _KEY.fullmatch(key) or key not in schema:
            raise ValueError("unknown configuration key")
        spec = schema[key]
        if not isinstance(spec, dict) or spec.get("secret", False) is not False:
            raise ValueError("secret configuration is not supported")
        validated = _typed(value, spec)
        def change(state):
            record = state["config"].setdefault(skill_id, {"versionRef": version_ref, "values": {}})
            if record["versionRef"] != ref["versionRef"]:
                raise ValueError("configuration version changed; review migration before updating")
            record["values"][key] = validated
        return self._mutate(owner, workspace, revision, change)

    def pin_personal(self, owner, workspace, revision, handle, pins):
        """One atomic decision for the verified destinations of a personal prompt."""
        refs = [{**_ref(handle, version), "ruleId": _id(rule), "subject": None}
                for rule, version in pins.items()]
        if not refs or not set(pins).issubset({"personal.instructions.tutor", "personal.instructions.classroom"}):
            raise ValueError("unexpected personal skill rule")

        def change(state):
            state["rules"] = [r for r in state["rules"] if not (
                r["skillId"] == handle and r["ruleId"] in pins and r["subject"] is None)]
            state["rules"].extend(refs)
        return self._mutate(owner, workspace, revision, change)

    def set_rule(
        self, owner: str, workspace: str, revision: int, *,
        skill_id: str, version_ref: str, rule_id: str, enabled: bool,
        subject: str | None = None,
    ) -> dict:
        ref = _ref(skill_id, version_ref)
        _id(rule_id)
        if subject is not None:
            _id(subject)
        if type(enabled) is not bool:
            raise ValueError("rule setting must be boolean")
        def change(state):
            # Replace rather than duplicate a toggle. Switching to a new
            # version needs an explicit settings interaction.
            state["rules"] = [
                item for item in state["rules"]
                if (item["skillId"], item["ruleId"], item["subject"]) != (skill_id, rule_id, subject)
            ]
            if enabled:
                state["rules"].append({**ref, "ruleId": rule_id, "subject": subject})
        return self._mutate(owner, workspace, revision, change)

    def active_rules(self, owner: str, workspace: str, subject: str | None = None) -> list[dict]:
        if subject is not None:
            _id(subject)
        rules = self.get(owner, workspace)["rules"]
        # Subject-specific toggle adds to workspace rules, avoiding duplicate
        # guidance for the same rule reference. Registry must revalidate each.
        result = {}
        for rule in rules:
            if rule["subject"] is None or rule["subject"] == subject:
                key = (rule["skillId"], rule["ruleId"])
                if key not in result or rule["subject"] is not None:
                    result[key] = rule
        return list(result.values())

    def set_default(
        self, owner: str, workspace: str, revision: int, *,
        skill_id: str | None, version_ref: str | None, subject: str | None = None,
    ) -> dict:
        if subject is not None:
            _id(subject)
        if (skill_id is None) != (version_ref is None):
            raise ValueError("skill and pinned version must be supplied together")
        ref = None if skill_id is None else _ref(skill_id, version_ref)
        def change(state):
            state["defaults"] = [item for item in state["defaults"] if item["subject"] != subject]
            if ref is not None:
                state["defaults"].append({**ref, "subject": subject})
        return self._mutate(owner, workspace, revision, change)

    def default_for(self, owner: str, workspace: str, subject: str | None = None) -> dict | None:
        if subject is not None:
            _id(subject)
        defaults = self.get(owner, workspace)["defaults"]
        return next((item for item in defaults if item["subject"] == subject),
                    next((item for item in defaults if item["subject"] is None), None))
