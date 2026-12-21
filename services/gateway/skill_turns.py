"""Canonical selection of reviewed installed skills for one chat turn.

This is a real selection/metadata adapter, NOT a model invocation endpoint.
Only trusted gateway callers may supply a reviewed manifest resolver and an
authenticated owner/workspace. Returned guidance remains untrusted content;
an upstream adapter must fence it below system policy, revalidate the selected
version and capability envelope, and enforce runner isolation before a call.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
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

    def _checkpoint(self, owner, workspace, chat_id, text, engine, job_id, subject):
        """Recompute a job pin from current stores. Never trust a client-supplied plan."""
        if engine not in ("tutor", "classroom") or not isinstance(job_id, str) or not job_id:
            raise SelectionError("a native job identity is required")
        chat = self.chats.get(owner, workspace, chat_id)
        prefs = self.preferences.get(owner, workspace)
        plan = self.prepare_turn(owner, workspace, chat_id, text, subject=subject)
        if not plan["skills"] or any(item["status"] != "approved" for item in plan["skills"]):
            raise SelectionError("review skill availability and permissions before continuing")
        evidence = []
        for item in plan["skills"]:
            name, version = item["skillId"], item["versionRef"]
            row = self.registry.detail(owner, name, workspace=workspace)
            entry = self.resolve_manifest(owner, name, version)
            if (not entry or not row["enabled"] or row["versionRef"] != version
                    or entry.authorization.skill_id != name or entry.authorization.version != version
                    or entry.manifest.get("id") != name):
                raise SelectionError("the reviewed package changed")
            payload = self.registry.verified_package(owner, name, version)
            if payload["SKILL.md"].decode("utf-8-sig") != item["guidance"]:
                raise SelectionError("skill text changed")
            evidence.append((row, entry))
        # Verify again after the last file read. This also covers a permission
        # change on the first method while a later method was loading.
        stamps = []
        for item, (row, entry) in zip(plan["skills"], evidence):
            name = row["skillId"]
            auth = entry.authorization
            decision, withdrawals = self.permissions.job_decision(owner, workspace, chat_id, auth)
            if (decision.status != "approved" or sorted(decision.capabilities) != item["capabilities"]
                    or self.resolve_manifest(owner, name, row["versionRef"]) != entry
                    or self.registry.detail(owner, name, workspace=workspace) != row):
                raise SelectionError("skill access changed during preparation")
            stamps.append([name, row["installationId"], row["versionRef"], row["enablementRevision"],
                           row["review"], auth.key(), auth.verified_source, auth.starter_pack,
                           entry.manifest, item["origin"], decision.reason, withdrawals])
        if (self.chats.get(owner, workspace, chat_id) != chat
                or self.preferences.get(owner, workspace) != prefs):
            raise SelectionError("conversation or skill settings changed")
        material = [owner, workspace, chat_id, engine, job_id, chat["revision"], prefs["revision"],
                    subject, text, stamps]
        pin = hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":"),
                                        allow_nan=False).encode()).hexdigest()
        return pin, plan

    def prepare_job(self, owner, workspace, chat_id, text, *, engine, job_id, subject=None):
        """Return only the opaque checkpoint for the trusted queue."""
        pin, _ = self._checkpoint(owner, workspace, chat_id, text, engine, job_id, subject)
        self.chats.check_job(owner, workspace, chat_id, engine, job_id, pin)
        return pin

    def resume_job(self, owner, workspace, chat_id, text, *, engine, job_id, pin, subject=None):
        """Validate before first delivery, continuation and every privileged handoff."""
        current, plan = self._checkpoint(owner, workspace, chat_id, text, engine, job_id, subject)
        if current != pin:
            raise SelectionError("skill selection changed since this job was prepared")
        self.chats.check_job(owner, workspace, chat_id, engine, job_id, current)
        return plan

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
