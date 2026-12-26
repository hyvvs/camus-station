"""One inventory over original skill authorities and reviewed package controls.

No inferred cross-engine compatibility or skill execution occurs here.
Native grants and workspace ceilings remain native.
Catalogue availability is advisory; execution must revalidate the original
resource, exact reviewed version and runner permission at the point of use.
"""
import hashlib
import hmac
import json

import httpx
from fastapi import Depends, HTTPException, Request, Response
from merge_contracts.study_context import NativeReference
from deeptutor_client import (DeepTutorClient, TutorUnavailable, SOCRATIC_NATIVE,
                             SOCRATIC_BLOB, LICENSE_BLOB, git_blob, prompt_body)
from skill_registry import SkillRegistry, SkillNotFound, RemovalCleanupPending


def identity(engine, layer, scope, name):
    raw = json.dumps([engine, layer, scope, name], ensure_ascii=False, separators=(",", ":")).encode()
    return "native:" + hashlib.sha256(raw).hexdigest()


def items(value, *, wrapped=False):
    rows = value.get("skills") if wrapped and isinstance(value, dict) else value
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise HTTPException(502, "The native skill inventory was incomplete")
    return rows


def text(value, *, required=False):
    if not isinstance(value, str) or len(value) > 16000 or (required and not value.strip()):
        raise HTTPException(502, "The native skill metadata was incomplete")
    return value


def switch_context(config, principal, registry, policy, row, target, grant):
    """Bind the pending switch to this session, activation, target and applicable grants."""
    from skill_imports import original_publisher, receipt_origin, package_boundary
    owner, name = principal.owner_id, row["skillId"]
    if target not in row["versions"] or target == row["versionRef"]:
        raise ValueError("choose a retained alternative")
    candidate = registry._version_metadata(owner, name, target)
    source = receipt_origin(owner, candidate)
    first = registry._version_metadata(owner, name, row["versions"][0])
    original = receipt_origin(owner, first)
    if (source and source.repo or original and original.repo) and not original_publisher(
            registry, owner, row, source):
        return None
    boundary = package_boundary(registry, policy, owner, row, source, grant)
    review = ["skill-switch-v1", owner, principal.session_hash, name, row["installationId"],
              row["revision"], row["enablementRevision"], row["versionRef"], first["review"],
              row["review"], target, candidate["review"], boundary]
    return hmac.new(config.session_secret, json.dumps(review, sort_keys=True).encode(), hashlib.sha256).hexdigest()


