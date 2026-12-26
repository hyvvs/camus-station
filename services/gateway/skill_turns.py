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
import secrets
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


@dataclass(frozen=True)
class SkillDispatch:
    """Trusted worker assignment. The ceiling limits a grant, never creates one."""

    job_id: str
    agent_id: str
    skill_id: str
    version_ref: str
    ceiling: frozenset[str]
    schedule_id: str | None = None


class SelectionError(ValueError):
    pass


class SkillTurns:
    def __init__(
        self, registry: SkillRegistry, chats: SkillChats,
        permissions: SkillPermissions, preferences: SkillPreferences,
        manifest_resolver: Callable[[str, str, str], ReviewedManifest | None], *, review_store=None,
    ):
        self.registry = registry
        self.chats = chats
        self.permissions = permissions
        self.preferences = preferences
        self.resolve_manifest = manifest_resolver
        self.review_store = review_store
        self.review_epoch = secrets.token_hex(16)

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

    def _checkpoint(self, owner, workspace, chat_id, text, engine, job_id, subject,
                    *, step=None, parent=None, scheduled=False, chain=(), reviewing=False, request=False, on_admit=None):
        """Recompute a job pin from current stores. Never trust a client-supplied plan."""
        if engine not in ("tutor", "classroom") or not isinstance(job_id, str) or not job_id:
            raise SelectionError("a native job identity is required")
        chat = self.chats.get(owner, workspace, chat_id)
        prefs = self.preferences.get(owner, workspace)
        if step is None:
            plan = self.prepare_turn(owner, workspace, chat_id, text, subject=subject)
        else:
            enabled, reviewed = self._catalog(owner, workspace)
            name = step.skill_id
            entry = reviewed.get(name)
            if (not entry or enabled[name]["versionRef"] != step.version_ref
                    or not entry.authorization.capabilities <= step.ceiling
                    or any(b["skillId"] == name and (b["status"] != "active"
                           or b["versionRef"] != step.version_ref) for b in chat["bindings"])):
                raise SelectionError("skill unavailable for this assignment")
            row = self.registry.detail(owner, name, workspace=workspace)
            path = [engine, [[s.agent_id, s.skill_id, s.version_ref, sorted(s.ceiling),
                              s.schedule_id] for s in chain], row["installationId"], row["enablementRevision"]]
            auth = entry.authorization
            decision, _, scoped, blocked = self.permissions.agent_decision(
                owner, workspace, chat_id, auth, path, scheduled=scheduled)
            # Keep the actual native reminder and individually approved workers
            # addressable even when the original review has expired. Never let
            # a caller with a stale receipt write a new request on resume.
            track = (decision.reason.startswith("agent ") or
                     (scheduled and auth.starter_pack and not auth.capabilities))
            if reviewing or (request and auth.capabilities) or (on_admit is not None and track):
                from skill_delegations import remember
                admitted = self.chats.check_request(owner, workspace, chat_id, engine, job_id)
                self.registry.verified_package(owner, name, step.version_ref)
                material = [path, parent, chat["revision"], row["revision"], prefs["revision"],
                            auth.key(), auth.verified_source, auth.starter_pack, entry.manifest]
                stamp = hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()
                if reviewing:
                    state, _ = self.permissions.review_state(owner, workspace)
                    info = dict(skillId=name, name=row["displayName"], versionRef=step.version_ref,
                                capabilities=sorted(auth.capabilities), source=auth.verified_source,
                                status=decision.status, reason=decision.reason, blocked=blocked,
                                admitted=admitted, workspace=state["workspace"].get(scoped.key()),
                                chatChoice=self.permissions.chat_choice(state, chat_id, scoped))
                    return info, scoped, stamp
                if decision.status == "approved":
                    if track and on_admit is not None:
                        on_admit.append(stamp)
                elif request and not admitted:
                    remember(self, (owner, workspace, chat_id), engine, chain, stamp)
            if decision.status != "approved":
                raise SelectionError("review skill permissions for this assignment")
            plan = {"skills": [dict(skillId=name, versionRef=step.version_ref, origin="agent",
                                    capabilities=sorted(decision.capabilities), status="approved")],
                    "invocation": None, "suggestion": None, "ruleRefs": []}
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
            if step is not None:
                item["guidance"] = payload["SKILL.md"].decode("utf-8-sig")
            elif payload["SKILL.md"].decode("utf-8-sig") != item["guidance"]:
                raise SelectionError("skill text changed")
            evidence.append((row, entry))
        # Verify again after the last file read. This also covers a permission
        # change on the first method while a later method was loading.
        stamps = []
        for item, (row, entry) in zip(plan["skills"], evidence):
            name = row["skillId"]
            auth = entry.authorization
            if step is None:
                decision, withdrawals = self.permissions.job_decision(owner, workspace, chat_id, auth,
                                                                      scheduled=scheduled)
            else:
                decision, withdrawals, _, _ = self.permissions.agent_decision(
                    owner, workspace, chat_id, auth, path, scheduled=scheduled)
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
        if step is not None:
            material.append([step.agent_id, sorted(step.ceiling), step.schedule_id, parent])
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
        self.chats.check_job(owner, workspace, chat_id, engine, job_id, current, resume=True)
        return plan

    def _dispatch(self, owner, workspace, chat, engine, steps, *, resume, pin=None, reviewing=False):
        """Every ancestor must be an admitted job. Only the leaf receives guidance."""
        if (not steps or len({s.skill_id for s in steps}) != len(steps)
                or len({s.job_id for s in steps}) != len(steps)):
            raise SelectionError("invalid skill delegation")
        scope = owner, workspace, chat
        scheduled = steps[0].schedule_id is not None
        parent = ceiling = None
        chain = []
        on_admit = []
        for i, step in enumerate(steps):
            if (not isinstance(step.agent_id, str) or not step.agent_id.strip()
                    or not isinstance(step.ceiling, frozenset)
                    or (step.schedule_id is not None and
                        (i or not isinstance(step.schedule_id, str) or not step.schedule_id.strip()))
                    or (ceiling is not None and not step.ceiling <= ceiling)):
                raise SelectionError("invalid delegation scope")
            leaf = i == len(steps) - 1
            if len(steps) > 16 or len(step.agent_id) > 128 or not step.agent_id.isprintable():
                raise SelectionError("invalid agent identity")
            checked = self._checkpoint(*scope, "", engine, step.job_id, None,
                step=step, parent=parent, scheduled=scheduled, chain=steps[:i+1],
                reviewing=leaf and reviewing, request=leaf and not resume,
                on_admit=on_admit if leaf and not reviewing else None)
            if leaf and reviewing:
                return checked
            current, plan = checked
            if leaf and resume and pin != current:
                raise SelectionError("skill assignment changed")
            self.chats.check_job(*scope, engine, step.job_id, current, resume=resume or not leaf)
            chain.append((step, parent, current, steps[:i+1]))
            parent, ceiling = current, frozenset(plan["skills"][0]["capabilities"])
        # A later package read can overlap revocation, cancellation or an update
        # of an earlier one. Recheck the chain before any handoff.
        for step, previous, expected, path in reversed(chain[:-1]):
            actual, _ = self._checkpoint(*scope, "", engine, step.job_id, None,
                step=step, parent=previous, scheduled=scheduled, chain=path)
            if actual != expected:
                raise SelectionError("parent assignment changed")
        for step, _, expected, _ in chain:
            self.chats.check_job(*scope, engine, step.job_id, expected, resume=True)
        if on_admit:
            from skill_delegations import remember
            remember(self, scope, engine, steps, on_admit[0])
        return parent, plan

    def prepare_dispatch(self, owner, workspace, chat, *, engine, steps):
        return self._dispatch(owner, workspace, chat, engine, tuple(steps), resume=False)[0]

    def resume_dispatch(self, owner, workspace, chat, *, engine, steps, pin):
        return self._dispatch(owner, workspace, chat, engine, tuple(steps), resume=True, pin=pin)[1]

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
