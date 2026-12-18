"""Canonical connection records and official account API. No provider secrets in views."""
from __future__ import annotations
from contextlib import contextmanager
import json
import re
import secrets
from urllib.parse import urlsplit, urlencode
from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse
from credential_vault import CredentialVault, RevisionConflict
from chatgpt import ChatGPTService, ConnectionError
from desktop import source_file

CAPABILITIES = ('chat','reasoning','vision','embedding','search','speech','transcription','image','video')


def public_provider(record):
    return {key:record.get(key) for key in ('id','revision','name','kind','endpoint','models','capabilities')} | {'hasKey':bool(record.get('apiKey'))}


def validate_provider(raw, old=None):
    if type(raw) is not dict or set(raw) - {'id','revision','name','kind','endpoint','models','capabilities','apiKey'}:
        raise ValueError('Invalid connection fields')
    if not isinstance(raw.get('name'),str) or not isinstance(raw.get('endpoint'),str):
        raise ValueError('Enter a name and endpoint')
    name=raw['name'].strip();kind=raw.get('kind')
    if not 1 <= len(name) <= 100 or kind not in {'openai-compatible','openrouter','ollama'}:
        raise ValueError('Enter a name and choose a provider type')
    endpoint=raw.get('endpoint','').strip().rstrip('/')
    if any(ord(c)<33 for c in endpoint):raise ValueError('The endpoint must not contain whitespace')
    parsed=urlsplit(endpoint)
    try:port=parsed.port
    except ValueError:raise ValueError('Enter a valid endpoint port') from None
    if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or len(endpoint)>2048:
        raise ValueError('Enter an HTTP(S) endpoint without credentials, query or fragment')
    if parsed.scheme=='http' and kind!='ollama' and parsed.hostname not in {'localhost','127.0.0.1','host.docker.internal','gateway'}:
        raise ValueError('Use HTTPS for a remote provider')
    models=raw.get('models',[]);capabilities=raw.get('capabilities',['chat'])
    if not isinstance(models,list) or len(models)>128 or any(not isinstance(m,str) or not 1<=len(m)<=256 for m in models):
        raise ValueError('Model IDs must be a list of up to 128 names')
    if not isinstance(capabilities,list) or not capabilities or any(not isinstance(c,str) for c in capabilities) or set(capabilities)-set(CAPABILITIES):
        raise ValueError('Choose supported capabilities')
    if old and old.get("apiKey") and "apiKey" not in raw and (endpoint!=old["endpoint"] or kind!=old["kind"]):
        raise ValueError("Enter a key for this endpoint or choose to remove the saved key.")
    key=raw.get('apiKey',(old or {}).get('apiKey'))
    if key is not None and (not isinstance(key,str) or len(key)>16384 or any(ord(c)<32 or ord(c)>126 for c in key)):
        raise ValueError('Invalid API key')
    return {**(old or {}),'name':name,'kind':kind,'endpoint':endpoint,'models':list(dict.fromkeys(models)),
            'capabilities':list(dict.fromkeys(capabilities)),'apiKey':key}


async def connection_body(request):
    if request.headers.get('content-type','').split(';',1)[0] != 'application/json':
        raise HTTPException(415,'Use application/json')
    chunks=bytearray()
    async for chunk in request.stream():
        chunks.extend(chunk)
        if len(chunks)>131072:
            raise HTTPException(413,'Connection request is too large')
    try:
        value=json.loads(chunks)
    except (ValueError,UnicodeError):
        raise HTTPException(400,'Invalid JSON') from None
    if type(value) is not dict:
        raise HTTPException(400,'Expected an object')
    return value


