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

    def test_unknown_model_and_hosted_capabilities_do_not_reach_inference(self):
        response=self.infer(body={'model':'not-authorized','messages':[]})
        self.assertEqual(response.status_code,400)
        response=self.shell.post('/internal/providers/v1/responses',json={'model':'account-model','input':'x','tools':[{'type':'image_generation'}]},headers={'Authorization':'Bearer '+self.key})
        self.assertEqual(response.status_code,400)
        self.assertTrue(all(r.method=='GET' for r in self.requests))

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
