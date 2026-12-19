"""Application-internal provider ingress; never exposed by Caddy.

Native engines receive owner/engine-bound opaque capabilities, never OAuth or
provider credentials. Actual keys stay encrypted in the canonical vault.
"""
from __future__ import annotations
import asyncio
import hashlib
import json
import logging
import re
import secrets
import time
from urllib.parse import urlencode
import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from chatgpt import ConnectionError, RESOURCE
from response_bridge import Completion, response_body, events, validate_event
from provider_transport import ProviderTransport


async def inference_rejection(response):
    chunks=bytearray()
    async for chunk in response.aiter_bytes():
        chunks.extend(chunk)
        if len(chunks)>65536:break
    try:
        data=json.loads(chunks) if len(chunks)<=65536 else {}
        error=data.get('error',{}) if isinstance(data,dict) else {}
        error=error if isinstance(error,dict) else {}
    except (ValueError,UnicodeError):error={}
    known={'invalid_request_error','unsupported_parameter','invalid_value','invalid_type','invalid_api_key','authentication_error','rate_limit_exceeded','insufficient_quota','subscription_sharing_usage_limit_exceeded','subscription_sharing_usage_unavailable'}
    code=error.get('code');code=code if isinstance(code,str) and code in known else error.get('type')
    code=code if isinstance(code,str) and code in known else 'provider_rejected'
    param=error.get('param','')
    param=param if isinstance(param,str) and re.fullmatch(r'(?:input|tools|model|reasoning|text|tool_choice|include)(?:[.][A-Za-z_]+|\[[0-9]+\])*',param) else 'unspecified'
    text=str(error.get('message','')).lower()
    category=next((x for x in ['prompt_cache_breakpoint','encrypted content','tool output','namespace','schema','item with id','unsupported','required'] if x in text),'unspecified')
    logging.getLogger(__name__).warning('ChatGPT inference rejected: status=%s code=%s param=%s category=%s',response.status_code,code,param,category)
    status=response.status_code if response.status_code in {400,401,403,404,409,413,422,429} else 503
    message='ChatGPT rejected the request format. Your conversation is saved.' if status in {400,404,409,413,422} else 'ChatGPT rejected authorization. Check AI settings.' if status in {401,403} else 'ChatGPT usage is temporarily unavailable or its limit was reached. Review usage in AI settings.' if status==429 else 'ChatGPT is temporarily unavailable. Please try again.'
    return ConnectionError(code,message,status)