def register_connections(app, config, session_dependency, write_dependency):
    vault=CredentialVault(config.state_dir, config.session_secret)
    name=json.loads(source_file('brand.json').read_text(encoding='utf-8'))['name']
    authority=urlsplit(config.authority_origin)
    service=ChatGPTService(vault,name,callback_port=authority.port or 80)
    app.state.connection_vault=vault;app.state.chatgpt=service

    @app.exception_handler(ConnectionError)
    async def connection_error(request,error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail':str(error),'code':error.code},status_code=error.status)

    @app.exception_handler(RevisionConflict)
    async def revision_error(request,error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail':str(error)},status_code=409)

    @app.get('/gateway/connections')
    def connections(principal=Depends(session_dependency)):
        return {'providers':[public_provider(p) for p in vault.list(principal.owner_id,'provider')],
                'chatgptAccounts':service.accounts(principal.owner_id),'capabilities':list(CAPABILITIES),
                'learning':vault.get(principal.owner_id,'preferences','learning'),
                'changes':[{'id':r['id'],'model':r['model'],'phase':r['phase'],'targets':r['applied'],'canRestore':not app.state.native_settings.superseded(principal.owner_id,r['id'],r)} for r in vault.list(principal.owner_id,'review') if r.get('phase') in {'applied','partial','applying'}]}

    @contextmanager
    def provider_edit(owner):
        # Share the lease with native apply, restore and role changes. A
        # reviewed route must not be redirected halfway through a save.
        holder = secrets.token_hex(16)
        if not vault.acquire(owner, 'native-settings', holder):
            raise ConnectionError('settings_busy','Another model change is in progress. Try again.',409)
        try:
            yield
        finally:
            vault.release(owner, 'native-settings', holder)

    @app.post('/gateway/connections/providers')
    async def save_provider(request:Request,principal=Depends(write_dependency)):
        raw=await connection_body(request)
        id=raw.get('id') or 'provider-'+secrets.token_hex(16)
        if not isinstance(id,str) or not re.fullmatch(r'provider-[a-f0-9]{32}',id):
            raise HTTPException(400,'Invalid provider ID')
        with provider_edit(principal.owner_id):
            old=vault.get(principal.owner_id,'provider',id)
            if raw.get('id') and not old:
                raise ConnectionError('connection_changed','This provider was removed. Refresh before adding a new one.',409)
            if type(raw.get('revision')) is not int or raw['revision']<0:
                raise HTTPException(400,'A connection revision is required')
            try:
                value=validate_provider(raw,old)
            except ValueError as error:
                raise HTTPException(400,str(error)) from None
            return public_provider(vault.put(principal.owner_id,'provider',id,value,raw['revision']))

    @app.post('/gateway/connections/providers/delete')
    async def delete_provider(request:Request,principal=Depends(write_dependency)):
        raw=await connection_body(request)
        if set(raw)!={'id','revision'} or not isinstance(raw['id'],str) or type(raw['revision']) is not int:
            raise HTTPException(400,'Expected a provider and revision')
        with provider_edit(principal.owner_id):
            if any(r.get('connection')==raw['id'] and r.get('phase') in {'applied','partial','applying'} for r in vault.list(principal.owner_id,'review')):
                raise HTTPException(409,"Restore this connection's learning defaults before removing it.")
            vault.delete(principal.owner_id,'provider',raw['id'],raw['revision'])
            return {'deleted':True}

    @app.post('/gateway/chatgpt/start')
    async def start(request:Request,principal=Depends(write_dependency)):
        raw=await connection_body(request)
        if set(raw)-{'account'} or (raw.get('account') is not None and not isinstance(raw['account'],str)):
            raise HTTPException(400,'Invalid account selection')
        # The user's request necessarily traversed the already-running loopback
        # app listener. The same published port accepts 127.0.0.1/auth/callback.
        if not config.dev_http or authority.hostname not in {'shell.localhost','localhost','127.0.0.1'}:
            raise HTTPException(503,'This account flow requires the local workspace listener')
        result=service.begin(principal.owner_id,raw.get("account"))
        service.jobs[result["attempt"]].update(mode="connect",native_ciphertext=principal.native_token_ciphertext)
        return result

    @app.get('/gateway/chatgpt/status/{attempt}')
    def status(attempt:str,principal=Depends(session_dependency)):
        value=service.status(principal.owner_id,attempt)
        response=JSONResponse(value)
        if value["phase"]=="connected" and not config.local_workspace:
            app.state.chatgpt_login.remember(response,principal.owner_id,service.jobs[attempt]["account_id"])
        return response

    @app.post('/gateway/chatgpt/cancel')
    async def cancel(request:Request,principal=Depends(write_dependency)):
        raw=await connection_body(request)
        if set(raw)!={'attempt'} or not isinstance(raw['attempt'],str):
            raise HTTPException(400,'Invalid sign-in attempt')
        service.cancel(principal.owner_id,raw['attempt'])
        return {'cancelled':True}

    @app.get('/gateway/chatgpt/callback')
    async def callback(request:Request):
        if request.headers.get('host') != f'127.0.0.1:{service.port}' or len(request.url.query)>16384:
            raise HTTPException(403,'Loopback callback required')
        query=request.query_params
        if len(query)>12 or any(len(query.getlist(key))!=1 for key in query):
            raise HTTPException(400,'Invalid callback')
        state=query.get('state','')
        job=next((j for j in service.jobs.values() if secrets.compare_digest(j['state'],state)),None) if re.fullmatch(r'[A-Za-z0-9_-]{20,128}',state) else None
        try:
            if job and job.get('mode')=='connect' and not app.state.gateway_sessions.has_live_owner(job['owner']):
                service.cancel(job['owner'])
            await service.complete(dict(query))
            if job:app.state.provider_bridge.catalog_cache.pop((job["owner"],job["account_id"]),None)
            if job and job.get('mode')=='login':
                import hashlib,time
                ticket=secrets.token_urlsafe(32)
                vault.put('_login','ticket',hashlib.sha256(ticket.encode()).hexdigest(),{'owner':job['owner'],'account':job['account_id'],'selector':job['selector'],'expires':time.time()+90},0)
                return RedirectResponse(config.authority_origin+'/gateway/chatgpt/finish#ticket='+ticket,status_code=303)
            result='connected'
        except ConnectionError as error:
            result='failed'
            reason=error.code
        destination='/sign-in?chatgpt=failed' if job and job.get('mode')=='login' else '/settings/connections?'+urlencode({'chatgpt':result,**({'reason':reason} if result=='failed' else {})})
        return RedirectResponse(config.authority_origin+destination,status_code=303)

    @app.get('/gateway/chatgpt/models/{account}')
    async def models(account:str,principal=Depends(session_dependency)):
        import time
        models=await service.models(principal.owner_id,account)
        app.state.provider_bridge.catalog_cache[(principal.owner_id,account)]=(time.time()+180,models)
        return {'models':models}

    @app.post('/gateway/chatgpt/disconnect')
    async def disconnect(request:Request,principal=Depends(write_dependency)):
        raw=await connection_body(request)
        if set(raw)!={'account'} or not isinstance(raw['account'],str):
            raise HTTPException(400,'Choose an account')
        result=await service.disconnect(principal.owner_id,raw['account'])
        app.state.provider_bridge.catalog_cache.pop((principal.owner_id,raw['account']),None)
        return result
