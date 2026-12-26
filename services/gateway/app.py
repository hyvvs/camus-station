"""FastAPI identity gateway, no public listener created by import.

Container/proxy contract: Caddy preserves /gateway/* and Host, offers only
configured first-party origins, denies direct /gateway/auth/openmaic/assertion,
strips caller Authorization/identity headers and injects the internal secret
to forward_auth. Browser cookies are HOST-ONLY; no cross-.localhost cookie
sharing is presumed. See identity.py for the exact credential and SSO model.

Example local invocation (operator-provisioned environment, never commit
actual credentials): uvicorn app:create_app --factory --host 127.0.0.1 --port 8000
The default ASGI app fails closed without complete required environment.
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
from urllib.parse import quote

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
import httpx

from identity import (
    GatewayConfig, GatewayPrincipal, GatewaySessions, OpenMaicAssertions,
    deeptutor_native_login, deeptutor_native_status, deeptutor_session_valid, verify_password,
    SESSION_SECONDS, SSO_DESTINATIONS, sso_destination,
)


_BODY_MAX = 4096
_CSRF_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,128}\Z")
_SSO_PATTERN = re.compile(r"[A-Za-z0-9_.-]{24,128}\Z")


def _cookies(response: Response, config: GatewayConfig, session: str, csrf: str) -> None:
    response.set_cookie(
        config.session_cookie, session, max_age=SESSION_SECONDS, path="/",
        secure=config.secure_cookies, httponly=True, samesite="lax",
    )
    response.set_cookie(
        config.csrf_cookie, csrf, max_age=SESSION_SECONDS, path="/",
        secure=config.secure_cookies, httponly=True, samesite="lax",
    )


def _clear(response: Response, config: GatewayConfig) -> None:
    for name in (config.session_cookie, config.csrf_cookie, config.sso_cookie):
        response.delete_cookie(name, path="/", secure=config.secure_cookies, httponly=True, samesite="lax")


def _origin(request: Request) -> str:
    """Get an allowlisted external origin from Host, never X-Forwarded-Host.

    Caddy MUST preserve the browser-facing Host. An internal gateway hostname
    is not accepted as a browser identity origin.
    """
    config: GatewayConfig = request.app.state.gateway_config
    host = request.headers.get("host", "").lower()
    scheme = "http" if config.dev_http else "https"
    origin = f"{scheme}://{host}"
    if origin not in config.allowed_origins:
        raise HTTPException(status_code=403, detail="Unrecognized gateway host")
    return origin


def _principal(request: Request, *, optional: bool = False) -> GatewayPrincipal | None:
    config: GatewayConfig = request.app.state.gateway_config
    origin = _origin(request)
    found = request.app.state.gateway_sessions.principal(request.cookies.get(config.session_cookie), origin)
    if found is None and not optional:
        raise HTTPException(status_code=401, detail="Sign in required")
    return found


def require_gateway_session(request: Request) -> GatewayPrincipal:
    """FastAPI Depends() for future skill/chat routers.

    Returns authenticated, host-bound `owner_id` / `subject`, never a
    DeepTutor JWT. The trusted router still checks workspace membership.
    Do not serialize `session_hash` or `native_token_ciphertext`.
    """
    principal = _principal(request)
    assert principal is not None
    return principal


def require_session(request: Request) -> GatewayPrincipal:
    """Stable dependency alias for future gateway routers."""
    return require_gateway_session(request)


def _require_origin(request: Request) -> None:
    if request.headers.get("origin") != _origin(request):
        raise HTTPException(status_code=403, detail="Invalid request origin")


def _csrf(request: Request, principal: GatewayPrincipal | None = None) -> None:
    config: GatewayConfig = request.app.state.gateway_config
    header = request.headers.get("x-csrf-token")
    cookie = request.cookies.get(config.csrf_cookie)
    sessions: GatewaySessions = request.app.state.gateway_sessions
    if not (
        header and _CSRF_PATTERN.fullmatch(header)
        and sessions.csrf_cookie_equal(header, cookie)
        and (principal is None or sessions.csrf_valid(header, principal))
    ):
        raise HTTPException(status_code=403, detail="CSRF verification failed")


def require_gateway_csrf(request: Request) -> GatewayPrincipal:
    """FastAPI dependency for authenticated write routes: origin + CSRF."""
    _require_origin(request)
    principal = require_gateway_session(request)
    _csrf(request, principal)
    return principal


async def _json_body(request: Request) -> dict:
    if request.headers.get("content-type", "").split(";", 1)[0].lower() != "application/json":
        raise HTTPException(status_code=415, detail="Use application/json")
    if request.headers.get("content-length", "").isdigit() and int(
        request.headers["content-length"]
    ) > _BODY_MAX:
        raise HTTPException(status_code=413, detail="Request body too large")
    body = await request.body()
    if len(body) > _BODY_MAX:
        raise HTTPException(status_code=413, detail="Request body too large")
    try:
        value = json.loads(body)
    except (ValueError, UnicodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON") from None
    if type(value) is not dict:
        raise HTTPException(status_code=400, detail="Expected JSON object")
    return value


def _set_native_cookie(response: Response, config: GatewayConfig, native: str) -> None:
    """Set ONLY the real native backend-issued dt_token on the tutor origin."""
    response.set_cookie(
        "dt_token", native, path="/", max_age=SESSION_SECONDS,
        secure=config.secure_cookies, httponly=True, samesite="lax",
    )


def create_app(config: GatewayConfig | None = None) -> FastAPI:
    """Construct a configured identity gateway; missing required config fails."""
    config = GatewayConfig.from_env() if config is None else config
    config.validate()
    sessions = GatewaySessions(config)
    assertions = OpenMaicAssertions(config)
    app = FastAPI(
        title="Local learning gateway",
        description="Single local-owner session and adapter API; no public deployment authorization",
        version="0.1.0",
        docs_url=None, redoc_url=None, openapi_url=None,
    )
    app.state.gateway_config = config
    app.state.gateway_sessions = sessions
    app.state.gateway_assertions = assertions

    from continuous_auth import register_continuous_auth
    register_continuous_auth(app, config)
    from native_actions import register_native_actions
    register_native_actions(app, config, require_gateway_csrf, _json_body)
    from native_availability import register_native_availability
    register_native_availability(app, config, require_gateway_session)
    from context_resolution import register_context_resolution
    register_context_resolution(app, config, require_gateway_session, require_gateway_csrf, _json_body)
    from skill_library import register_skill_library
    register_skill_library(app, config, require_gateway_session)

    from desktop import register_desktop
    register_desktop(app, config, require_gateway_session, require_gateway_csrf, _json_body)
    from connections import register_connections
    register_connections(app, config, require_gateway_session, require_gateway_csrf)
    from provider_bridge import register_provider_bridge
    register_provider_bridge(app, config)
    from native_settings import register_native_settings
    register_native_settings(app, config, require_gateway_session, require_gateway_csrf)
    from capability_readiness import register_capability_readiness
    register_capability_readiness(app, config, require_gateway_session)
    from model_routing import register_model_routing
    register_model_routing(app, config, require_gateway_session, require_gateway_csrf)
    from chatgpt_login import register_chatgpt_login
    register_chatgpt_login(app, config)
    from workspace import register_workspace
    register_workspace(app, config)

    @app.middleware("http")
    async def secure_headers(request: Request, call_next):
        # Never log credentials, session tokens, native JWTs or learner content.
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        return response

    @app.get("/gateway/health")
    def health():
        return {
            "status": "ok", "identityMode": "explicit-single-local-owner",
            "upstreamSSOVerified": False, "publicDeploymentApproved": False,
        }

    @app.get("/gateway/auth/csrf")
    def csrf_endpoint(request: Request, response: Response):
        _origin(request)
        principal = _principal(request, optional=True)
        # A read from another panel/window must not invalidate an in-flight
        # write. Reuse only a well-formed cookie bound to this live session;
        # missing/tampered cookies still rotate and old-session tokens fail.
        cookie = request.cookies.get(config.csrf_cookie)
        valid = principal and cookie and _CSRF_PATTERN.fullmatch(cookie) and sessions.csrf_valid(cookie, principal)
        token = cookie if valid else sessions.rotate_csrf(principal) if principal else secrets.token_urlsafe(32)
        response.set_cookie(
            config.csrf_cookie, token, path="/", max_age=SESSION_SECONDS,
            secure=config.secure_cookies, httponly=True, samesite="lax",
        )
        return {"csrfToken": token, "authenticated": principal is not None}

    @app.post("/gateway/auth/login")
    async def login(request: Request, response: Response):
        if config.local_workspace:raise HTTPException(409,"This personal workspace opens directly. Connect AI in Settings.")
        _require_origin(request)
        _csrf(request)
        body = await _json_body(request)
        username, password = body.get("username"), body.get("password")
        if (
            type(username) is not str or type(password) is not str
            or len(username) > 128 or len(password) > 1024
        ):
            raise HTTPException(status_code=400, detail="Invalid credentials format")
        source = request.client.host if request.client else "unknown"
        source_key = source + ":" + config.local_username
        if not sessions.login_allowed(source_key):
            raise HTTPException(status_code=429, detail="Too many sign-in attempts")
        # Always do the expensive password check even when username mismatches.
        correct = verify_password(password, config.password_verifier)
        if not (hmac.compare_digest(username, config.local_username) and correct):
            sessions.login_failure(source_key)
            raise HTTPException(status_code=401, detail="Invalid credentials")

        native_token = None
        if config.deeptutor_sync_login:
            try:
                native_token = await deeptutor_native_login(
                    config.deeptutor_api_origin, username, password
                )
            except (httpx.HTTPError, PermissionError, ValueError, KeyError):
                # A successful gateway password is NOT evidence native login
                # succeeded. Do not mint a gateway session when strict sync
                # was required and the native backend cannot verify the user.
                raise HTTPException(status_code=503, detail="Native tutor sign-in unavailable") from None

        sessions.login_success(source_key)
        sessions.revoke_all(config.local_subject)  # rotate all previously-issued browser sessions
        session_token, csrf_token = sessions.issue(_origin(request), native_token)
        _cookies(response, config, session_token, csrf_token)
        return {
            "authenticated": True, "ownerId": config.local_subject,
            "nativeDeeptutorCredentialProvisioned": native_token is not None,
            "csrfToken": csrf_token,
        }

    @app.get("/gateway/auth/session")
    def session(request: Request):
        principal = _principal(request, optional=True)
        return {
            "authenticated": principal is not None,
            "ownerId": principal.owner_id if principal else None,
            "nativeDeeptutorCredentialProvisioned":
                bool(principal and principal.native_token_ciphertext),
            "crossHostSessionAutomatic": False,
            "mode":"local-workspace" if config.local_workspace else "account",
        }

    @app.post("/gateway/auth/logout")
    async def logout(request: Request, response: Response):
        if config.local_workspace:raise HTTPException(409,"Disconnect an AI provider in Settings; this personal workspace has no local sign-in.")
        _require_origin(request)
        principal = require_gateway_session(request)
        _csrf(request, principal)
        app.state.chatgpt.cancel(principal.owner_id)
        sessions.revoke_all(principal.subject)
        await app.state.provider_bridge.cancel_owner(principal.owner_id)
        confirmed=await app.state.chatgpt.sign_out(principal.owner_id)
        _clear(response, config)
        if _origin(request) == config.target_origins.get("tutor"):
            response.delete_cookie(
                "dt_token", path="/", secure=config.secure_cookies,
                httponly=True, samesite="lax",
            )
        return {
            "authenticated": False, "gatewaySessionsRevoked": True,
            "upstreamNativeLogoutVerified": False,
            "chatgptRevocationConfirmed": confirmed,
            "message": "Signed out" if confirmed else "Signed out locally. Remote ChatGPT revocation was not confirmed; disconnect this app in ChatGPT Settings.",
        }

    @app.get("/gateway/auth/adapters")
    async def adapters(principal: GatewayPrincipal = Depends(require_gateway_session)):
        status = await deeptutor_native_status(config.deeptutor_api_origin)
        return {
            "deeptutor": {
                **status,
                "sameCredentialModeConfigured": config.deeptutor_sync_login,
                "nativeCredentialProvisioned": bool(principal.native_token_ciphertext),
                "automaticGeneralSSO": False,
            },
            "openmaic": {
                "signedAssertionAvailable": assertions.private_key is not None,
                "hostVerifierRegistered": False,
                "nativeOwnerSessionVerified": False,
            },
        }

    @app.get("/gateway/auth/verify")
    def verify(request: Request):
        """Private, host-specific Caddy forward_auth: valid gateway cookie only.

        On /tutor/* this MUST be applied in addition to DeepTutor's own native
        dt_token validation. A 204 never mints/forwards an upstream token.
        """
        _origin(request)
        internal = request.headers.get("x-gateway-internal-secret", "")
        if not (internal and hmac.compare_digest(internal, config.internal_secret)):
            raise HTTPException(status_code=403, detail="Trusted proxy required")
        require_gateway_session(request)
        return Response(status_code=204)

    @app.get("/gateway/auth/jwks")
    def jwks():
        # Public keys are intentionally available to private Docker DNS host
        # verifiers at gateway:8000; no session or private key is exposed.
        try:
            return assertions.public_jwks()
        except RuntimeError:
            raise HTTPException(status_code=503, detail="Signing not configured") from None

    @app.get("/gateway/auth/openmaic/assertion")
    def openmaic_assertion(request: Request):
        if _origin(request) != config.target_origins.get("classroom"):
            raise HTTPException(status_code=403, detail="Classroom origin required")
        internal = request.headers.get("x-gateway-internal-secret", "")
        if not (internal and hmac.compare_digest(internal, config.internal_secret)):
            raise HTTPException(status_code=403, detail="Trusted proxy required")
        principal = require_gateway_session(request)
        try:
            token = assertions.sign(principal)
        except RuntimeError:
            raise HTTPException(status_code=503, detail="Signing not configured") from None
        # This must be called ONLY by Caddy forward_auth. Caddy copies this
        # response header as the upstream Authorization header, and blocks
        # public direct access to this route. Never expose token in JSON.
        return Response(
            status_code=204,
            headers={"Authorization": "Bearer " + token},
        )

    @app.get("/gateway/auth/sso/start")
    async def sso_start(request: Request, target: str, dest: str = "home"):
        here = _origin(request)
        if config.target_origins.get(target) != here or not sso_destination(target, dest):
            raise HTTPException(status_code=400, detail="Unknown SSO target")
        if target == "tutor" and not config.deeptutor_sync_login:
            raise HTTPException(status_code=503, detail="Native tutor login bridge is not configured")
        principal = _principal(request, optional=True)
        if principal is not None:
            reusable = target == "classroom"
            if target == "tutor":
                native = sessions.native_token_for_session(principal)
                cookie = request.cookies.get("dt_token", "")
                reusable = bool(native and cookie and hmac.compare_digest(native.encode(), cookie.encode())
                                and await deeptutor_session_valid(config.deeptutor_api_origin, config.local_username, native))
            # Recheck after the native probe: expiry/revocation can occur while awaiting it.
            if reusable and _principal(request, optional=True) is not None:
                return RedirectResponse(sso_destination(target, dest), status_code=303)
        state = sessions.create_sso_state(target, dest)
        where = (
            config.authority_origin + "/gateway/auth/sso/authorize?target=" + quote(target)
            + "&dest=" + quote(dest) + "&state=" + quote(state)
        )
        response = RedirectResponse(where, status_code=303)
        response.set_cookie(
            config.sso_cookie, state, path="/", max_age=120,
            secure=config.secure_cookies, httponly=True, samesite="lax",
        )
        return response

    @app.get("/gateway/auth/sso/authorize")
    def sso_authorize(request: Request, target: str, state: str, dest: str = "home"):
        if _origin(request) != config.authority_origin:
            raise HTTPException(status_code=403, detail="Authority origin required")
        if (
            target not in config.target_origins
            or not _SSO_PATTERN.fullmatch(state)
            or not sessions.validate_sso_state(target, dest, state)
        ):
            raise HTTPException(status_code=400, detail="Invalid SSO request")
        principal = _principal(request, optional=True)
        if principal is None and config.local_workspace:
            nonce=secrets.token_urlsafe(24)
            script="""(async()=>{try{const c=await fetch('/gateway/auth/csrf',{credentials:'same-origin'});const {csrfToken}=await c.json();const r=await fetch('/gateway/workspace/open',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrfToken},body:'{}'});if(!r.ok)throw new Error();location.reload();}catch{document.getElementById('status').textContent='Your workspace could not open. Reload to try again.';}})();"""
            return HTMLResponse('<!doctype html><title>Opening workspace</title><p id="status">Opening your workspace...</p><script nonce="'+nonce+'">'+script+'</script>',headers={"Content-Security-Policy":"default-src 'none'; connect-src 'self'; script-src 'nonce-"+nonce+"'; frame-ancestors 'none'; base-uri 'none'"})
        if principal is None:raise HTTPException(401,"Sign in required")
        if target == "tutor" and (
            not config.deeptutor_sync_login or not principal.native_token_ciphertext
        ):
            raise HTTPException(status_code=503, detail="Native tutor session is unavailable")
        code = sessions.create_sso_code(principal, target, dest, state)
        # A one-time authorization code belongs in a URL FRAGMENT (not sent
        # to HTTP servers/access logs); the target submits it in a POST body.
        return RedirectResponse(
            config.target_origins[target] + "/gateway/auth/sso/callback#code=" + quote(code)
            + "&state=" + quote(state), status_code=303,
        )

    @app.get("/gateway/auth/sso/callback")
    def sso_callback_page(request: Request):
        here = _origin(request)
        if here not in config.target_origins.values():
            raise HTTPException(status_code=403, detail="SSO target origin required")
        nonce = secrets.token_urlsafe(24)
        # No interpolated user strings in the trusted callback script; remove
        # the fragment from history before the origin-checked POST.
        html = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="referrer" content="no-referrer"><title>Completing sign-in</title>
</head><body><p id="status" role="status">Completing sign-in…</p>
""" + f'<script nonce="{nonce}">' + """(async () => {
  const params = new URLSearchParams(location.hash.slice(1));
  history.replaceState(null, '', location.pathname);
  const code = params.get('code'), state = params.get('state');
  if (!code || !state) { document.getElementById('status').textContent = 'Sign-in link missing.'; return; }
  try {
    const response = await fetch('/gateway/auth/sso/consume', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({code, state})
    });
    if (!response.ok) throw new Error('Sign-in exchange failed');
    const result = await response.json();
    location.replace(result.navigateTo);
  } catch {
    document.getElementById('status').textContent = 'Sign-in failed. Start again.';
  }
})();</script></body></html>"""
        return HTMLResponse(
            html,
            headers={"Content-Security-Policy": (
                f"default-src 'none'; script-src 'nonce-{nonce}'; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            )},
        )

    @app.post("/gateway/auth/sso/consume")
    async def sso_consume(request: Request):
        _require_origin(request)
        body = await _json_body(request)
        code, state = body.get("code"), body.get("state")
        here = _origin(request)
        targets = {value: key for key, value in config.target_origins.items()}
        target = targets.get(here)
        cookie = request.cookies.get(config.sso_cookie)
        if not (
            target and type(code) is str and type(state) is str
            and _SSO_PATTERN.fullmatch(code) and _SSO_PATTERN.fullmatch(state)
            and cookie and hmac.compare_digest(state, cookie)
        ):
            raise HTTPException(status_code=403, detail="SSO state verification failed")
        try:
            encrypted_native, destination = sessions.consume_sso_code(code, target, state)
        except PermissionError:
            raise HTTPException(status_code=403, detail="Invalid or consumed SSO authorization") from None
        session_token, csrf_token = sessions.issue(here, encrypted_native=encrypted_native)
        # Browser callback navigates to the fixed upstream root after this
        # POST succeeds. No open redirect or authentication code in access logs.
        response = JSONResponse({
            "authenticated": True, "target": target, "navigateTo": destination,
        })
        _cookies(response, config, session_token, csrf_token)
        response.delete_cookie(
            config.sso_cookie, path="/", secure=config.secure_cookies,
            httponly=True, samesite="lax",
        )
        if target == "tutor" and encrypted_native:
            principal = sessions.principal(session_token, here)
            assert principal is not None
            native = sessions.native_token(principal)
            if native is None:
                raise HTTPException(status_code=403, detail="No native session")
            _set_native_cookie(response, config, native)
        return response

    from chat_api import make_chat_router, register_skill_check
    register_skill_check(app)
    app.include_router(make_chat_router(require_gateway_session, require_gateway_csrf))
    return app


# Uvicorn resolves this lazily with '--factory' via app:create_app; avoiding
# import-time configuration means unit tests can inject private test settings
# and no default unconfigured instance accidentally opens an auth bypass.
