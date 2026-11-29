"""Canonical selection of reviewed installed skills for one chat turn.

This is a real selection/metadata adapter, NOT a model invocation endpoint.
Only trusted gateway callers may supply a reviewed manifest resolver and an
authenticated owner/workspace. Returned guidance remains untrusted content;
an upstream adapter must fence it below system policy, revalidate the selected
version and capability envelope, and enforce runner isolation before a call.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from merge_contracts import parse_invocation, validate_manifests
from skill_chats import SkillChats
from skill_permissions import ReviewedSkill, SkillPermissions
from skill_preferences import SkillPreferences
from skill_registry import SkillRegistry, SkillNotFound


@dataclass(frozen=True)
class ReviewedManifest:
    """Reviewed manifest metadata for one exact installed version.

    This object is created by a trusted adapter, never by skill frontmatter
    alone, model output or a public HTTP request. No skill is implicitly
    approved because its description names a tool or an allowed capability.
    """

    manifest: dict
    authorization: ReviewedSkill


class SelectionError(ValueError):
    pass


class SkillTurns:
    def __init__(
        self, registry: SkillRegistry, chats: SkillChats,
        permissions: SkillPermissions, preferences: SkillPreferences,
        manifest_resolver: Callable[[str, str, str], ReviewedManifest | None],
    ):
        self.registry = registry
        self.chats = chats
        self.permissions = permissions
        self.preferences = preferences
        self.resolve_manifest = manifest_resolver

    def _catalog(self, owner: str, workspace: str) -> tuple[dict, dict]:
        enabled = {row["skillId"]: row for row in self.registry.enabled_catalog(owner, workspace)}
        reviewed = {}
        for skill_id, row in enabled.items():
            entry = self.resolve_manifest(owner, skill_id, row["versionRef"])
            if entry is None:
                continue
            if (
                entry.authorization.skill_id != skill_id
                or entry.authorization.version != row["versionRef"]
                or entry.manifest.get("id") != skill_id
            ):
                raise SelectionError("reviewed metadata does not match the installed version")
            reviewed[skill_id] = entry
        validate_manifests([entry.manifest for entry in reviewed.values()])
        return enabled, reviewed

    def create_chat(self, owner: str, workspace: str, *, skill_id: str | None = None,
                    model_id: str | None = None) -> dict:
        if skill_id is None:
            return self.chats.create(owner, workspace, model_id=model_id)
        enabled, reviewed = self._catalog(owner, workspace)
        if skill_id not in reviewed:
            raise SelectionError("skill is not enabled and reviewed in this workspace")
        return self.chats.create(
            owner, workspace, skill_id=skill_id, version_ref=enabled[skill_id]["versionRef"],
            model_id=model_id,
        )

    def attach(self, owner: str, workspace: str, chat_id: str, *, revision: int, skill_id: str) -> dict:
        enabled, reviewed = self._catalog(owner, workspace)
        if skill_id not in reviewed:
            raise SelectionError("skill is not enabled and reviewed in this workspace")
        return self.chats.change(
            owner, workspace, chat_id, revision=revision, action="attach",
            skill_id=skill_id, version_ref=enabled[skill_id]["versionRef"],
        )

    def prepare_turn(self, owner: str, workspace: str, chat_id: str, text: str, *,
                     subject: str | None = None) -> dict:
        """Select pinned guidance; suggestions alone never load a body."""
        enabled, reviewed = self._catalog(owner, workspace)
        prefs = self.preferences.get(owner, workspace)
        manifests = [
            {**entry.manifest, **({"auto_activate": False} if skill_id in prefs["dismissed"] else {})}
            for skill_id, entry in reviewed.items()
        ]
        invocation = parse_invocation(text, manifests, auto_activate=prefs["autoActivate"])
        attached = self.chats.active_for_turn(owner, workspace, chat_id)
        selected = [
            {"skillId": row["skillId"], "versionRef": row["versionRef"], "origin": "attached"}
            for row in attached
        ]
        suggestion = None
        if invocation is not None:
            skill_id = invocation["skill_id"]
            if invocation["mode"] == "suggest":
                if not any(row["skillId"] == skill_id for row in selected):
                    suggestion = invocation
            elif not any(row["skillId"] == skill_id for row in selected):
                if len(selected) >= 3:
                    raise SelectionError("pause or end an active skill before adding another")
                selected.append({
                    "skillId": skill_id, "versionRef": enabled[skill_id]["versionRef"],
                    "origin": "one-shot",
                })
        elif not selected and not text.lstrip().startswith("/") and not text.lstrip().lower().startswith("use "):
            default = self.preferences.default_for(owner, workspace, subject)
            if default is not None:
                selected.append({
                    "skillId": default["skillId"], "versionRef": default["versionRef"],
                    "origin": "default",
                })
        resolved = []
        for row in selected:
            skill_id, version = row["skillId"], row["versionRef"]
            current = enabled.get(skill_id)
            if current is None or current["versionRef"] != version:
                resolved.append({**row, "status": "inactive", "reason": "skill disabled, removed or version changed"})
                continue
            entry = reviewed.get(skill_id)
            if entry is None:
                resolved.append({**row, "status": "inactive", "reason": "reviewed metadata unavailable"})
                continue
            decision = self.permissions.evaluate(owner, workspace, chat_id, entry.authorization)
            item = {**row, "status": decision.status, "reason": decision.reason,
                    "capabilities": sorted(decision.capabilities)}
            if decision.status == "approved":
                try:
                    item["guidance"] = self.registry.read(owner, skill_id, version_ref=version).decode("utf-8-sig")
                    latest = self.registry.detail(owner, skill_id, workspace=workspace)
                except SkillNotFound:
                    resolved.append({**row, "status": "inactive", "reason": "skill removed during selection"})
                    continue
                if not latest["enabled"] or latest["versionRef"] != version:
                    resolved.append({**row, "status": "inactive", "reason": "skill changed during selection"})
                    continue
            resolved.append(item)
        return {
            "invocation": invocation if invocation is not None and invocation["mode"] != "suggest" else None,
            "suggestion": suggestion, "skills": resolved,
            # Rule references are selections for the runtime adapter, not
            # permission grants or text to inject without reviewed resolution.
            "ruleRefs": self.preferences.active_rules(owner, workspace, subject),
        }