class SkillLibrary:
    def __init__(self, app, config):
        self.app, self.config, self.transport = app, config, None

    async def read_native(self, client, path, *, params=None):
        try:
            response = await client.get(path, params=params)
            if response.status_code in (401, 403, 404):
                raise HTTPException(response.status_code, "This native skill inventory is unavailable")
            if response.status_code != 200:
                raise HTTPException(502, "The native skill inventory could not load")
            return response.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "The native skill inventory is unavailable. Try again") from None

    async def membership(self, client, canonical):
        """Native registration identity and skill ceiling, excluding cosmetic edits."""
        catalogue = await self.read_native(client, "/api/settings/workspace/registrations")
        rows = catalogue.get("workspaces") if isinstance(catalogue, dict) else None
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise HTTPException(502, "The native workspace inventory was incomplete")
        matches = [row for row in rows if row.get("workspace_id") == canonical]
        if len(matches) != 1:
            raise HTTPException(409, "The native workspace changed. Reload the skill inventory")
        resources = matches[0].get("resources")
        if resources is not None and not isinstance(resources, dict):
            raise HTTPException(502, "The native workspace selection was incomplete")
        allowed = (resources or {}).get("skills")
        if allowed is not None and (not isinstance(allowed, list) or not all(isinstance(s, str) for s in allowed)):
            raise HTTPException(502, "The native workspace skill selection was incomplete")
        row = matches[0]
        if (any(row.get(key) is not None and not isinstance(row[key], str)
                for key in ("kind", "created_at", "path")) or
                type(row.get("archived", False)) is not bool):
            raise HTTPException(502, "The native workspace registration was incomplete")
        return (row.get("kind"), row.get("created_at"), row.get("path"), row.get("archived", False),
                None if allowed is None else sorted(set(allowed)))

    async def tutor(self, principal, scope, limits=None):
        # Reuse the native account/scope proof; never accept an owner or URL.
        actor, proof = await self.app.state.native_context_resolver.resolve(
            principal, NativeReference("tutor", "workspace", scope), None)
        token = self.app.state.gateway_sessions.native_token_for_session(principal)
        try:
            native = DeepTutorClient(self.config.deeptutor_api_origin, token, transport=self.transport)
        except (TutorUnavailable, ValueError):
            raise HTTPException(503, "The native skill connection is unavailable") from None
        async with native.http() as client:
            canonical = proof["resolvedReference"]["id"]
            membership = await self.membership(client, canonical)
            allowed = membership[-1]
            if limits is not None:
                limits["skills"] = allowed
            # The editor hides assignments that shadow a built-in. Ask the same
            # native catalog as the composer, including workspace precedence.
            catalog = items(await self.read_native(client, "/api/settings/workspace/resources",
                params={"workspace_id": scope, "dt_workspace": scope}), wrapped=True)
            if scope and membership != await self.membership(client, canonical):
                raise HTTPException(409, "Workspace access changed. Reopen Skills.")
            if scope and limits is not None:
                current = await self.app.state.native_context_resolver.verify_owner(client, principal)
                if actor != current:
                    raise HTTPException(409, "Workspace access changed. Reopen Skills.")
                context = json.dumps(["skills-history-v2", principal.session_hash, actor.gateway_subject,
                                      actor.native_id, canonical, membership]).encode()
                limits["historyContext"] = hmac.new(self.config.session_secret, context, hashlib.sha256).hexdigest()
        selected = {}
        for row in catalog:
            name = text(row.get("id"), required=True)
            origin = row.get("source")
            if (origin not in ("workspace", "account", "admin", "builtin")
                    or (origin == "workspace" and not scope) or row.get("name") != name):
                raise HTTPException(502, "The native skill source was incomplete")
            if name in selected:
                raise HTTPException(502, "Duplicate skill identity in this collection")
            enabled = allowed is None or name in allowed
            selected[name] = {
                "id": identity("tutor", origin, canonical if origin == "workspace" else None, name),
                "name": name, "description": text(row.get("description", "")),
                "origin": "tutor", "native": {"engine": "tutor", "id": name, "layer": origin,
                    "workspace": scope if origin == "workspace" else None},
                "availability": {"tutor": "available" if enabled else "workspace-disabled"},
                "versionRef": None, "review": "native-not-evaluated",
            }
        return list(selected.values())

    async def classroom(self, principal):
        if not self.config.openmaic_api_origin:
            raise HTTPException(503, "The classroom skill connection is not configured")
        try:
            token = self.app.state.gateway_assertions.sign(principal)
        except (RuntimeError, PermissionError):
            raise HTTPException(503, "The classroom skill identity is unavailable") from None
        async with httpx.AsyncClient(base_url=self.config.openmaic_api_origin, timeout=15,
                trust_env=False, follow_redirects=False, transport=self.transport,
                headers={"Authorization": "Bearer " + token}) as client:
            rows = items(await self.read_native(client, "/api/agent/skills"))
        result, seen = [], set()
        for row in rows:
            name, native_id = text(row.get("title") or row.get("name"), required=True), text(row.get("id"), required=True)
            source = row.get("source")
            if source not in ("builtin", "user") or native_id in seen:
                raise HTTPException(502, "The classroom skill identity was incomplete")
            seen.add(native_id)
            result.append({"id": identity("classroom", source, None, native_id), "name": name,
                "handle": text(row.get("name") or native_id, required=True),
                "description": text(row.get("description", "")), "origin": "classroom",
                "native": {"engine": "classroom", "id": native_id, "layer": source, "workspace": None},
                "availability": {"classroom": "available"}, "versionRef": None, "review": "native-not-evaluated"})
        return result

    def installed(self, principal, scope):
        # The existing slice calls General 'personal'. Do not reinterpret it as
        # a native workspace ID or carry its enablement into another workspace.
        registry = SkillRegistry(self.config.state_dir / "skills")
        from skill_permissions import ReviewedSkill, SkillPermissions, _LOCK as policy_lock
        from skill_registry import _LOCK
        policy = SkillPermissions(self.config.state_dir / "skill-permissions")
        def controls(row):
            if scope:
                return {}
            blocked = False
            if row["skillId"] == "socratic-tutor":
                blocked = policy.is_revoked(principal.owner_id, "personal",
                    ReviewedSkill(row["skillId"], row["versionRef"], frozenset(), starter_pack=True))
            from skill_imports import origin_for, handle, version_changes, active_grant
            origin = origin_for(registry, principal.owner_id, row)
            guidance = None
            if origin and self.config.local_workspace:
                from skill_guidance import public, project
                entry = project(registry, policy, principal.owner_id, row, actions=True)
                if entry:
                    guidance = public(entry)
            active = row["versions"].index(row["versionRef"])
            grant = active_grant(registry, principal.owner_id, row) if len(row["versions"]) > 1 else None
            versions = [dict(version_changes(registry, principal.owner_id, row["skillId"], ref),
                             switchReview=switch_context(self.config, principal, registry, policy, row, ref, grant),
                             kind="rollback" if index < active else "update")
                        for index, ref in enumerate(row["versions"]) if index != active]
            recovery = {}
            if versions:
                # Match an interrupted switch across activation IDs but never across reinstalls.
                original = registry._version_metadata(principal.owner_id, row["skillId"], row["versions"][0])
                key = ["switch-history-v1", principal.owner_id, row["skillId"], original["review"]]
                recovery["historyKey"] = hmac.new(self.config.session_secret, json.dumps(
                    key, sort_keys=True).encode(), hashlib.sha256).hexdigest()
            return {"package": dict(skillId=row["skillId"], installationId=row["installationId"], **recovery,
                                    revision=row["revision"], scopeRevision=row["enablementRevision"],
                                    enabled=row["enabled"], versions=versions, blocked=blocked,
                                    **({"guidance": guidance} if guidance else {}),
                                    **({"origin": handle(row, origin), "sourceLabel": origin.label()} if origin else {}))}
        with _LOCK, policy_lock:
            rows = registry.list(principal.owner_id, workspace="personal" if scope == "" else None)
            return [{**controls(row), "id": "installed:" + row["skillId"], "name": row["displayName"],
                "description": "", "origin": "installed", "native": None,
                "availability": {}, "versionRef": row["versionRef"], "review": "reviewed-metadata",
                "enabledInLegacyGeneral": bool(row.get("enabled")), "licenseIds": row["licenseIds"]} for row in rows]

    async def link_starter(self, principal, rows):
        canonical = next((row for row in rows if row["id"] == "installed:socratic-tutor"), None)
        native = next((row for row in rows if row["origin"] == "tutor" and
                       row["native"]["id"] == SOCRATIC_NATIVE and row["native"]["layer"] == "account"), None)
        if native is None:
            return rows
        # A retained file never inherits the removed or replaced package's trust.
        native["review"] = "independent-copy"
        if canonical is None:
            return rows
        registry = SkillRegistry(self.config.state_dir / "skills")
        try:
            source = registry.read(principal.owner_id, "socratic-tutor", version_ref=canonical["versionRef"])
            notice = registry.read(principal.owner_id, "socratic-tutor", "LICENSE.md",
                                   version_ref=canonical["versionRef"], inherited_notice=True)
        except (SkillNotFound, FileNotFoundError, ValueError):
            raise HTTPException(409, "The reviewed starter package changed") from None
        if git_blob(source) != SOCRATIC_BLOB or git_blob(notice) != LICENSE_BLOB:
            raise HTTPException(409, "The reviewed starter package changed")
        try:
            client = DeepTutorClient(self.config.deeptutor_api_origin,
                self.app.state.gateway_sessions.native_token_for_session(principal), transport=self.transport)
        except (TutorUnavailable, ValueError):
            raise HTTPException(503, "The native starter connection is unavailable") from None
        async with client.http() as http:
            detail = await self.read_native(http, "/api/skills/" + SOCRATIC_NATIVE)
        # A matching name is insufficient: preserve a changed native package as
        # a distinct item. Never overwrite it or merge unrelated same-name skills.
        try:
            latest = registry.detail(principal.owner_id, "socratic-tutor")
        except (SkillNotFound, OSError, ValueError):
            raise HTTPException(409, "The reviewed starter package changed") from None
        if latest["versionRef"] != canonical["versionRef"]:
            raise HTTPException(409, "The reviewed starter package changed")
        if not isinstance(detail, dict) or detail.get("name") != SOCRATIC_NATIVE or detail.get("source") != "user":
            raise HTTPException(502, "The native starter identity changed")
        try:
            body = prompt_body(detail["content"]) if isinstance(detail.get("content"), str) else None
        except TutorUnavailable:
            body = None
        if body != prompt_body(source.decode("utf-8")):
            return rows
        canonical.update(description=native["description"], native=native["native"],
                         availability=native["availability"], review="verified-starter-prompt")
        return [row for row in rows if row is not native]

    async def catalog(self, principal, scope):
        result, states, limits = [], {}, {}
        for engine, read in [("tutor", lambda: self.tutor(principal, scope, limits)), ("classroom", lambda: self.classroom(principal))]:
            try:
                result.extend(await read())
                states[engine] = {"status": "ready"}
            except HTTPException as error:
                # Never turn an unavailable native service into an empty,
                # complete catalogue, or hide malformed metadata as success.
                states[engine] = {"status": "unavailable", "httpStatus": error.status_code}
        try:
            from skill_guidance import fits, ready
            installed = self.installed(principal, scope)
            for row in installed:
                selection = row.get("package", {}).get("guidance", {}).get("id")
                if selection:
                    for engine in ("tutor", "classroom"):
                        if states[engine]["status"] != "ready":
                            issue = "unavailable"
                        elif not ready(engine):
                            issue = "unconfigured"
                        elif engine == "tutor" and limits.get("skills") is not None and selection not in limits["skills"]:
                            issue = "restricted"
                        elif not fits(selection, engine, result, limits):
                            issue = "name-conflict"
                        else:
                            row["availability"][engine] = "available"
                            continue
                        row.setdefault("destinationIssues", {})[engine] = issue
            result.extend(installed)
        except (ValueError, OSError, SkillNotFound):
            states["installed"] = {"status": "unavailable", "httpStatus": 409}
        try:
            result = await self.link_starter(principal, result)
        except HTTPException as error:
            states["starterBinding"] = {"status": "unavailable", "httpStatus": error.status_code}
        workspace = {"engine": "tutor", "kind": "workspace", "id": scope}
        if scope and states["tutor"]["status"] == "ready" and "historyContext" in limits:
            workspace["historyContext"] = limits["historyContext"]
        return {"scope": workspace,
                "skills": result, "engines": states,
                "complete": all(row["status"] == "ready" for row in states.values())}


