"""Capability readback does not flatten roles, lose nulls or claim live inference."""
import copy
import json
import time
import unittest
import httpx
import test_native_settings as native_fixture
from capability_readiness import TUTOR, selected_connection

class ReadinessTests(unittest.TestCase):
    setUp_fixture = native_fixture.NativeSettingsTests.setUp_fixture
    csrf = native_fixture.NativeSettingsTests.csrf
    post = native_fixture.NativeSettingsTests.post
    def setUp(self):
        native_fixture.NativeSettingsTests.setUp(self)
        self.snapshot = {'schema_version':'deeptutor.settings-readiness/v2','rows':[
            {'id':'catalog.'+name,'state':'enabled_verified' if name=='llm' else 'not_selected','configured':name=='llm','enabled':name=='llm','available':True,'verified':name=='llm','required':name=='llm','unexpected':'synthetic-private-value'} for name in TUTOR]}
        self.classroom['slots'] = [
            {'slot':'llm','capability':'chat','locked':True,'effective':{'status':'disabled'},'assignment':None},
            {'slot':'course.content','capability':'chat','locked':False,'effective':{'status':'assigned','providerId':'old','apiKey':'synthetic-private-value'},'source':{'kind':'workspace'}},
            {'slot':'course.content.quiz','capability':'chat','locked':False,'effective':{'status':'assigned','providerId':'old'},'source':{'kind':'inherited','from':'course.content'}},
            {'slot':'asr','capability':'asr','locked':False,'effective':{'status':'unassigned'}},
        ]
        self.failure = None
    def native(self, request):
        self.calls.append((request.method, request.url.path, None))
        self.assertEqual(request.method,'GET')
        self.assertTrue(request.headers['authorization'].startswith('Bearer '))
        if self.failure and request.url.path==self.failure[0]:return httpx.Response(self.failure[1],json={'detail':'synthetic-private-value'})
        if request.url.path=='/api/settings/readiness':return httpx.Response(200,json=self.snapshot)
        if request.url.host=='tutor':return httpx.Response(200,json={'catalog':self.tutor})
        return httpx.Response(200,json=self.classroom)
    def read(self):
        result=self.shell.get('/gateway/connections/readiness');self.assertEqual(result.status_code,200,result.text)
        self.assertNotIn('synthetic-private',result.text);self.assertNotIn('apiKey',result.text)
        self.assertFalse(result.json()['modelRequestsMade']);return result.json()['engines']
    def test_native_authorities_locks_inherited_children_and_browser_speech_survive(self):
        before=copy.deepcopy((self.tutor,self.classroom));engines=self.read();self.assertEqual((self.tutor,self.classroom),before)
        tutor,classroom=engines;self.assertEqual(len(tutor['rows']),8);self.assertEqual(tutor['rows'][0]['status'],'configured')
        rows={r['id']:r for r in classroom['rows']}
        self.assertEqual(rows['llm']['status'],'disabled');self.assertTrue(rows['llm']['locked'])
        self.assertEqual(rows['course.content.quiz']['status'],'configured');self.assertEqual(rows['course.content.quiz']['inheritedFrom'],'course.content')
        self.assertEqual(rows['asr']['status'],'browser')
        self.classroom['slots'][-1]['effective']={'status':'disabled'}
        self.assertEqual(self.read()[1]['rows'][-1]['status'],'disabled')
    def test_native_permission_failure_is_independent_and_not_empty_success(self):
        self.failure=('/api/settings/readiness',403);engines=self.read()
        self.assertEqual(engines[0],{'engine':'tutor','status':'forbidden','rows':[]})
        self.assertEqual(engines[1]['status'],'available')
    def test_malformed_contract_cannot_be_reported_configured(self):
        self.snapshot['rows'][0]['verified']='false';self.assertEqual(self.read()[0]['status'],'unavailable')
        self.snapshot['rows'][0]['verified']=True;self.snapshot['rows'].pop();self.assertEqual(self.read()[0]['status'],'unavailable')
    def test_reconnect_status_is_current_and_never_renews_or_changes_native_choice(self):
        vault=self.app.state.connection_vault;owner=self.config.local_subject
        vault.put(owner,'preferences','learning',{'kind':'chatgpt','connection':'test-account','model':'model-x'},0)
        connection=selected_connection(vault,owner);self.tutor['services']['llm']['active_profile_id']=connection['generated']
        self.classroom['slots'][2]['effective']['providerId']=connection['generated']
        vault.put(owner,'chatgpt','test-account',{'access_token':None,'refresh_token':None,'expires_at':0,'scopes':['chatgpt.tokens.use.direct']},0)
        before=copy.deepcopy(self.tutor);engines=self.read();self.assertEqual(engines[0]['rows'][0]['status'],'needs_reconnect');self.assertEqual(engines[1]['rows'][2]['status'],'needs_reconnect');self.assertEqual(self.tutor,before)
        old=vault.get(owner,'chatgpt','test-account');vault.put(owner,'chatgpt','test-account',{'access_token':'synthetic-private-value','expires_at':time.time()+3600,'scopes':['chatgpt.tokens.use.direct']},old['revision'])
        self.assertEqual(self.read()[0]['rows'][0]['status'],'configured')
        self.tutor['services']['llm']['active_profile_id']='original-custom';self.assertEqual(self.read()[0]['rows'][0]['source'],'native')
    def test_nonselected_saved_account_and_task_reference_stay_connected(self):
        from capability_readiness import connection_state
        vault=self.app.state.connection_vault;owner=self.config.local_subject
        record={'kind':'chatgpt','connection':'task-account','model':'task-model'}
        vault.put(owner,'review','review-saved',record,0)
        vault.put(owner,'chatgpt','task-account',{'access_token':None,'expires_at':0,'scopes':['chatgpt.tokens.use.direct']},0)
        generated=connection_state(vault,owner,record)['generated']
        self.tutor['services']['task']['selection']['profile_id']=generated
        self.snapshot['rows'][1].update(state='enabled_verified',configured=True,enabled=True,verified=True)
        self.classroom['slots'][2]['effective']['providerId']=generated
        report=self.read()
        self.assertEqual(report[0]['rows'][0]['status'],'configured')
        self.assertEqual(report[0]['rows'][1]['status'],'needs_reconnect')
        self.assertEqual(report[0]['rows'][1]['source'],'saved_connection')
        self.assertEqual(report[1]['rows'][2]['status'],'needs_reconnect')
        self.assertEqual(report[1]['rows'][1]['status'],'configured')

    def test_config_only_role_is_retained_without_claiming_an_owner_editor(self):
        self.classroom['slots'].append({'slot':'agent.title','capability':'chat','configOnly':True,'locked':False,'effective':{'status':'assigned'}})
        row=self.read()[1]['rows'][-1]
        self.assertTrue(row['configOnly']);self.assertIsNone(row['setting']);self.assertFalse(row['locked'])

    def test_native_unselected_task_reference_is_not_a_broken_engine(self):
        self.tutor['services']['task']['selection']=None
        report=self.read()
        self.assertEqual(report[0]['status'],'available')
        self.assertEqual(report[0]['rows'][1]['status'],'follows_chat')

    def test_inherit_mode_does_not_activate_old_profile_or_drop_task_pins(self):
        self.tutor['services']['task'].update(mode='inherit',active_profile_id='old',active_model_id='old-model',overrides={'reading_quiz':{'mode':'reference','selection':{'profile_id':'old','model_id':'old-model'}}})
        self.snapshot['rows'][1].update(state='enabled_verified',configured=True,enabled=True,verified=True)
        before=copy.deepcopy(self.tutor);row=self.read()[0]['rows'][1]
        self.assertEqual(row['status'],'follows_chat');self.assertEqual(row['source'],'conversation_default');self.assertEqual(row['taskOverrides'],1);self.assertEqual(self.tutor,before)

    def test_only_authenticated_authority_reads_its_own_connections(self):
        self.shell.cookies.clear();self.assertEqual(self.shell.get('/gateway/connections/readiness').status_code,401)

if __name__=='__main__':unittest.main()
