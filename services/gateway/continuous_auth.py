"""Private edge authorization for the opt-in continuous frontend.

Caddy keeps native HTTP/SSE/WS/file bytes in the original engines. This
endpoint selects credentials from a verified authority session, never caller
headers, and returns them only to the internal forward_auth request.
"""
from __future__ import annotations

import hmac
from urllib.parse import parse_qs, unquote, urlsplit

from fastapi import HTTPException, Request, Response
from identity import deeptutor_session_valid


def decoded_path(uri: str) -> str | None:
    if not uri.startswith('/') or uri.startswith('//'):
        return None
    try:
        path = urlsplit(uri).path
        for _ in range(8):
            decoded = unquote(path, errors='strict')
            if decoded == path:
                break
            path = decoded
        else:
            return None
    except (ValueError, UnicodeError):
        return None
    if '\\' in path or '//' in path or any(ord(char) < 32 for char in path):
        return None
    if any(part in {'.', '..'} for part in path.split('/')):
        return None
    return path


def native_request_path(uri: str, target: str) -> bool:
    path = decoded_path(uri)
    if path is None:
        return False
    if target == 'tutor':
        return path.startswith('/native/tutor/api/') or path == '/native/tutor/ws' or path.startswith('/native/tutor/ws/') or path == '/native/tutor/health/ready' or any(path == prefix or path.startswith(prefix + '/') for prefix in ('/native/tutor/files/library', '/native/tutor/files/outputs', '/native/tutor/files/attachments', '/native/tutor/files/workspace-items'))
    return target == 'classroom' and path.startswith('/api/')


def register_continuous_auth(app, config):
    from app import _origin, require_gateway_session

    @app.get('/gateway/auth/native/{target}')
    async def authorize_native(request: Request, target: str):
        if not config.continuous_frontend or target not in {'tutor', 'classroom'}:
            raise HTTPException(404, 'Not found')
        supplied = request.headers.get('x-gateway-internal-secret', '')
        if not supplied or not hmac.compare_digest(supplied.encode(), config.internal_secret.encode()):
            raise HTTPException(403, 'Trusted edge required')
        here = _origin(request)
        if here != config.authority_origin:
            raise HTTPException(403, 'Application origin required')
        method = request.headers.get('x-forwarded-method', '')
        if method not in {'GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'} or not native_request_path(request.headers.get('x-forwarded-uri', ''), target):
            raise HTTPException(403, 'Invalid native destination')
        destination = urlsplit(request.headers.get('x-forwarded-uri', ''))
        if target == 'tutor' and decoded_path(destination.path).startswith('/native/tutor/ws') and 'token' in parse_qs(destination.query, keep_blank_values=True):
            raise HTTPException(403, 'Native session selection is application-owned')
        origin = request.headers.get('origin')
        if (origin and origin != here) or (method not in {'GET', 'HEAD', 'OPTIONS'} and origin != here) or request.headers.get('sec-fetch-site', '') in {'cross-site', 'same-site'}:
            raise HTTPException(403, 'Same-origin native request required')
        principal = require_gateway_session(request)
        sessions = app.state.gateway_sessions
        if target == 'tutor':
            token = sessions.native_token_for_session(principal)
            if not token or not await deeptutor_session_valid(config.deeptutor_api_origin, config.local_username, token):
                raise HTTPException(401, 'Native session unavailable')
        else:
            try:
                token = app.state.gateway_assertions.sign(principal)
            except RuntimeError:
                raise HTTPException(503, 'Native signing unavailable') from None
        # Expiry/revocation during the async native proof must fail closed.
        current = sessions.principal(request.cookies.get(config.session_cookie), here)
        if current is None or current.session_hash != principal.session_hash:
            raise HTTPException(401, 'Application session expired')
        headers = {'Authorization': 'Bearer ' + token, 'Cache-Control': 'no-store'}
        if target == 'tutor':
            headers['Cookie'] = 'dt_token=' + token  # Original native WS accepts only its cookie.
        return Response(status_code=204, headers=headers)
