"""Gateway provider ingress with synthetic credentials and isolated issuer replies."""
import json
import time
import unittest
from urllib.parse import parse_qs,urlsplit
import httpx
import test_identity as fixture
from test_identity import AUTHORITY

class ConnectionApiTests(unittest.TestCase):
    setUp=fixture.IdentityTests.setUp
    login=fixture.IdentityTests.login
    csrf=fixture.IdentityTests.csrf
    def post(self,path,value,csrf=True):
        headers={'Origin':AUTHORITY}
        if csrf:headers['X-CSRF-Token']=self.csrf(self.shell)
        return self.shell.post('/gateway'+path,json=value,headers=headers)

    def test_connections_require_owner_origin_csrf_and_revisions(self):
        self.assertEqual(self.shell.get('/gateway/connections').status_code,401)
        self.login()
        value={'name':'Local study','kind':'ollama','endpoint':'http://host.docker.internal:11434/v1','models':['model-a'],'capabilities':['chat'],'revision':0}
        self.assertEqual(self.post('/connections/providers',value,False).status_code,403)
        response=self.post('/connections/providers',value)
        self.assertEqual(response.status_code,200,response.text)
        public=response.json();self.assertNotIn('apiKey',public)
        value.update(id=public['id'],apiKey='synthetic-provider-private-key')
        self.assertEqual(self.post('/connections/providers',value).status_code,409)
        value['revision']=public['revision'];response=self.post('/connections/providers',value)
        self.assertEqual(response.status_code,200)
        self.assertNotIn('synthetic-provider-private-key',self.shell.get('/gateway/connections').text)
        saved=response.json();self.assertTrue(saved['hasKey'])
        update={k:v for k,v in saved.items() if k!='hasKey'}
        self.assertEqual(self.post('/connections/providers',update).status_code,200)
        private=self.app.state.connection_vault.get(self.config.local_subject,'provider',public['id'])
        self.assertEqual(private['apiKey'],'synthetic-provider-private-key')

    def test_provider_edits_wait_for_the_native_assignment_lease(self):
        self.login()
        provider = dict(name='Local', kind='ollama', endpoint='http://localhost:9001/v1',
                        models=['test'], capabilities=['chat'], revision=0)
        created = self.post('/connections/providers',provider).json()
        previous = dict(id=created['id'], revision=created['revision'])
        owner = self.config.local_subject
        vault = self.app.state.connection_vault
        self.assertTrue(vault.acquire(owner,'native-settings','other-editor'))
        try:
            for path, body in [('providers', {**provider,**previous}), ('providers/delete', previous)]:
                result = self.post('/connections/'+path,body)
                self.assertEqual(result.status_code,409)
                self.assertEqual(result.json()['code'],'settings_busy')
        finally:
            vault.release(owner,'native-settings','other-editor')
        self.assertEqual(self.post('/connections/providers/delete',previous).status_code,200)

    def test_deleted_provider_handle_cannot_be_reassigned_by_stale_editor(self):
        self.login()
        provider = dict(name='Local', kind='ollama', endpoint='http://localhost:9001/v1',
                        models=['test'], capabilities=['chat'], revision=0)
        created = self.post('/connections/providers', provider).json()
        previous = dict(id=created['id'], revision=created['revision'])
        self.assertEqual(self.post('/connections/providers/delete', previous).status_code, 200)
        for revision in (0, previous['revision']):
            edit = dict(provider, id=created['id'], revision=revision)
            self.assertEqual(self.post('/connections/providers', edit).status_code, 409)
        self.assertEqual(self.shell.get('/gateway/connections').json()['providers'], [])
        self.assertNotEqual(self.post('/connections/providers', provider).json()['id'], created['id'])

    def test_official_start_and_callback_host_rules(self):
        self.login()
        result=self.post('/chatgpt/start',{})
        self.assertEqual(result.status_code,200)
        query=parse_qs(urlsplit(result.json()['authorizeUrl']).query)
        self.assertEqual(query['client_id'],['dynamic_agent_client'])
        self.assertEqual(query['agent_name_hint'],['Camus Station'])
        self.assertEqual(urlsplit(query['redirect_uri'][0]).hostname,'127.0.0.1')
        self.assertEqual(self.shell.get('/gateway/chatgpt/callback?state=invalid').status_code,403)
        self.assertEqual(self.post('/chatgpt/cancel',{'attempt':result.json()['attempt']}).status_code,200)
        self.assertEqual(self.shell.get('/gateway/chatgpt/status/'+result.json()['attempt']).json()['phase'],'cancelled')

