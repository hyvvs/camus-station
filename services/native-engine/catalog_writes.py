"""Compare a Camus review and commit with the original single-worker Chat API."""
import hashlib
import hmac
import json
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException

from deeptutor.api.routers import settings
from deeptutor.services import auth


# Local auth supplies an installation-specific key. On other auth backends
# a worker restart expires pending reviews instead of using a public salt.
_FALLBACK = secrets.token_bytes(32)


def reviewed_catalog(catalog):
    key = auth.AUTH_SECRET.encode() if auth.AUTH_SECRET else _FALLBACK
    encoded = json.dumps(catalog, sort_keys=True, separators=(",", ":")).encode()
    revision = hmac.digest(key, b"camus.catalog.review.v1\0" + encoded, "sha256").hex()
    return {**settings.redact_catalog_secrets(catalog), "_camus_revision": revision}


def check_managed_key(catalog, expected):
    llm = catalog["services"]["llm"]
    profile = next((p for p in llm["profiles"] if p["id"] == llm.get("active_profile_id")), {})
    key = profile.get("api_key")
    if not key or not expected or not hmac.compare_digest(
        hashlib.sha256(key.encode()).hexdigest().encode(), expected.encode()
    ):
        raise HTTPException(412, "The managed connection changed.")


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
    router = APIRouter(prefix="/api/settings/camus", dependencies=[Depends(require_admin)])

    def authorized_service():
        if not auth_enabled():
            raise HTTPException(404, "Not found")
        settings._require_settings_admin()
        return settings.get_model_catalog_service()

    @router.get("/review")
    async def review(x_camus_managed: str | None = Header(None)):
        from deeptutor.services.model_selection.tasks import task_kind_payload

        catalog = authorized_service().load()
        if x_camus_managed is not None:
            check_managed_key(catalog, x_camus_managed)
        return {"catalog": reviewed_catalog(catalog), "task_kinds": task_kind_payload()}

    async def commit(handler, payload, expected, managed=None):
        service = authorized_service()
        # The three pinned async handlers execute synchronously with no yield.
        # Hold the original catalog RLock through their normal load/merge/save.
        with service._lock:
            catalog = service.load()
            public = reviewed_catalog(catalog)
            encoded = json.dumps(public, sort_keys=True, separators=(",", ":")).encode()
            if expected != '"' + hashlib.sha256(encoded).hexdigest() + '"':
                raise HTTPException(412, "Review the updated model settings.")
            if handler is settings.apply_catalog_service:
                if payload.service != "llm" or payload.config.get("profiles") != []:
                    raise HTTPException(400, "Expected a blank Chat default.")
                check_managed_key(catalog, managed)
                check_removal(catalog)
            await handler(payload)
        return {"applied": True}

    @router.post("/apply/registry")
    async def registry(payload: settings.RegistryEditPayload, if_match: str = Header()):
        return await commit(settings.apply_registry_edit, payload, if_match)

    @router.post("/apply/provider")
    async def provider(payload: settings.ProviderEditPayload, if_match: str = Header()):
        return await commit(settings.apply_provider_edit, payload, if_match)

    @router.post("/apply/service")
    async def service(payload: settings.CatalogServicePayload, if_match: str = Header(),
                      x_camus_managed: str | None = Header(None)):
        return await commit(settings.apply_catalog_service, payload, if_match, x_camus_managed)

    app.include_router(router, include_in_schema=False)
