"""Original source grants/scopes, ordered metadata and explicit selection intent."""
from dataclasses import replace
import json
import unittest
import httpx
import jwt
import test_context_resolution as context_fixture

class MaterialResolutionTests(unittest.TestCase):
    def setUp(self):
        context_fixture.ContextResolutionTests.setUp(self)
        self.service=self.app.state.material_resolution
        self.service.config=replace(self.config,openmaic_api_origin='http://classroom:3000')
        self.service.transport=httpx.MockTransport(self.native_material)
        self.denied={};self.calls=[];self.deleted=False;self.wrong_id=False;self.bad_owner=False;self.expire=False;self.too_large=False
    def native(self,request):return context_fixture.ContextResolutionTests.native(self,request)
    def native_material(self,request):
        self.assertEqual(request.method,'GET');self.assertNotIn('cookie',request.headers)
        self.calls.append((request.url.host,request.url.path,dict(request.url.params)))
        if self.expire:self.app.state.gateway_sessions.revoke_all(self.config.local_subject)
        if request.url.path in self.denied:return httpx.Response(self.denied[request.url.path],json={'private':'synthetic-private-diagnostic'})
        if self.too_large:return httpx.Response(200,content=b'{"private":"'+b'x'*(4*1024*1024)+b'"}')
        if request.url.host=='tutor':
            self.assertEqual(request.headers['authorization'],'Bearer synthetic.native.session')
            scope=request.url.params.get('dt_workspace')
            if scope in ('','study','native-general') and request.url.path=='/files/library/file-1':
                return httpx.Response(200,json={'id':'wrong' if self.wrong_id else 'file-1','sha256':('b' if scope=='study' else 'a')*64,'mime_type':'application/pdf','size_bytes':42,'is_deleted':self.deleted,'filename':'synthetic-private-title','library_path':'synthetic-private-path'})
        else:
            self.assertEqual(request.url.host,'classroom')
            token=request.headers['authorization'].removeprefix('Bearer ')
            claims=jwt.decode(token,self.app.state.gateway_assertions.private_key.public_key(),algorithms=['RS256'],audience='openmaic',issuer=self.config.issuer)
            self.assertEqual(claims['sub'],self.config.local_subject)
            if request.url.path=='/api/agent/sessions/session-1':return httpx.Response(200,json={'id':'session-1','ownerId':'user:'+('foreign' if self.bad_owner else self.config.local_subject),'prompt':'synthetic-private-prompt'})
            if request.url.path=='/api/stages/stage-1/manifest':return httpx.Response(200,json={'rev':7,'scenes':[{'id':'synthetic-private-scene','order':0,'rev':3}]})
            if request.url.path=='/api/materials/material-1':return httpx.Response(200,json={'material':{'materialId':'wrong' if self.wrong_id else 'material-1','bytes':52,'kind':'source','createdAt':'2026-12-02T00:00:00Z','originalName':'synthetic-private-title','extraction':{'status':'ready','updatedAt':12,'error':'synthetic-private-diagnostic'}}})
        return httpx.Response(404)
    def pointer(self,engine='tutor',kind='file',id='file-1',scope=''):
        return {'reference':{'engine':engine,'kind':kind,'id':id},'workspace':{'engine':engine,'kind':'workspace','id':scope} if scope is not None else None}
    def call(self,references=(),mode='selected',context=None,extra=None,headers=None):
        raw={'context':context,'selection':{'mode':mode,'references':list(references)}};raw.update(extra or {})
        result=self.client.post('/gateway/study-context/materials/resolve',json=raw,headers=headers or {'Origin':self.config.authority_origin,'X-CSRF-Token':self.csrf})
        self.assertNotIn('synthetic-private',result.text);self.assertNotIn('user:'+self.config.local_subject,result.text)
        return result
    def test_ordered_both_engine_references_keep_original_scope_and_version_kind(self):
        classroom=self.pointer('classroom','material','material-1',None);tutor=self.pointer()
        result=self.call([classroom,tutor]);self.assertEqual(result.status_code,200,result.text)
        rows=result.json()['references'];self.assertEqual([r['reference'] for r in rows],[classroom['reference'],tutor['reference']])
        self.assertEqual(rows[1]['resolvedWorkspace']['id'],'native-general');self.assertEqual(rows[1]['version'],{'kind':'sha256','value':'a'*64})
        self.assertEqual(rows[0]['version']['kind'],'native-metadata');self.assertEqual(rows[0]['metadata']['processingState'],'ready')
        self.assertTrue(all(r['availability']=='registered' for r in rows))
        self.assertIsNone(self.app.state.connection_vault.get(self.config.local_subject,'study-context','current'))
    def test_same_id_in_two_original_workspaces_is_distinct(self):
        result=self.call([self.pointer(scope='study'),self.pointer(scope='')]);self.assertEqual(result.status_code,200,result.text)
        self.assertEqual([r['version']['value'] for r in result.json()['references']],['b'*64,'a'*64])
    def test_general_alias_duplicates_are_refused_after_native_resolution(self):
        self.assertEqual(self.call([self.pointer(),self.pointer(scope='native-general')]).status_code,400)
    def test_missing_source_scope_never_turns_into_general(self):
        self.assertEqual(self.call([self.pointer(scope=None)]).status_code,400);self.assertEqual(self.calls,[]);self.assertEqual(self.seen,[])
        self.assertEqual(self.call([self.pointer(scope='foreign')]).status_code,404);self.assertEqual(self.calls,[])
    def test_account_and_session_classroom_grants_are_original(self):
        source=self.pointer('classroom','material','material-1','session-1')
        result=self.call([source]);self.assertEqual(result.status_code,200,result.text);self.assertEqual(self.calls[-1][2],{'sessionId':'session-1'})
        self.bad_owner=True;self.assertEqual(self.call([source]).status_code,502)
        self.bad_owner=False;self.denied['/api/materials/material-1']=404;self.assertEqual(self.call([source]).status_code,404)
    def test_deleted_mismatched_redirected_or_denied_references_are_not_success(self):
        self.deleted=True;self.assertEqual(self.call([self.pointer()]).status_code,404);self.deleted=False
        self.wrong_id=True;self.assertEqual(self.call([self.pointer()]).status_code,502);self.wrong_id=False
        for status in (401,403,404,302,503):
            self.denied['/files/library/file-1']=status;self.assertEqual(self.call([self.pointer()]).status_code,status if status in (401,403,404) else 502)
    def test_none_and_inherit_are_explicit_and_never_expand_to_every_resource(self):
        none=self.call(mode='none');self.assertEqual(none.status_code,200);self.assertEqual(none.json()['policy'],'none');self.assertEqual(self.calls+self.seen,[])
        self.assertEqual(self.call(mode='inherit').status_code,400)
        context=self.pointer('tutor','workspace','',None)
        inherited=self.call(mode='inherit',context=context);self.assertEqual(inherited.status_code,200,inherited.text);self.assertEqual(inherited.json()['policy'],'native');self.assertEqual(inherited.json()['references'],[])
    def test_classroom_stage_or_workspace_context_uses_original_owner_metadata(self):
        for kind,id in [('stage','stage-1'),('workspace','session-1')]:
            result=self.call(mode='inherit',context=self.pointer('classroom',kind,id,None));self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(result.json()['context']['resolvedReference']['id'],id)
        self.assertEqual(self.call(mode='inherit',context=self.pointer('classroom','stage','foreign',None)).status_code,404)
    def test_forged_authority_or_scope_and_missing_csrf_make_no_resource_requests(self):
        self.assertEqual(self.call([self.pointer()],extra={'owner':'other'}).status_code,400)
        raw=self.pointer();raw['owner']='other';self.assertEqual(self.call([raw]).status_code,400)
        raw=self.pointer();raw['workspace']['engine']='classroom';self.assertEqual(self.call([raw]).status_code,400)
        self.assertEqual(self.call([self.pointer()],headers={'Origin':self.config.authority_origin}).status_code,403)
        self.assertEqual(self.call([self.pointer()],headers={'Origin':'https://other.invalid','X-CSRF-Token':self.csrf}).status_code,403)
        self.assertEqual(self.calls+self.seen,[])
    def test_revocation_during_resolution_and_oversized_metadata_fail_closed(self):
        self.too_large=True;self.assertEqual(self.call([self.pointer()]).status_code,502);self.too_large=False
        self.expire=True;self.assertEqual(self.call([self.pointer()]).status_code,401)
    def test_mixed_failure_has_no_partial_success_or_fallback(self):
        self.denied['/api/materials/material-1']=403
        result=self.call([self.pointer(),self.pointer('classroom','material','material-1',None)]);self.assertEqual(result.status_code,403)
    def test_unsupported_kind_and_dot_segments_cannot_be_another_native_target(self):
        self.assertEqual(self.call([self.pointer(kind='unknown')]).status_code,409)
        self.assertEqual(self.call([self.pointer('classroom','material','..',None)]).status_code,404)
        self.assertEqual(self.calls,[])

if __name__=='__main__':unittest.main()