class ProviderBridge:
    def __init__(self,vault,chatgpt,sessions):
        self.vault,self.chatgpt,self.sessions=vault,chatgpt,sessions
        self.transport=None
        self.catalog_cache={}
        self.active={}

    async def cancel_owner(self,owner):
        for client,response in list(self.active.get(owner,set())):
            try:await response.aclose();await client.aclose()
            except httpx.HTTPError:pass

    def capability(self,owner,connection,kind,engine):
        if kind not in {'chatgpt','provider'} or engine not in {'tutor','classroom'} or not self.vault.get(owner,kind,connection):
            raise ConnectionError('not_found','Choose an existing connection.',404)
        id=connection+'.'+engine
        old=self.vault.get(owner,'native-capability',id)
        if old:return old['key']
        key=secrets.token_urlsafe(48);digest=hashlib.sha256(key.encode()).hexdigest()
        self.vault.put('_bridge','capability',digest,{'owner':owner,'connection':connection,'kind':kind,'engine':engine},0)
        self.vault.put(owner,'native-capability',id,{'key':key},0)
        return key

    def authenticate(self,request):
        authorization=request.headers.get('authorization','')
        key=authorization[7:] if authorization.startswith('Bearer ') else request.headers.get('x-api-key') or request.headers.get('api-key') or request.headers.get('x-goog-api-key','')
        if not 32<=len(key)<=256:
            raise ConnectionError('unauthorized','A native engine connection is required.',401)
        cap=self.vault.get('_bridge','capability',hashlib.sha256(key.encode()).hexdigest())
        if not cap or not self.sessions.has_live_owner(cap['owner']):
            raise ConnectionError('sign_in_required','Sign in to the learning workspace.',401)
        return cap

    async def allowed_models(self,owner,account):
        key=(owner,account);cached=self.catalog_cache.get(key)
        if cached and cached[0]>time.time():return cached[1]
        models=await self.chatgpt.models(owner,account)
        self.catalog_cache[key]=(time.time()+180,models)
        return models

    def live(self,cap):
        if not self.sessions.has_live_owner(cap['owner']):
            raise ConnectionError('sign_in_required','The workspace session ended.',401)
        value=self.vault.get(cap['owner'],cap['kind'],cap['connection'])
        if not value or (cap['kind']=='chatgpt' and not value.get('access_token')):
            raise ConnectionError('disconnected','Reconnect ChatGPT in Settings > Connections & models, then retry your message.' if cap['kind']=='chatgpt' else 'The selected provider is no longer available. Choose a provider in Settings > Connections & models.',401)
        return value

    def replay_reasoning(self,cap,body):
        if not isinstance(body.get('input'),list):return
        items=[];seen=set()
        for item in body['input']:
            if item.get('type')=='function_call':
                key=hashlib.sha256((cap['connection']+':'+item.get('call_id','')).encode()).hexdigest()
                saved=self.vault.get(cap['owner'],'reasoning',key)
                signature=hashlib.sha256(json.dumps({k:item.get(k) for k in ('call_id','name','arguments')},sort_keys=True).encode()).hexdigest()
                if saved and saved['expires']>time.time() and saved['signature']==signature:
                    for reasoning in saved['items']:
                        identity=hashlib.sha256(json.dumps(reasoning,sort_keys=True).encode()).hexdigest()
                        if identity not in seen:items.append(reasoning);seen.add(identity)
            items.append(item)
        body['input']=items

    def remember_reasoning(self,cap,response):
        preceding=[];group=secrets.token_hex(16)
        for item in response.get('output',[]):
            if item.get('type')=='reasoning':preceding.append(item)
            if item.get('type')=='function_call' and preceding:
                key=hashlib.sha256((cap['connection']+':'+item.get('call_id','')).encode()).hexdigest()
                signature=hashlib.sha256(json.dumps({k:item.get(k) for k in ('call_id','name','arguments')},sort_keys=True).encode()).hexdigest()
                old=self.vault.get(cap['owner'],'reasoning',key)
                self.vault.put(cap['owner'],'reasoning',key,{'signature':signature,'group':group,'items':preceding,'expires':time.time()+7*86400},old['revision'] if old else 0)
        records=self.vault.list(cap['owner'],'reasoning')
        for index,record in enumerate(records):
            if record['expires']<time.time() or index<len(records)-5000:
                self.vault.delete(cap['owner'],'reasoning',record['id'],record['revision'])

    @staticmethod
    def check_operation(provider, path):
        # Apply explicit Settings choices at dispatch, including multipart
        # input. Older native profiles without a capability list retain their
        # own policy. Status, cancellation and result downloads remain usable.
        allowed = provider.get('capabilities')
        if allowed is None:
            return
        operation = path.strip('/').lower()
        required = {
            'embeddings': 'embedding', 'audio/speech': 'speech',
            'audio/transcriptions': 'transcription', 'audio/translations': 'transcription',
            'images/generations': 'image', 'images/edits': 'image', 'images/variations': 'image',
            'videos': 'video', 'videos/generations': 'video', 'search': 'search',
        }.get(operation)
        if re.fullmatch(r'videos/[^/]+/remix', operation):
            required = 'video'
        if required and required not in allowed:
            raise ConnectionError('unsupported_capability',
                                  f'Enable {required} for this provider in Settings > Connections & models.', 422)

    def check_model(self, cap, provider, model):
        """An engine may retain an explicit choice after defaults are restored."""
        if 'chat' not in provider.get('capabilities', ['chat']):
            raise ConnectionError('unsupported_capability',
                                  'Enable chat for this provider in Settings > Connections & models.', 422)
        if not isinstance(model, str) or not model.strip():
            raise ConnectionError('invalid_request', 'Choose a model for this request.', 400)
        if model in provider.get('models', []):
            return
        # The advanced editors can add their own models. A central removal
        # applies only to models actually projected to this engine.
        for review in self.vault.list(cap['owner'], 'review'):
            if (review.get('connection') == cap['connection'] and review.get('kind') == 'provider'
                    and review.get('model') == model and cap['engine'] in review.get('targets', [])
                    and review.get('phase') in {'applying', 'partial', 'applied', 'restored'}):
                raise ConnectionError('model_unavailable',
                                      'This model was removed. Restore it or choose another in Settings > Connections & models.', 422)

    async def handle(self,request,path,*,before_study_send=None):
        cap=self.authenticate(request);record=self.live(cap)
        if not path or any(part in {'.','..'} for part in path.split('/')) or '\\' in path or ':' in path:
            raise ConnectionError('invalid_path','Unsupported provider route.',404)
        if cap['kind'] == 'provider' and request.method == 'POST':
            self.check_operation(record, path)
        chunks=bytearray()
        async for chunk in request.stream():
            chunks.extend(chunk)
            if len(chunks)>64*1024*1024:raise ConnectionError('request_too_large','The model request exceeds 64 MB.',413)
        content_type=request.headers.get('content-type','application/json')
        raw=None
        if chunks and content_type.split(';')[0].strip().lower()=='application/json':
            try:raw=json.loads(chunks)
            except (ValueError,UnicodeError):raise ConnectionError('invalid_request','Invalid model request.') from None
            if not isinstance(raw,dict):raise ConnectionError('invalid_request','Expected a model request object.')
        if cap['kind']=='provider':
            # The request body may have been uploading while an editor saved a change.
            if self.live(cap)['revision'] != record['revision']:
                raise ConnectionError('connection_changed', 'This provider changed. Review it before retrying.', 409)
            if request.method == 'POST' and path.rstrip('/') in {'chat/completions', 'responses', 'completions'}:
                self.check_model(cap, record, (raw or {}).get('model'))
            if before_study_send:
                await before_study_send()
                if self.live(cap)['revision'] != record['revision']:
                    raise ConnectionError('connection_changed','Review the provider again.',409)
            return await self.proxy(request,path,cap,record,bytes(chunks),content_type)
        if request.method=='GET' and path=='models':
            models=await self.allowed_models(cap['owner'],cap['connection'])
            return JSONResponse({'object':'list','data':[{'id':m['id'],'object':'model','created':0,'owned_by':'chatgpt'} for m in models]})
        if request.method!='POST' or path not in {'chat/completions','responses'} or raw is None:
            raise ConnectionError('unsupported_capability','This capability needs another configured provider.',422)
        model=raw.get('model');models=await self.allowed_models(cap['owner'],cap['connection'])
        if model not in {m['id'] for m in models}:
            raise ConnectionError('model_unavailable','Choose a model available to this ChatGPT account.',400)
        try:body=response_body(raw)
        except (KeyError,TypeError,AttributeError):raise ConnectionError('invalid_request','Invalid conversation or tool definition.') from None
        direct=path=='responses'
        if before_study_send:
            # No retained reasoning or provider tool sessions in a scoped call.
            body.pop("include", None)
        elif not direct:
            self.replay_reasoning(cap,body)
        token=await self.chatgpt.access(cap['owner'],cap['connection'])
        if before_study_send:
            await before_study_send()
        self.live(cap)
        client=httpx.AsyncClient(timeout=httpx.Timeout(900,connect=15),trust_env=False,follow_redirects=False,transport=self.chatgpt.transport)
        try:
            response=await client.send(client.build_request('POST',RESOURCE+'/responses',headers={'Authorization':'Bearer '+token,'Accept':'text/event-stream'},json=body),stream=True)
        except asyncio.CancelledError:
            await client.aclose()
            raise
        except httpx.HTTPError:
            await client.aclose();raise ConnectionError('provider_unavailable','The model connection is unavailable. Try again.',503) from None
        if response.status_code!=200:
            try:error=await inference_rejection(response)
            finally:await response.aclose();await client.aclose()
            raise error
        self.active.setdefault(cap["owner"],set()).add((client,response))
        direct=path=='responses';stream=raw.get('stream') is True
        async def generate():
            completion=Completion(model);terminal=None
            try:
                if not direct:yield 'data: '+json.dumps(completion.chunk({'role':'assistant'}))+'\n\n'
                async for event in events(response):
                    self.live(cap)
                    validate_event(event)
                    if before_study_send:
                        # Some hosted tools appear only in the terminal output.
                        # Reject them before translation could discard their type.
                        output = (event.get('response') or {}).get('output') or []
                        if ('item' in event and event['item'] is not None):
                            output = [event['item'], *output]
                        if ('_call' in event.get('type','') or any(
                            not isinstance(item,dict) or item.get("type") not in {"message","reasoning"}
                            for item in output
                        )):
                            raise ConnectionError("invalid_study_result","Unexpected operation in study response.",502)
                    if direct:
                        if event.get('type')=='response.completed':terminal=event.get('response')
                        if stream:yield 'event: '+str(event.get('type','message'))+'\ndata: '+json.dumps(event)+'\n\n'
                    else:
                        if not before_study_send and event.get('type')=='response.completed':self.remember_reasoning(cap,event.get('response',{}))
                        for chunk in completion.feed(event):
                            if stream:yield 'data: '+json.dumps(chunk)+'\n\n'
                if direct:
                    if not terminal or terminal.get('status','completed')!='completed':raise ConnectionError('interrupted_stream','The response ended before completion.',502)
                    if not stream:yield terminal
                else:
                    result=completion.result()
                    if stream:
                        if (raw.get('stream_options') or {}).get('include_usage'):yield 'data: '+json.dumps(completion.chunk(usage=completion.usage))+'\n\n'
                        yield 'data: [DONE]\n\n'
                    else:yield result
            except (httpx.HTTPError,ConnectionError,ValueError,KeyError,TypeError) as error:
                safe=error if isinstance(error,ConnectionError) else ConnectionError('interrupted_stream','The model response was interrupted.',502)
                if stream:
                    value={'error':{'message':str(safe),'type':'provider_error','code':safe.code,'status_code':safe.status}}
                    yield 'data: '+json.dumps(value)+'\n\n'
                else:raise safe from None
            finally:
                self.active.get(cap["owner"],set()).discard((client,response))
                await response.aclose();await client.aclose()
        if stream:return StreamingResponse(generate(),media_type='text/event-stream',headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})
        result=None
        async for item in generate():result=item
        return JSONResponse(result)

    async def proxy(self,request,path,cap,record,body,content_type):
        if record['kind'] not in {'openai-compatible','openrouter','ollama'}:
            raise ConnectionError('unsupported_provider','Use this provider through its native controls.',422)
        headers={'Content-Type':content_type,'Accept':request.headers.get('accept','application/json')}
        if record.get('apiKey'):headers['Authorization']='Bearer '+record['apiKey']
        query=[(key,value) for key,value in request.query_params.multi_items() if key.lower() not in {'key','api_key','access_token'}]
        url=record['endpoint'].rstrip('/')+'/'+path+('?' + urlencode(query) if query else '')
        transport=self.transport or ProviderTransport(local=record['kind']=='ollama')
        client=httpx.AsyncClient(timeout=httpx.Timeout(900,connect=15),transport=transport,follow_redirects=False,trust_env=False)
        try:
            response=await client.send(client.build_request(request.method,url,headers=headers,content=body),stream=True)
        except asyncio.CancelledError:
            await client.aclose()
            raise
        except httpx.HTTPError:
            await client.aclose();raise ConnectionError('provider_unavailable','The configured provider is unavailable or its address is not allowed.',503) from None
        if not 200<=response.status_code<300:
            status=response.status_code
            await response.aclose();await client.aclose()
            raise ConnectionError('provider_rejected','The provider rejected this request. Check its models, credentials and usage limits.',status if status in {400,401,403,404,409,413,422,429} else 502)
        self.active.setdefault(cap["owner"],set()).add((client,response))
        async def forward():
            try:
                async for chunk in response.aiter_bytes():
                    self.live(cap);yield chunk
            finally:
                self.active.get(cap["owner"],set()).discard((client,response))
                await response.aclose();await client.aclose()
        return StreamingResponse(forward(),status_code=response.status_code,headers={'Content-Type':response.headers.get('content-type','application/octet-stream'),'Cache-Control':'no-store'})


def register_provider_bridge(app,config):
    bridge=ProviderBridge(app.state.connection_vault,app.state.chatgpt,app.state.gateway_sessions)
    app.state.provider_bridge=bridge
    @app.api_route('/internal/providers/v1/{path:path}',methods=['GET','POST','PUT','DELETE','PATCH'])
    async def provider_request(request:Request,path:str):
        try:return await bridge.handle(request,path)
        except ConnectionError as error:
            return JSONResponse({'error':{'message':str(error),'code':error.code,'type':'provider_error','status_code':error.status}},status_code=error.status)
