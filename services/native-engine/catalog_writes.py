"""Compare a Camus review and commit with the original single-worker Chat API."""
import hashlib
import json

from fastapi import APIRouter, Depends, Header, HTTPException

from deeptutor.api.routers import settings


def check_removal(catalog):
    # The only whole-service write Camus needs is restoring a blank Chat
    # default. A Partner or a saved draft may have changed since preflight.
    from deeptutor.api.routers.partners import visible_partners

    llm = catalog["services"]["llm"]
    draft = settings.get_settings_draft_service().load().get("catalog") or {}
    pending = draft.get("services", {})
    if any(key in pending and pending[key] != catalog["services"].get(key) for key in ("llm", "task")):
        raise HTTPException(412, "Review pending model changes first.")
    ids = {p["id"] for p in llm["profiles"]}
    for partner in visible_partners():
        for field in ("llm_selection", "backup_llm_selection"):
            if (partner.get(field) or {}).get("profile_id") in ids:
                raise HTTPException(412, "A Partner uses this model.")


def install_catalog_writes(app, require_admin, auth_enabled):
    router = APIRouter(prefix="/api/settings/camus/apply", dependencies=[Depends(require_admin)])

    async def commit(handler, payload, expected):
        if not auth_enabled():
            raise HTTPException(404, "Not found")
        settings._require_settings_admin()
        service = settings.get_model_catalog_service()
        # The three pinned async handlers execute synchronously with no yield.
        # Hold the original catalog RLock through their normal load/merge/save.
        with service._lock:
            catalog = service.load()
            public = settings.redact_catalog_secrets(catalog)
            encoded = json.dumps(public, sort_keys=True, separators=(",", ":")).encode()
            if expected != '"' + hashlib.sha256(encoded).hexdigest() + '"':
                raise HTTPException(412, "Review the updated model settings.")
            if handler is settings.apply_catalog_service:
                if payload.service != "llm" or payload.config.get("profiles") != []:
                    raise HTTPException(400, "Expected a blank Chat default.")
                check_removal(catalog)
            await handler(payload)
        return {"applied": True}

    @router.post("/registry")
    async def registry(payload: settings.RegistryEditPayload, if_match: str = Header()):
        return await commit(settings.apply_registry_edit, payload, if_match)

    @router.post("/provider")
    async def provider(payload: settings.ProviderEditPayload, if_match: str = Header()):
        return await commit(settings.apply_provider_edit, payload, if_match)

    @router.post("/service")
    async def service(payload: settings.CatalogServicePayload, if_match: str = Header()):
        return await commit(settings.apply_catalog_service, payload, if_match)

    app.include_router(router, include_in_schema=False)
