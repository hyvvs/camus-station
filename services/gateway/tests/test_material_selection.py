"""One context revision; explicit material intent is never silently attached."""
import unittest
import httpx
from fastapi.testclient import TestClient
from app import create_app
import test_material_resolution as fixture


class MaterialSelectionTests(unittest.TestCase):
    native = fixture.MaterialResolutionTests.native
    native_material = fixture.MaterialResolutionTests.native_material
    pointer = fixture.MaterialResolutionTests.pointer

    def setUp(self):
        fixture.MaterialResolutionTests.setUp(self)
        self.context = self.pointer('tutor','workspace','',None)
        self.headers = {'Origin':self.config.authority_origin,'X-CSRF-Token':self.csrf}
        r=self.client.post('/gateway/study-context/select',json={'revision':0,**self.context},headers=self.headers)
        self.assertEqual(r.status_code,200,r.text)
        self.revision=r.json()['revision']

    def select(self,refs=(),mode='selected',revision=None,context=None,extra=None,headers=None):
        body={'revision':self.revision if revision is None else revision,'context':self.context if context is None else context,'selection':{'mode':mode,'references':list(refs)}}
        body.update(extra or {})
        r=self.client.post('/gateway/study-context/materials/select',json=body,headers=self.headers if headers is None else headers)
        self.assertNotIn('synthetic-private',r.text)
        return r

    def read(self):
        r=self.client.get('/gateway/study-context/materials')
        self.assertNotIn('synthetic-private',r.text)
        return r

    def record(self):
        return self.app.state.connection_vault.get(self.config.local_subject,'study-context','current')

    def capture(self, saved, **updates):
        row = saved['materials']
        body = dict(context=row['context'], selection=row['selection'], revision=saved['revision'])
        body.update(updates)
        response = self.client.post('/gateway/study-context/materials/capture', json=body, headers=self.headers)
        self.assertNotIn('synthetic-private',response.text)
        return response

    def test_capture_is_ordered_scope_bound_and_read_only(self):
        refs = [self.pointer('classroom','material','material-1',None), self.pointer(), self.pointer(scope='study')]
        saved = self.select(refs).json()
        original = self.record()
        response = self.capture(saved)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json(), self.capture(saved).json())
        rows = response.json()['sources']
        self.assertEqual([row['reference'] for row in rows],[r['reference'] for r in refs])
        self.assertEqual([row['version']['kind'] for row in rows],['native-metadata','sha256','sha256'])
        self.assertEqual([row['workspace']['id'] for row in rows[1:]],['native-general','study'])
        self.assertEqual(len(set(row['sourceId'] for row in rows)),3)
        self.assertEqual(rows[0]['versionStrength'],'metadata-only')
        self.assertFalse(response.json()['contentTransferred'])
        self.assertNotIn('metadata":',response.text)
        self.assertEqual(self.record(),original)

    def test_capture_rechecks_grants_version_and_reselection(self):
        saved = self.select([self.pointer()]).json()
        before = self.capture(saved).json()['sources'][0]
        self.denied['/files/library/file-1']=403
        self.assertEqual(self.capture(saved).status_code,403)
        self.denied.clear()
        def changed(request):
            result = self.native_material(request)
            if request.url.path=='/files/library/file-1':
                return httpx.Response(200,json=dict(result.json(),sha256='d'*64))
            return result
        self.service.transport=httpx.MockTransport(changed)
        self.assertEqual(self.capture(saved).status_code,409)
        updated = self.select([self.pointer()],revision=saved['revision']).json()
        after = self.capture(updated).json()['sources'][0]
        self.assertEqual(before['sourceId'],after['sourceId'])
        self.assertNotEqual(before['versionId'],after['versionId'])
        self.assertEqual(self.capture(saved).status_code,409)

    def test_capture_never_expands_a_selection_or_applies_it_to_another_view(self):
        saved = self.select([self.pointer()]).json()
        self.assertEqual(self.capture(saved,selection={'mode':'inherit','references':[]}).status_code,409)
        self.assertEqual(self.capture(saved,context=None).status_code,409)
        self.assertEqual(self.capture(saved,owner='other').status_code,400)
        scoped = self.pointer('tutor','workspace','study',None)
        self.assertEqual(self.capture(saved,context=scoped).status_code,409)
        moved=self.client.post('/gateway/study-context/select',json={'revision':saved['revision'],**scoped},headers=self.headers)
        self.assertEqual(self.capture(saved,revision=moved.json()['revision']).status_code,409)

    def test_capture_preserves_none_and_inherit_without_claiming_engine_delivery(self):
        for mode,policy in [('none','none'),('inherit','native')]:
            saved = self.select(mode=mode).json()
            self.revision = saved['revision']
            result = self.capture(saved).json()
            self.assertEqual((result['policy'],result['sources']),(policy,[]))
            self.assertFalse(result['contentTransferred'])

    def test_capture_rejects_expired_session_and_missing_csrf(self):
        saved = self.select([self.pointer()]).json()
        self.headers = {}
        self.assertEqual(self.capture(saved).status_code,403)
        self.headers = {'Origin':self.config.authority_origin,'X-CSRF-Token':self.csrf}
        self.expire=True
        self.assertEqual(self.capture(saved).status_code,401)

    def test_explicit_mixed_selection_is_ordered_durable_and_in_same_record(self):
        refs=[self.pointer('classroom','material','material-1',None),self.pointer()]
        r=self.select(refs);self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['revision'],self.revision+1)
        self.assertEqual(self.read().json(),r.json())
        saved=self.record();self.assertEqual(saved['selection']['reference'],self.context['reference'])
        self.assertEqual(saved['materials']['selection']['references'],refs)
        self.assertEqual(saved['nativeActor'],{'engine':'tutor','id':'native-owner'})
        self.assertIsNone(self.app.state.connection_vault.get(self.config.local_subject,'material-selection','current'))
        app=create_app(self.config)
        app.state.native_context_resolver.transport=httpx.MockTransport(self.native)
        app.state.material_resolution.config=self.service.config
        app.state.material_resolution.transport=httpx.MockTransport(self.native_material)
        with TestClient(app,base_url=self.config.authority_origin) as client:
            client.cookies.set(self.config.session_cookie,self.token)
            self.assertEqual(client.get('/gateway/study-context/materials').json(),r.json())

    def test_none_and_inherit_remain_explicit_without_expanding(self):
        for mode in ('none','inherit'):
            r=self.select(mode=mode);self.assertEqual(r.status_code,200,r.text)
            self.revision=r.json()['revision']
            v=self.read().json()['materials'];self.assertEqual(v['selection'],{'mode':mode,'references':[]})
            self.assertEqual(v['resolution']['policy'],'none' if mode=='none' else 'native')
            self.assertEqual(v['resolution']['references'],[])

    def test_navigation_keeps_capture_but_never_applies_to_other_context(self):
        r=self.select([self.pointer()]);self.assertEqual(r.status_code,200,r.text)
        previous=self.record()['materials']
        scoped=self.pointer('tutor','workspace','study',None)
        r=self.client.post('/gateway/study-context/select',json={'revision':r.json()['revision'],**scoped},headers=self.headers)
        self.assertEqual(r.status_code,200,r.text)
        result=self.read().json()['materials'];self.assertEqual(result['status'],'verified');self.assertFalse(result['appliesToCurrentContext'])
        self.assertEqual(self.record()['materials'],previous)
        self.assertEqual(self.select([self.pointer()],revision=r.json()['revision']).status_code,409)

    def test_changed_source_reports_review_and_does_not_repair_stored_snapshot(self):
        r=self.select([self.pointer()]);self.assertEqual(r.status_code,200,r.text);before=self.record()
        original=self.service.transport
        def changed(request):
            value=self.native_material(request)
            if request.url.path=='/files/library/file-1':
                row=value.json();row['sha256']='c'*64;return httpx.Response(200,json=row)
            return value
        self.service.transport=httpx.MockTransport(changed)
        read=self.read();self.assertEqual(read.status_code,200,read.text);self.assertEqual(read.json()['materials']['status'],'changed')
        self.assertEqual(self.record(),before);self.service.transport=original

    def test_revoked_deleted_and_failed_sources_are_not_silently_removed(self):
        self.assertEqual(self.select([self.pointer()]).status_code,200);before=self.record()
        for code in (401,403,404,503):
            self.denied['/files/library/file-1']=code
            r=self.read();self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()['materials']['status'],'unavailable')
            self.assertFalse(r.json()['materials']['appliesToCurrentContext'])
            self.assertNotIn('resolution',r.json()['materials']);self.assertEqual(self.record(),before)
        self.denied.clear();self.deleted=True;self.assertEqual(self.read().json()['materials']['status'],'unavailable');self.assertEqual(self.record(),before)

    def test_cas_and_authorization_failures_preserve_entire_original_record(self):
        first=self.select([self.pointer()]);self.assertEqual(first.status_code,200);before=self.record()
        self.assertEqual(self.select(mode='none').status_code,409)
        self.assertEqual(self.select(mode='none',revision=before['revision'],extra={'owner':'other'}).status_code,400)
        self.assertEqual(self.select(mode='none',revision=before['revision'],headers={}).status_code,403)
        self.assertEqual(self.record(),before)
        self.revision=before['revision'];self.expire=True
        self.assertEqual(self.select([self.pointer()]).status_code,401);self.assertEqual(self.record(),before)

    def test_unknown_material_structure_cannot_be_overwritten_by_older_writer(self):
        self.assertEqual(self.select([self.pointer()]).status_code,200)
        record=self.record();record['materials']['future']={'preserve':42}
        saved=self.app.state.connection_vault.put(self.config.local_subject,'study-context','current',{k:v for k,v in record.items() if k not in ('id','revision')},record['revision']);self.revision=saved['revision']
        self.assertEqual(self.read().status_code,502)
        self.assertEqual(self.select(mode='none').status_code,502)
        self.assertEqual(self.record(),saved)

    def test_existing_vault_size_limit_refuses_save_without_losing_unknown_data(self):
        stored=self.record();stored['future']='x'*(2*1024*1024-2000)
        saved=self.app.state.connection_vault.put(self.config.local_subject,'study-context','current',{k:v for k,v in stored.items() if k not in ('id','revision')},stored['revision']);self.revision=saved['revision']
        self.assertEqual(self.select([self.pointer()]).status_code,413)
        self.assertEqual(self.record(),saved)

    def test_wrong_context_alias_and_unknown_record_fields_are_preserved(self):
        stored=self.record();stored['future']={'preserve':42};saved=self.app.state.connection_vault.put(self.config.local_subject,'study-context','current',{k:v for k,v in stored.items() if k not in ('id','revision')},stored['revision']);self.revision=saved['revision']
        alias=self.pointer('tutor','workspace','native-general',None)
        r=self.select([self.pointer()],context=alias);self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.record()['future'],{'preserve':42})
        self.assertTrue(self.read().json()['materials']['appliesToCurrentContext'])


if __name__=='__main__':unittest.main()
