"""Read native availability for server-rendered pages without copying engine state."""
import httpx
from fastapi import Depends, HTTPException, Request


class NativeAvailability:
    def __init__(self, app, config):
        self.app, self.config, self.transport = app, config, None

    async def classroom(self, principal):
        origin = self.config.openmaic_api_origin
        if not origin:
            raise HTTPException(503, 'Classroom is unavailable')
        try:
            token = self.app.state.gateway_assertions.sign(principal)
            async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False, transport=self.transport) as client:
                async def read(path):
                    headers = {'Authorization': 'Bearer ' + token}
                    response = await client.get(origin + path, headers=headers)
                    if response.status_code in {401, 403}:
                        raise HTTPException(response.status_code, 'Classroom did not authorize this page')
                    if response.status_code != 200:
                        raise HTTPException(503, 'Classroom availability could not load')
                    return response.json()
                runtime = await read('/api/agent/runtime')
                if not isinstance(runtime, dict) or any(type(runtime.get(key)) is not bool for key in ('enabled', 'runtimeEnabled', 'persistence')):
                    raise ValueError('Invalid native availability')
                enabled = runtime.get('sandboxWorkspace')
                if type(enabled) is not bool: raise ValueError('Native page-gate projection is unavailable')
                return {'agentRuntime': runtime['enabled'], 'serverPersistence': runtime['persistence'], 'sandboxWorkspace': enabled}
        except (httpx.HTTPError, ValueError, KeyError, TypeError, RuntimeError):
            raise HTTPException(503, 'Classroom availability could not load') from None


def register_native_availability(app, config, session_dependency):
    service = NativeAvailability(app, config)
    app.state.native_availability = service

    @app.get('/gateway/engines/classroom/availability')
    async def availability(request: Request, principal=Depends(session_dependency)):
        from app import _origin
        if not config.continuous_frontend: raise HTTPException(404, 'Not found')
        if _origin(request) != config.authority_origin: raise HTTPException(403, 'Application origin required')
        return await service.classroom(principal)