class BridgeTests(unittest.TestCase):
    login=fixture.IdentityTests.login
    csrf=fixture.IdentityTests.csrf
    post=ConnectionApiTests.post
    def setUp(self):
        fixture.IdentityTests.setUp(self);self.login()
        self.owner=self.config.local_subject;self.account='chatgpt-test-account'
        self.app.state.connection_vault.put(self.owner,'chatgpt',self.account,{'access_token':'synthetic-access-private-key','refresh_token':'synthetic-refresh-private-key','client_id':'issued-test-client','subject':'test','expires_at':time.time()+3600,'scopes':['chatgpt.tokens.use.direct']},0)
        self.bridge=self.app.state.provider_bridge
        self.key=self.bridge.capability(self.owner,self.account,'chatgpt','tutor')
        self.events=[{'type':'response.output_text.delta','delta':'Ready'}, {'type':'response.completed','response':{'status':'completed','usage':{'input_tokens':2,'output_tokens':1,'total_tokens':3}}}]
        self.requests=[]
        self.inference_failure=None
        self.app.state.chatgpt.transport=httpx.MockTransport(self.upstream)

    def upstream(self,request):
        self.requests.append(request)
        if request.url.path.endswith("openid-configuration"):return httpx.Response(200,json={"issuer":"https://auth.openai.com","jwks_uri":"https://auth.openai.com/keys","revocation_endpoint":"https://auth.openai.com/revoke"})
        if request.url.path=="/revoke":return httpx.Response(200)
        self.assertEqual(request.headers['authorization'],'Bearer synthetic-access-private-key')
        if request.url.path=='/v1/models':return httpx.Response(200,json={'models':[{'slug':'account-model','display_name':'Model','visibility':'list'}]})
        self.assertEqual(str(request.url),'https://api.openai.com/v1/responses')
        if self.inference_failure:return httpx.Response(400,json={'error':self.inference_failure})
        body=json.loads(request.content);self.assertIs(body['stream'],True);self.assertIs(body['store'],False)
        self.assertNotIn('temperature',body);self.assertNotIn('max_tokens',body)
        return httpx.Response(200,headers={'Content-Type':'text/event-stream'},content=''.join('data: '+json.dumps(event)+'\n\n' for event in self.events).encode())

    def infer(self,stream=False,body=None):
        return self.shell.post('/internal/providers/v1/chat/completions',json=body or {'model':'account-model','stream':stream,'temperature':.5,'max_tokens':5,'messages':[{'role':'user','content':'Say ready'}]},headers={'Authorization':'Bearer '+self.key})

    def test_capability_is_private_owner_bound_and_logout_revokes_use(self):
        self.assertEqual(self.shell.post('/internal/providers/v1/chat/completions',json={}).status_code,401)
        response=self.infer();self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['choices'][0]['message']['content'],'Ready')
        self.assertNotIn('synthetic-access-private-key',response.text);self.assertNotIn(self.key,response.text)
        other=self.app.state.connection_vault
        other.put('other-owner','chatgpt','other-account',{'access_token':'other-private-token','expires_at':time.time()+3600,'scopes':['chatgpt.tokens.use.direct']},0)
        otherkey=self.bridge.capability('other-owner','other-account','chatgpt','tutor')
        self.assertEqual(self.shell.get('/internal/providers/v1/models',headers={'Authorization':'Bearer '+otherkey}).status_code,401)
        from unittest.mock import AsyncMock
        client=AsyncMock();upstream=AsyncMock()
        self.bridge.active[self.owner]={(client,upstream)}
        logout=self.post('/auth/logout',{})
        self.assertEqual(logout.status_code,200)
        client.aclose.assert_awaited_once();upstream.aclose.assert_awaited_once()
        self.assertEqual(self.infer().status_code,401)

    def test_disconnected_native_handle_has_actionable_error_and_recovers_after_reconnect(self):
        vault=self.app.state.connection_vault
        original=vault.get(self.owner,'chatgpt',self.account)
        saved=vault.put(self.owner,'chatgpt',self.account,{**original,'access_token':None,'refresh_token':None,'id_token':None},original['revision'])
        result=self.infer(True)
        self.assertEqual(result.status_code,401);self.assertEqual(result.json()['error']['code'],'disconnected')
        self.assertEqual(result.json()['error']['status_code'],401)
        self.assertIn('Reconnect ChatGPT in Settings > Connections & models',result.json()['error']['message'])
        self.assertEqual(self.requests,[])
        vault.put(self.owner,'chatgpt',self.account,{**original},saved['revision'])
        self.assertEqual(self.bridge.capability(self.owner,self.account,'chatgpt','tutor'),self.key)
        result=self.infer(True)
        self.assertEqual(result.status_code,200);self.assertIn('Ready',result.text);self.assertIn('[DONE]',result.text)

    def test_one_account_recovery_keeps_both_original_engine_handles(self):
        vault = self.app.state.connection_vault
        account = vault.get(self.owner, 'chatgpt', self.account)
        classroom = self.bridge.capability(self.owner, self.account, 'chatgpt', 'classroom')
        self.assertNotEqual(self.key, classroom)

        def chat():
            return self.shell.post('/internal/providers/v1/responses',
                headers={'Authorization':'Bearer ' + self.key},
                json={'model':'account-model', 'input':'Say ready', 'stream':True})

        def quiz():
            return self.shell.post('/internal/providers/v1/chat/completions',
                headers={'Authorization':'Bearer ' + classroom},
                json={'model':'account-model','messages':[{'role':'user','content':'Grade this example'}]})

        for attempt in range(2):
            self.assertIn('response.completed', chat().text)
            self.assertEqual(quiz().json()['choices'][0]['message']['content'], 'Ready')
            if attempt == 0:
                stored = vault.put(self.owner,'chatgpt',self.account,
                    {**account,'access_token':None,'refresh_token':None},account['revision'])
                count = len(self.requests)
                for request in (chat, quiz):
                    denied = request()
                    self.assertEqual(denied.status_code,401)
                    self.assertEqual(denied.json()['error']['code'],'disconnected')
                self.assertEqual(len(self.requests),count)
                vault.put(self.owner,'chatgpt',self.account,account,stored['revision'])
        self.assertEqual(sum(r.url.path == '/v1/responses' for r in self.requests),4)

    def test_inference_bad_request_preserves_status_and_redacts_provider_diagnostics(self):
        self.inference_failure={'code':'invalid_request_error','param':'input[2].id','message':'synthetic-private-diagnostic'}
        with self.assertLogs('provider_bridge',level='WARNING') as logs:result=self.infer(True)
        self.assertEqual(result.status_code,400);self.assertEqual(result.json()['error']['status_code'],400)
        self.assertEqual(result.json()['error']['code'],'invalid_request_error')
        self.assertNotIn('synthetic-private',result.text);self.assertNotIn('synthetic-private',''.join(logs.output))
        self.assertIn('param=input[2].id',''.join(logs.output))

    def test_native_stream_shape_tools_schema_and_usage(self):
        response=self.infer(True,{'model':'account-model','stream':True,'stream_options':{'include_usage':True},'messages':[{'role':'system','content':'Teach clearly'},{'role':'user','content':'Ready?'}],
            'tools':[{'type':'function','function':{'name':'lookup','parameters':{'type':'object','properties':{}}}}],
            'response_format':{'type':'json_schema','json_schema':{'name':'outline','schema':{'type':'object'}}}})
        self.assertEqual(response.status_code,200)
        self.assertIn('data: [DONE]',response.text);self.assertIn('chat.completion.chunk',response.text)
        sent=json.loads(self.requests[-1].content)
        self.assertEqual(sent['instructions'],'Teach clearly');self.assertEqual(sent['tools'][0]['type'],'namespace')
        self.assertEqual(sent['text']['format']['name'],'outline')
        self.assertIn('prompt_tokens',response.text)

    def test_partial_quota_failure_and_interruption_never_report_completion(self):
        self.events=self.events[:1]+[{'type':'response.failed','response':{'error':{'code':'subscription_sharing_usage_limit_exceeded','message':'private upstream diagnostics'}}}]
        response=self.infer(True)
        self.assertIn('usage_limit',response.text);self.assertNotIn('[DONE]',response.text);self.assertNotIn('private upstream',response.text)
        self.events=self.events[:1]
        response=self.infer(False)
        self.assertEqual(response.status_code,502);self.assertEqual(response.json()['error']['code'],'interrupted_stream')

    def test_terminal_failure_is_checked_before_both_engines_receive_completion(self):
        diagnostic = {'code': 'insufficient_quota', 'message': 'private upstream diagnostics'}
        states = [
            ({'type': 'response.completed', 'response': {'status': 'failed', 'error': diagnostic}}, 429),
            ({'type': 'response.completed', 'response': {'status': 'incomplete'}}, 502),
            ({'type': 'response.completed', 'response': {'status': 'completed', 'error': diagnostic}}, 429),
            ({'type': 'response.cancelled', 'response': {'status': 'cancelled'}}, 502),
            ({'type': 'response.completed', 'response': None}, 502),
            ({'type': 'error', 'response': None, 'error': diagnostic}, 429),
            ({'error': diagnostic}, 429),
            (None, 502),
        ]
        good = self.events
        for engine, route, prompt in (
            ('tutor', 'responses', {'input': 'Synthetic'}),
            ('classroom', 'chat/completions', {'messages': [{'role': 'user', 'content': 'Synthetic'}]}),
        ):
            handle = self.bridge.capability(self.owner, self.account, 'chatgpt', engine)

            def send(stream):
                return self.shell.post('/internal/providers/v1/' + route,
                    json={'model': 'account-model', 'stream': stream, **prompt},
                    headers={'Authorization': 'Bearer ' + handle})

            for event, status in states:
                for stream in (True, False):
                    with self.subTest(engine=engine, event=event, stream=stream):
                        self.events = [good[0], event]
                        response = send(stream)
                        self.assertEqual(response.status_code, 200 if stream else status)
                        self.assertNotIn('private upstream diagnostics', response.text)
                        self.assertNotIn('response.completed', response.text)
                        self.assertNotIn('[DONE]', response.text)
                        if stream:
                            chunks = [json.loads(line[6:]) for line in response.text.splitlines()
                                      if line.startswith('data: ')]
                            self.assertEqual(chunks[-1]['error']['status_code'], status)
                            self.assertFalse(any(c.get('finish_reason') for chunk in chunks
                                                 for c in chunk.get('choices', [])))
                        else:
                            self.assertEqual(response.json()['error']['status_code'], status)
                        self.assertFalse(self.bridge.active.get(self.owner))
            self.events = good
            recovered = send(True)
            self.assertIn('response.completed' if route == 'responses' else '[DONE]', recovered.text)
            self.assertNotIn('provider_error', recovered.text)

    def test_unknown_model_and_hosted_capabilities_do_not_reach_inference(self):
        response=self.infer(body={'model':'not-authorized','messages':[]})
        self.assertEqual(response.status_code,400)
        response=self.shell.post('/internal/providers/v1/responses',json={'model':'account-model','input':'x','tools':[{'type':'image_generation'}]},headers={'Authorization':'Bearer '+self.key})
        self.assertEqual(response.status_code,400)
        self.assertTrue(all(r.method=='GET' for r in self.requests))

    def test_managed_model_removal_stops_both_engines_and_readd_recovers(self):
        vault = self.app.state.connection_vault
        key = 'managed-synthetic'
        engines = ('tutor', 'classroom')
        provider = dict(kind='ollama', endpoint='http://localhost:9001/v1',
                        capabilities=['chat'], models=['study'])
        vault.put(self.owner, 'provider', key, provider, 0)
        vault.put(self.owner, 'review', 'old', dict(kind='provider', connection=key,
                  phase='restored', applied=[], targets=list(engines), model='study'), 0)
        handles = [self.bridge.capability(self.owner, key, 'provider', e) for e in engines]
        seen = []

        def send(request):
            seen.append(json.loads(request.content)['model'])
            return httpx.Response(200, json={'ok': True})

        def ask(handle, model, route):
            return self.shell.post('/internal/providers/v1/' + route,
                    json={'model': model, 'input': 'synthetic'},
                    headers={'Authorization': 'Bearer ' + handle})

        self.bridge.transport = httpx.MockTransport(send)
        routes = ('chat/completions', 'responses')
        vault.put(self.owner, 'provider', key, dict(provider, models=['other']), 1)
        for handle, route in zip(handles, routes):
            response = ask(handle, 'study', route)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()['error']['code'], 'model_unavailable')
        self.assertEqual(seen, [])
        # An extra native model added in the advanced editor still works.
        self.assertEqual(ask(handles[0], 'native-extra', routes[0]).status_code, 200)
        vault.put(self.owner, 'provider', key, dict(provider, capabilities=['tts']), 2)
        for handle, route in zip(handles, routes):
            self.assertEqual(ask(handle, 'study', route).status_code, 422)
        self.assertEqual(seen, ['native-extra'])
        vault.put(self.owner, 'provider', key, provider, 3)
        for handle, route in zip(handles, routes):
            self.assertEqual(ask(handle, 'study', route).status_code, 200)
        self.assertEqual(seen, ['native-extra', 'study', 'study'])

    def test_provider_change_during_request_upload_stops_before_transport(self):
        import asyncio
        from starlette.requests import Request
        from chatgpt import ConnectionError
        vault = self.app.state.connection_vault
        key = 'editing-provider'
        provider = dict(kind='ollama', endpoint='http://localhost:9001/v1',
                        capabilities=['chat'], models=['study'])
        vault.put(self.owner, 'provider', key, provider, 0)
        handle = self.bridge.capability(self.owner, key, 'provider', 'tutor')
        self.bridge.transport = httpx.MockTransport(lambda _: self.fail('unexpected transport'))

        async def receive():
            vault.put(self.owner,'provider',key,dict(provider,endpoint='http://localhost:9002/v1'),1)
            return {'type':'http.request','body':b'{"model":"study"}','more_body':False}

        request = Request({'type':'http','method':'POST','headers':[
            (b'authorization',('Bearer '+handle).encode()),(b'content-type',b'application/json')
        ]},receive)
        with self.assertRaises(ConnectionError) as failed:
            asyncio.run(self.bridge.handle(request,'chat/completions'))
        self.assertEqual(failed.exception.code,'connection_changed')

    def test_existing_engine_handles_follow_explicit_provider_and_key_changes(self):
        value = dict(name='Study', kind='openrouter', endpoint='https://router.example/api/v1',
                     capabilities=['chat'], models=['study'], revision=0)
        created = self.post('/connections/providers', dict(value, apiKey='synthetic-initial'))
        self.assertEqual(created.status_code, 200)
        saved = created.json()
        value.update(id=saved['id'], revision=saved['revision'])
        routes = ('chat/completions', 'responses')
        handles = [self.bridge.capability(self.owner, saved['id'], 'provider', engine)
                   for engine in ('tutor', 'classroom')]
        seen = []

        def send(request):
            seen.append((str(request.url), request.headers.get('authorization')))
            self.assertNotIn('x-api-key', request.headers)
            self.assertNotIn('cookie', request.headers)
            self.assertEqual(json.loads(request.content)['model'], 'study')
            return httpx.Response(200, json={'ok': True})

        def verify(key):
            seen.clear()
            for route, handle in zip(routes, handles):
                result = self.shell.post('/internal/providers/v1/' + route + '?api_key=ignored&mode=test',
                                         json={'model': 'study', 'input': 'synthetic'},
                                         headers={'x-api-key': handle})
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json(), {'ok': True})
            auth = 'Bearer ' + key if key else None
            self.assertEqual(seen, [(value['endpoint'] + '/' + route + '?mode=test', auth)
                                    for route in routes])

        self.bridge.transport = httpx.MockTransport(send)
        verify('synthetic-initial')
        rotated = self.post('/connections/providers', dict(value, apiKey='synthetic-rotated'))
        self.assertEqual(rotated.status_code, 200)
        self.assertNotIn('synthetic-rotated', rotated.text)
        value['revision'] = rotated.json()['revision']
        verify('synthetic-rotated')

        # A partial editor save must not send the remote secret to a local server.
        local = dict(value, kind='ollama', endpoint='http://localhost:11434/v1')
        refused = self.post('/connections/providers', local)
        self.assertIn(refused.status_code, (400, 422))
        verify('synthetic-rotated')
        value = local
        cleared = self.post('/connections/providers', dict(value, apiKey=None))
        self.assertEqual(cleared.status_code, 200)
        self.assertFalse(cleared.json()['hasKey'])
        verify(None)

    def test_provider_key_rotation_does_not_restart_or_split_a_stream(self):
        vault = self.app.state.connection_vault
        for engine, route in [('tutor', 'chat/completions'), ('classroom', 'responses')]:
            key = 'fixture-' + engine
            record = dict(kind='openai-compatible', endpoint='https://models.example/v1',
                          apiKey='synthetic-old', capabilities=['chat'], models=['study'])
            vault.put(self.owner, 'provider', key, record, 0)
            handle = self.bridge.capability(self.owner, key, 'provider', engine)
            calls = []
            owner = self.owner

            class ActiveReply(httpx.AsyncByteStream):
                async def __aiter__(self):
                    yield b'data: first\n\n'
                    vault.put(owner, 'provider', key, dict(record, apiKey='synthetic-new'), 1)
                    yield b'data: second\n\n'

            def send(request):
                calls.append(request.headers['authorization'])
                if len(calls) == 1:
                    return httpx.Response(200, headers={'content-type': 'text/event-stream'},
                                          stream=ActiveReply())
                return httpx.Response(200, content=b'data: next\n\n')

            def ask():
                return self.shell.post('/internal/providers/v1/' + route,
                                       json={'model': 'study', 'input': 'synthetic', 'stream': True},
                                       headers={'Authorization': 'Bearer ' + handle})

            self.bridge.transport = httpx.MockTransport(send)
            self.assertEqual(ask().content, b'data: first\n\ndata: second\n\n')
            self.assertEqual(ask().content, b'data: next\n\n')
            self.assertEqual(calls, ['Bearer synthetic-old', 'Bearer synthetic-new'])
            self.assertFalse(self.bridge.active[owner])

    def test_explicit_capability_choice_applies_to_non_chat_payloads_on_both_engines(self):
        vault = self.app.state.connection_vault
        key = 'multimodal-provider'
        provider = dict(kind='openai-compatible', endpoint='https://provider.example/v1',
                        capabilities=['chat'], models=['study'])
        record = vault.put(self.owner, 'provider', key, provider, 0)
        seen = []
        def accept(request):
            seen.append((request.url.path, request.content))
            return httpx.Response(200, json={'ok': True})
        self.bridge.transport = httpx.MockTransport(accept)
        routes = {'embeddings': 'embedding', 'audio/speech': 'speech',
                  'audio/transcriptions': 'transcription', 'audio/translations': 'transcription',
                  'images/generations': 'image', 'images/edits': 'image',
                  'images/variations': 'image', 'videos': 'video', 'videos/job/remix': 'video',
                  'search': 'search'}
        for engine in ('tutor', 'classroom'):
            handle = self.bridge.capability(self.owner, key, 'provider', engine)
            for path, purpose in routes.items():
                with self.subTest(engine=engine, path=path):
                    def submit():
                        return self.shell.post('/internal/providers/v1/' + path,
                            headers={'Authorization': 'Bearer ' + handle, 'Content-Type': 'application/octet-stream'},
                            content=b'synthetic')
                    denied = submit()
                    self.assertEqual(denied.status_code, 422)
                    self.assertEqual(denied.json()['error']['code'], 'unsupported_capability')
                    self.assertFalse(seen)
                    record = vault.put(self.owner, 'provider', key, dict(provider, capabilities=[purpose]), record['revision'])
                    self.assertEqual(submit().status_code, 200)
                    self.assertEqual(seen, [('/v1/' + path, b'synthetic')])
                    seen.clear()
                    record = vault.put(self.owner, 'provider', key, provider, record['revision'])

    def test_api_key_relay_binary_payload_and_redirect_refusal(self):
        provider=self.app.state.connection_vault.put(self.owner,'provider','test-provider',{'kind':'openai-compatible','endpoint':'https://provider.example/v1','apiKey':'synthetic-api-secret'},0)
        cap=self.bridge.capability(self.owner,provider['id'],'provider','classroom')
        seen=[]
        def send(request):
            seen.append(request);self.assertEqual(request.headers['authorization'],'Bearer synthetic-api-secret')
            return httpx.Response(200,headers={'content-type':'audio/mpeg'},content=b'synthetic-audio')
        self.bridge.transport=httpx.MockTransport(send)
        response=self.shell.post('/internal/providers/v1/audio/speech',json={'input':'hello','voice':'alloy'},headers={'Authorization':'Bearer '+cap})
        self.assertEqual(response.content,b'synthetic-audio');self.assertEqual(response.headers['content-type'],'audio/mpeg')
        self.assertEqual(str(seen[0].url),'https://provider.example/v1/audio/speech')
        self.bridge.transport=httpx.MockTransport(lambda request:httpx.Response(302,headers={'location':'http://169.254.169.254/'}))
        self.assertEqual(self.shell.get('/internal/providers/v1/models',headers={'Authorization':'Bearer '+cap}).status_code,502)