def register_skill_library(app, config, session_dependency):
    library = SkillLibrary(app, config)
    app.state.skill_library = library
    from app import require_gateway_csrf, require_gateway_session
    from personal_skills import register_personal_skills, reconcile
    from skill_access import register_access
    from skill_imports import register_imports
    from skill_guidance import register_guidance
    from skill_trial import register_trials
    register_trials(app, library, require_gateway_csrf, require_gateway_session)
    register_guidance(app, config, require_gateway_session)
    register_imports(app, library, require_gateway_csrf, require_gateway_session)
    register_access(app, config, require_gateway_csrf, require_gateway_session)
    register_personal_skills(app, library, require_gateway_csrf, require_gateway_session)

    def draft_context(principal):
        if not config.local_workspace:
            return None
        context = json.dumps(["skills-tab-v1", principal.owner_id]).encode()
        return hmac.new(config.session_secret, context, hashlib.sha256).hexdigest()

    @app.get("/gateway/skill-library/draft-context")
    async def tab_context(request: Request, response: Response, principal=Depends(require_gateway_session)):
        response.headers["Cache-Control"] = "private, no-store"
        if not config.continuous_frontend:
            raise HTTPException(404, "Not found")
        if principal.origin != config.authority_origin or request.query_params:
            raise HTTPException(403, "Use Skills in General.")
        return {"draftContext": draft_context(principal)}

    @app.post("/gateway/skill-library/packages/compare")
    async def compare(request: Request, response: Response, principal=Depends(require_gateway_csrf)):
        from personal_skills import instructions
        from skill_registry import _LOCK
        response.headers["Cache-Control"] = "private, no-store"
        if not config.continuous_frontend:
            raise HTTPException(404, "Not found")
        if principal.origin != config.authority_origin or request.query_params:
            raise HTTPException(403, "Use Skills in General.")
        data = await instructions(request, limit=4096)
        if (set(data) - {"against"} != {"skillId","installationId","revision","versionRef","target"}
                or type(data["revision"]) is not int or any(not isinstance(v,str) for k,v in data.items() if k != "revision")):
            raise HTTPException(400, "Choose an installed version in Skills.")
        owner, name = principal.owner_id, data["skillId"]
        registry = SkillRegistry(config.state_dir / "skills")
        try:
            with _LOCK:
                row = registry.detail(owner, name)
                if (any(row[k] != data[k] for k in ("installationId","revision","versionRef"))
                        or data["target"] == row["versionRef"] or data["target"] not in row["versions"]):
                    raise ValueError
                def read(ref):
                    from skill_guidance import launcher
                    package = registry.verified_package(owner, name, ref)
                    raw = package["SKILL.md"]
                    if len(raw) > 160*1024:
                        raise HTTPException(413, "These instructions are too large to compare here.")
                    return raw.decode("utf-8-sig"), launcher(package)
                # The active pin and revision still guard the entire comparison.
                # A second stored reference only changes the left-hand side.
                baseline = data.get("against", row["versionRef"])
                from skill_imports import origin_for, version_changes
                changes = version_changes(registry, owner, name, data["target"], against=data.get("against"))
                (old, before), (new, after) = read(baseline), read(data["target"])
                pins = {}
                for key, ref in [("current",baseline), ("proposed",data["target"])]:
                    origin = origin_for(registry, owner, dict(row, versionRef=ref))
                    if origin and origin.pin():
                        pins[key] = origin.pin()
            if require_gateway_session(request).session_hash != principal.session_hash:
                raise HTTPException(401, "Session changed. Reopen Skills.")
            result = {"current":old,"proposed":new}
            if "against" in data:
                result["comparison"] = dict(changes, against=baseline)
            if pins:
                result["sources"] = pins
            if before is not None or after is not None:
                result["actions"] = {"current":before, "proposed":after, "changed":before != after}
            return result
        except (ValueError, KeyError, TypeError, OSError, SkillNotFound):
            raise HTTPException(409, "Couldn’t verify both versions. Refresh Skills.") from None

    @app.post("/gateway/skill-library/packages/manage")
    async def manage(request: Request, response: Response, principal=Depends(require_gateway_csrf)):
        from personal_skills import instructions
        response.headers["Cache-Control"] = "private, no-store"
        if not config.continuous_frontend:
            raise HTTPException(404, "Not found")
        if principal.origin != config.authority_origin or request.query_params:
            raise HTTPException(403, "Use Skills in General.")
        data = await instructions(request)
        switch = data.get("action") == "switch"
        fields = set(data) - ({"switchReview"} if switch else set())
        if (fields != {"action", "target", "skillId", "revision", "scopeRevision", "installationId"}
                or data["action"] not in ("enable", "disable", "switch", "remove")
                or not isinstance(data["skillId"], str)
                or not isinstance(data["installationId"], str)
                or (not isinstance(data["target"], str) if data["action"] == "switch"
                    else data["target"] is not None)):
            raise HTTPException(400, "Review this package in Skills first.")
        if require_gateway_session(request).session_hash != principal.session_hash:
            raise HTTPException(401, "Session changed. Reopen Skills.")
        try:
            from skill_registry import _LOCK
            from skill_permissions import SkillPermissions, _LOCK as policy_lock
            registry = SkillRegistry(config.state_dir / "skills")
            with _LOCK, policy_lock:
                if switch:
                    policy = SkillPermissions(config.state_dir / "skill-permissions")
                    row = registry.detail(principal.owner_id, data["skillId"], workspace="personal")
                    from skill_imports import active_grant
                    expected = switch_context(config, principal, registry, policy, row, data["target"],
                                              active_grant(registry, principal.owner_id, row))
                    provided = data.get("switchReview")
                    if not expected or not isinstance(provided, str) or not hmac.compare_digest(
                            expected.encode(), provided.encode()):
                        raise HTTPException(409, "Access or version changed. Review the version again.")
                if require_gateway_session(request).session_hash != principal.session_hash:
                    raise HTTPException(401, "Session changed. Reopen Skills.")
                registry.manage(
                    principal.owner_id, "personal", data["skillId"], installation_id=data["installationId"],
                    expected_revision=data["revision"], scope_revision=data["scopeRevision"],
                    action=data["action"], target=data["target"])
        except RemovalCleanupPending:
            return {"cleanupPending": True}
        except OSError:
            raise HTTPException(503, "Couldn’t confirm the change. Check the current version in Skills.") from None
        except (ValueError, KeyError, TypeError, SkillNotFound):
            raise HTTPException(409, "Couldn’t verify this package. Refresh Skills and review it again.") from None
        return {"cleanupPending": False}

    @app.get("/gateway/skill-library")
    async def catalog(request: Request, response: Response, principal=Depends(session_dependency)):
        response.headers["Cache-Control"] = "private, no-store"
        if not config.continuous_frontend:
            raise HTTPException(404, "Not found")
        if principal.origin != config.authority_origin:
            raise HTTPException(403, "Application origin required")
        query = list(request.query_params.multi_items())
        if len(query) != 1 or query[0][0] != "dt_workspace" or len(query[0][1]) > 4096:
            raise HTTPException(400, "Use one explicit native workspace selection")
        result = await library.catalog(principal, query[0][1])
        if not query[0][1] and config.local_workspace:
            result["draftContext"] = draft_context(principal)
        def check():
            if require_gateway_session(request).session_hash != principal.session_hash:
                raise HTTPException(401, "Application session expired")
        check()
        try:
            result["skills"] = await reconcile(library, principal, result["skills"], check)
        except (ValueError, KeyError, TypeError, OSError, HTTPException):
            result["engines"]["personal"] = {"status": "unavailable", "httpStatus": 409}
            result["complete"] = False
        check()
        return result
