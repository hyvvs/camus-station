"""One fixed native Server Action; never run native database code in the UI host."""
import json
from urllib.parse import urlsplit
import httpx
from fastapi import Depends, HTTPException, Request, Response

class NativeActions:
    def __init__(self, app, config):
        self.app, self.config, self.transport = app, config, None

    async def delete_workspace(self, principal, session_id):
        config = self.config
        if not config.openmaic_api_origin or not config.openmaic_delete_workspace_action:
            raise HTTPException(503, 'Classroom action build is unavailable')
        headers = {'Authorization': 'Bearer ' + self.app.state.gateway_assertions.sign(principal),
                   'Origin': config.authority_origin,
                   'X-Forwarded-Host': urlsplit(config.authority_origin).netloc,
                   'Next-Action': config.openmaic_delete_workspace_action,
                   'Accept': 'text/x-component', 'Content-Type': 'text/plain;charset=UTF-8'}
        # React encodeReply encodes this one string argument as a JSON array.
        # Only the native RSC codec decodes the unchanged action response.
        try:
            async with httpx.AsyncClient(timeout=20, trust_env=False, follow_redirects=False, transport=self.transport) as client:
                async with client.stream('POST', config.openmaic_api_origin + '/workspace', headers=headers,
                                         content=json.dumps([session_id], ensure_ascii=True).encode()) as response:
                    if response.status_code in {401, 403}:
                        raise HTTPException(response.status_code, 'Classroom did not authorize this action')
                    if not response.headers.get('content-type', '').startswith('text/x-component') or response.headers.get('x-action-redirect'):
                        raise HTTPException(502, 'Classroom action build changed; refresh before retrying')
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > 65536:
                            raise HTTPException(502, 'Classroom action result was unexpected; refresh before retrying')
                    return Response(bytes(body), status_code=response.status_code, media_type='text/x-component')
        except httpx.HTTPError:
            raise HTTPException(502, 'Could not confirm the action result. Refresh before retrying.') from None


def register_native_actions(app, config, csrf_dependency, json_body):
    service = NativeActions(app, config)
    app.state.native_actions = service

    @app.post('/gateway/engines/classroom/actions/delete-workspace')
    async def delete(request: Request, principal=Depends(csrf_dependency)):
        from app import _origin
        if not config.continuous_frontend: raise HTTPException(404, 'Not found')
        if _origin(request) != config.authority_origin: raise HTTPException(403, 'Application origin required')
        body = await json_body(request)
        if set(body) != {'id'} or not isinstance(body['id'], str) or len(body['id']) > 512:
            raise HTTPException(400, 'Invalid workspace session')
        return await service.delete_workspace(principal, body['id'])