if __name__=='__main__':unittest.main()

class ReasoningRoundTripTests(unittest.TestCase):
    setUp=BridgeTests.setUp
    login=BridgeTests.login
    csrf=BridgeTests.csrf
    post=BridgeTests.post
    upstream=BridgeTests.upstream
    infer=BridgeTests.infer
    # Run the bridge fixture through a persisted tool result round trip.
    def test_reasoning_survives_chat_tool_round_trip_without_exposure(self):
        self.events=[{'type':'response.completed','response':{'status':'completed','output':[
            {'type':'reasoning','id':'reasoning-id','encrypted_content':'synthetic-private-encrypted-reasoning','summary':[]},
            {'type':'function_call','call_id':'call-private-1','name':'read_skill','arguments':'{}','namespace':'camus'}]}}]
        result=self.infer(False,{'model':'account-model','messages':[{'role':'user','content':'Learn'}],'tools':[{'type':'function','function':{'name':'read_skill','parameters':{'type':'object'}}}]})
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotIn('synthetic-private-encrypted-reasoning',result.text)
        self.events=[{'type':'response.completed','response':{'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'Ready'}]}]}}]
        result=self.infer(False,{'model':'account-model','messages':[{'role':'user','content':'Learn'},result.json()['choices'][0]['message'],{'role':'tool','tool_call_id':'call-private-1','content':'Skill text'}]})
        self.assertEqual(result.status_code,200,result.text)
        body=json.loads(self.requests[-1].content)
        self.assertEqual(body['input'][1]['encrypted_content'],'synthetic-private-encrypted-reasoning')
        self.assertNotIn(b'synthetic-private-encrypted-reasoning',self.app.state.connection_vault.path.read_bytes())
