"""Authenticated native reference lookup; no copied content or new grants.

The initial registered handlers resolve Tutor workspace/conversation pointers.
Other native kinds stay in their original interfaces until their handlers and
runtime/grant acceptance are complete. No fallback to a broader/default scope.
"""
from dataclasses import dataclass, field
from urllib.parse import quote
import httpx
from fastapi import Depends, HTTPException, Request
from merge_contracts.study_context import NativeReference
from study_context import StudyContext, parse_pointer
from deeptutor_client import DeepTutorClient, TutorUnavailable


@dataclass(frozen=True)
class NativeActorBinding:
    gateway_subject: str = field(repr=False)
    native_id: str = field(repr=False)


class TutorContextResolver:
    def __init__(self, app, config):
        self.app, self.config, self.transport = app, config, None

    async def _read(self, client, path, *, params=None):
        try:
            response = await client.get(path, params=params)
            if response.status_code in (401, 403, 404):
                raise HTTPException(response.status_code, "This native reference is unavailable")
            if response.status_code != 200:
                raise HTTPException(502, "The learning engine could not resolve this reference")
            value = response.json()
            if not isinstance(value, dict):
                raise ValueError()
            return value
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "The learning engine is unavailable. Try again") from None

    def owner_client(self, principal):
        token = self.app.state.gateway_sessions.native_token_for_session(principal)
        if not token:
            raise HTTPException(401, "The native session is unavailable")
        try:
            return DeepTutorClient(self.config.deeptutor_api_origin, token, transport=self.transport)
        except (TutorUnavailable, ValueError):
            raise HTTPException(503, "The learning engine connection is unavailable") from None

    async def verify_owner(self, client, principal):
        status = await self._read(client, "/api/auth/status")
        if (status.get("enabled") is not True or status.get("authenticated") is not True
            or status.get("username") != self.config.local_username
            or not isinstance(status.get("user_id"), str) or not status["user_id"]):
            raise HTTPException(401, "The native owner could not be verified")
        return NativeActorBinding(principal.subject, status["user_id"])

    async def resolve(self, principal, reference, workspace):
        if reference.engine != "tutor" or reference.kind not in ("workspace", "conversation"):
            raise HTTPException(409, "This native reference kind is not available in shared context yet")
        if reference.kind == "workspace":
            if workspace is not None:
                raise HTTPException(400, "A workspace reference has no containing workspace")
            scope = reference
        else:
            if workspace is None or (workspace.engine, workspace.kind) != ("tutor", "workspace"):
                raise HTTPException(400, "Conversation references require their explicit native workspace")
            scope = workspace
        if reference.kind == "conversation" and reference.id in (".", ".."):
            # URL libraries normalize these path segments before the native API.
            raise HTTPException(404, "This native conversation is unavailable")
        async with self.owner_client(principal).http() as client:
            actor = await self.verify_owner(client, principal)
            catalog = await self._read(client, "/api/settings/workspace/registrations")
            rows = catalog.get("workspaces")
            if not isinstance(rows, list) or not all(isinstance(row, dict) and isinstance(row.get("workspace_id"), str) for row in rows):
                raise HTTPException(502, "The native workspace catalogue was incomplete")
            # General's empty execution scope is an alias, not its catalogue ID.
            # Native kind, never a caller label or guessed UUID, identifies it.
            matches = [row for row in rows if row.get("kind") == "general"] if scope.id == "" else [row for row in rows if row["workspace_id"] == scope.id]
            if not matches:
                raise HTTPException(404, "This native workspace is unavailable")
            if len(matches) != 1:
                raise HTTPException(502, "The native workspace reference was ambiguous")
            canonical_workspace = NativeReference("tutor", "workspace", matches[0]["workspace_id"])
            if reference.kind == "conversation":
                value = await self._read(client, "/api/sessions/" + quote(reference.id, safe="") + "/organization", params={"dt_workspace": scope.id})
                session = value.get("session")
                if not isinstance(session, dict) or session.get("id") != reference.id:
                    raise HTTPException(502, "The native conversation reference did not match")
        canonical_reference = canonical_workspace if reference.kind == "workspace" else reference
        return actor, {
            "reference": reference.to_payload(),
            "workspace": workspace.to_payload() if workspace else None,
            "resolvedReference": canonical_reference.to_payload(),
            "resolvedWorkspace": canonical_workspace.to_payload(),
        }


def register_context_resolution(app, config, session_dependency, write_dependency, json_body):
    resolver = TutorContextResolver(app, config)
    app.state.native_context_resolver = resolver
    service = StudyContext(app, resolver)
    app.state.study_context = service

    def enabled(principal):
        if not config.continuous_frontend:
            raise HTTPException(404, "Not found")
        if principal.origin != config.authority_origin:
            raise HTTPException(403, "Application origin required")

    def still_current(request, principal):
        from app import require_gateway_session
        current = require_gateway_session(request)
        if current.session_hash != principal.session_hash:
            raise HTTPException(401, "Application session expired")

    @app.get("/gateway/study-context")
    async def current(request: Request, principal=Depends(session_dependency)):
        enabled(principal)
        result = await service.read(principal)
        still_current(request, principal)
        return result

    @app.post("/gateway/study-context/select")
    async def select(request: Request, principal=Depends(write_dependency)):
        enabled(principal)
        value = await json_body(request)
        if set(value) != {"revision", "reference", "workspace"}:
            raise HTTPException(400, "Use only the study context revision and native pointer")
        service.begin(principal, value["revision"])
        reference, workspace = parse_pointer({key: value[key] for key in ("reference", "workspace")})
        actor, resolved = await resolver.resolve(principal, reference, workspace)
        still_current(request, principal)
        return service.save(principal, value["revision"], actor, resolved)


    @app.post("/gateway/study-context/resolve")
    async def resolve(request: Request, principal=Depends(write_dependency)):
        enabled(principal)
        reference, workspace = parse_pointer(await json_body(request))
        _, result = await resolver.resolve(principal, reference, workspace)
        # Revocation/expiry while the original engine resolves must fail closed.
        still_current(request, principal)
        return result

    from learner_settings import register_learner_settings
    register_learner_settings(app, write_dependency, json_body, enabled, still_current)

    from material_resolution import register_material_resolution
    register_material_resolution(app,config,write_dependency,enabled,still_current)
    from material_selection import register_material_selection
    register_material_selection(app,session_dependency,write_dependency,enabled,still_current)
