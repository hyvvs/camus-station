"""Real native feedback and decisions, only in a freshly restored synthetic stack."""
import json
import re


# Pass this fixture on stdin to the restored project's original learning service.
# It must find the expected *existing*, empty test path before ever writing.
NATIVE = b"""
import sys,time
from pathlib import Path
from deeptutor.learning.models import KnowledgePoint,LearningModule
from deeptutor.learning.service import LearningService
from deeptutor.learning.storage import LearningStore

path,phase=sys.argv[1:]
assert Path('/app/data/.camus-packaging-marker').is_file()
store=LearningStore()
service=LearningService(store)
original=store.load(path)
assert original is not None and original.book_id==path
if phase in ('seed','peer'):
    assert not original.modules and not original.quiz_attempts and not original.learning_evidence
    with store.transaction(path) as tx:
        point=KnowledgePoint(id='method-demo',name='Practice',type='concept',module_id='module')
        tx.progress.modules=[LearningModule(id='module',name='Example',order=1,knowledge_points=[point])]
        tx.touch()
else:
    assert phase=='correct' and len(original.quiz_attempts)==3
    assert original.learner_profile.teaching_observations['fixture'].strategy=='analogy'
saved=store.load(path)
positive=phase=='seed'
quote='The analogy helped.' if positive else 'I meant that the example did not help.'
if phase=='peer':
    quote='The analogy did not help.'
service.record_learner_profile(path,fields={},session_id='fixture-'+phase,turn_id='report-'+phase,
    expected_revision=saved.version,learner_message=quote,teaching_updates=[
       dict(kind='observation',key='fixture',op='upsert',basis='learner_report',
            knowledge_point_id='method-demo',text='Private synthetic feedback',evidence=quote,
            outcome='helped' if positive else 'not_helped',strategy='analogy' if phase!='correct' else 'example')])
if phase!='correct':
    with store.transaction(path) as tx:
        # Use the real native grader. Two application tags on the peer
        # are followed by two separate, unassisted successes.
        for i in range(3 if positive else 4):
            missed=i==2 if positive else i<2
            service._apply_grade(tx.progress,question_id='test-'+str(i),knowledge_point_id='method-demo',
                module_id='module',user_answer='B' if missed else 'A',expected_answer='A',
                question_type='single_choice',assistance_used=positive and i==1,session_id='graded-'+str(i),
                verdict={'result':'incorrect' if missed else 'correct'})
        tx.touch()
    if phase=='peer':
        from deeptutor.learning.assessment import AssessmentRecord, _apply_linked_retention
        for source in ('book','immersive_reading'):
            record=AssessmentRecord(origin_type='document_analysis',origin_ref='fixture-'+source,
                question_id='test-0',question='Synthetic linked check',mastery_path_id=path,
                knowledge_point_id='method-demo',turn_id='focus',source=source,
                assessment_type='focus_check',result='incorrect')
            def deliver():
                return _apply_linked_retention(record,result='incorrect',attempt_id='linked-'+source)
            assert deliver() and not deliver()
        updated=store.load(path)
        assert len(updated.learning_evidence)==6 and len(updated.quiz_attempts)==4
else:
    current=store.load(path)
    assert original.quiz_attempts==current.quiz_attempts
    assert original.learning_evidence==current.learning_evidence
"""


def prepare_review(project, request, compose, device):
    if not re.fullmatch('camus-runtime-smoke-[0-9a-f]{10}', project):
        raise ValueError('Use the disposable runtime check')

    def post(path, payload, expected=200, request=request):
        status, body = request('GET','/gateway/auth/csrf')
        assert status == 200
        headers = {'X-CSRF-Token':json.loads(body)['csrfToken']}
        status, body = request('POST', path, json.dumps(payload).encode(),headers)
        assert status == expected, (path,status,expected)
        return json.loads(body)

    def teaching(action, expected=200, **values):
        return post('/gateway/study-context/teaching/'+action,values,expected)

    def other(action, expected=200, **values):
        return post('/gateway/study-context/teaching/'+action,values,expected,device)

    def open_device():
        assert post('/gateway/workspace/open',{},200,device)['authenticated']
        first=teaching('inspect',watchChanges=True)
        second=other('inspect',watchChanges=True)
        assert first['viewId']!=second['viewId'] and first['changeId']!=second['changeId']
        assert first['general']==second['general'] and first['subjects']==second['subjects']

    def memory(client, doc, edit=None, expected=200, checked=True):
        url='/native/tutor/api/memory/doc/'+doc+('/checked' if checked else '')
        status,body=client('GET',url) if edit is None else client('PUT',url,json.dumps(edit).encode())
        assert status==expected,(doc,status,expected)
        result=json.loads(body)
        if expected==200 and checked:
            assert set(result)=={'content','revision'} and len(result['revision'])==64
        return result

    def set_access(enabled):
        state=teaching('inspect')
        assert state['enabled'] != enabled and state['recommendations'] != enabled
        if enabled:
            state=teaching('enable',accessRevision=state['accessRevision'],enabled=True)
        teaching('recommendations',accessRevision=state['accessRevision'],
                 reviewRevision=state['reviewRevision'],recommendations=enabled)
        if not enabled:
            teaching('enable',accessRevision=state['accessRevision'],enabled=False)

    assert post('/gateway/workspace/open',{})['authenticated']
    open_device()
    empty=teaching('inspect')
    originals={}
    for doc in ('L2/chat','L3/preferences'):
        first=memory(request,doc)
        assert first==memory(device,doc) and first['content']==''
        saved=memory(request,doc,dict(first,content='# Private example\\n'))
        assert saved['revision']!=first['revision']
        stale_edit=dict(first,content='Replace with a forgotten preference')
        memory(device,doc,stale_edit,409)
        assert saved==memory(device,doc)
        assert saved['content']==memory(request,doc,checked=False)['content']
        originals[doc]=saved
    # The unmodified native client still reads and writes the same document.
    old=originals["L2/chat"]
    native={"content":"# Original client edit\\n"}
    assert memory(device,"L2/chat",native,checked=False)["saved"]
    memory(request,"L2/chat",old,409)
    originals["L2/chat"]=memory(request,"L2/chat")
    assert originals["L2/chat"]["content"]==native["content"]
    assert empty==teaching('inspect')
    set_access(True)
    result=post('/native/tutor/api/mastery-paths/topics?dt_workspace=',
                {'name':'Method review fixture','goal':'Check mixed evidence in a synthetic path'})
    path=result['path_id']
    assert isinstance(path,str) and path
    scope=dict(recipient=dict(reference=dict(engine='tutor',kind='workspace',id=''),workspace=None),
               pathId=path,objective='method-demo')

    def evidence():
        window=teaching('window',**scope,methods=True)
        row,=window['methods']
        assert not any(word in json.dumps(row) for word in ('fixture','graded-', 'Private','learner_profile'))
        return row,dict(scope,window=window['window'],token=row['token'])

    def record(phase):
        compose('exec','-T','tutor-core-api','python','-B','-',path,phase,input=NATIVE)

    record('seed')
    peer=post('/native/tutor/api/mastery-paths/topics?dt_workspace=',
              {'name':'Second path fixture','goal':'Check an independent method report'})['path_id']
    assert peer and peer!=path
    compose('exec','-T','tutor-core-api','python','-B','-',peer,'peer',input=NATIVE)

    def assign(target,subject):
        args=dict(recipient=scope['recipient'],pathId=target)
        state=teaching('state',**args)
        teaching('select',subject=subject,**args,**{k:state[k] for k in ('revision','accessRevision','pathVersion')})

    subjects={}
    guidance={'Physics':dict(pace='step',goal='explain',interest='nature'),
              'Geometry':dict(pace='step',goal='use',interest='art')}
    for target,name in ((path,'Physics'),(peer,'Geometry')):
        profile=teaching('inspect')
        subject=teaching('save',revision=profile['revision'],accessRevision=profile['accessRevision'],
                         subject=None,name=name,values=guidance[name])['focus']
        subjects[name]=subject
        assign(target,subject)

    def compare():
        mixed=teaching("window",**dict(scope,pathId=peer))["history"]
        assert mixed["scoped"] and mixed["count"]==6 and mixed["attempts"]==4
        assert [row["index"] for row in mixed["entries"]]==list(range(4))
        assert not any(word in json.dumps(mixed) for word in ("linked-", "fixture", "graded-", "test-"))
        source=dict(recipient=scope['recipient'],pathId=path)
        query=dict(source,window=teaching('window',**source)['window'],peer=peer)
        preview=teaching('compare',**query)
        assert preview['subject']=='Physics' and preview['paths']==[
            dict(id=peer,subject='Geometry',name='Second path fixture')]
        assert preview['goals']==[dict(id='method-demo',name='Practice')]
        answer=teaching('compare',**query,point='method-demo',scope=preview['scope'])
        row,=answer['methods']
        assert row['method']=='analogy' and row['report']=='not_helped'
        assert (row['checks'],row['independent'],row['misses'])==(4,2,2)
        assert row['progress']==dict(recurring={'application':2},independentRun=2,setback=False)
        assert 'token' not in row
        return dict(query,point='method-demo',scope=preview['scope'])

    # The outcome proof is bound to the session. A deliberate rejection
    # belongs to this path and must outlive the session and the worker.
    outcome=dict(recipient=scope["recipient"],pathId=path,fingerprint="a"*64)
    preview=teaching("review",**outcome)
    assert not preview["handled"]
    stale=dict(outcome,**{k:preview[k] for k in ("revision","accessRevision","proof","subject")})
    assert teaching("decline",**stale)["handled"]
    target=dict(recipient=scope["recipient"],pathId=path)

    def recommend(action="recommend"):
        return teaching(action,window=teaching("window",**target)["window"],**outcome)

    def practice_for(name):
        # A separate eligible result. Never reopen the dismissed exercise.
        active=dict(outcome,fingerprint="b"*64,window=teaching("window",**target)["window"])
        assert teaching("recommend",**active)["practice"]==guidance[name]
        return active

    practice_for('Physics')
    assert recommend()["available"]
    assert not recommend("dismiss")["available"]
    history=teaching("inspect")["history"]

    compare()
    row,choice=evidence()
    assert row['method']=='analogy' and row['report']=='helped'
    assert (row['checks'],row['independent'],row['misses'],row['latest'])==(3,1,1,'miss')
    assert row['progress']==dict(recurring={},independentRun=0,setback=True)
    before_exclusion = teaching('changes')
    assert set(before_exclusion) == {'changeId'}
    assert teaching('method-choice',**choice,excluded=True)['changed']
    after_exclusion = teaching('changes')
    assert after_exclusion != before_exclusion
    print('Native method feedback and later checks verified before restart')

    def after_restart():
        assert post('/gateway/workspace/open',{})['authenticated']
        open_device()
        signal=teaching("changes")
        for doc,saved in originals.items():
            assert memory(request,doc)==saved==memory(device,doc)
            update=memory(device,doc,dict(saved,content='# Corrected locally\\n'))
            memory(request,doc,dict(saved,content='Old draft'),409)
            assert update==memory(request,doc)
            assert memory(request,doc,checked=False)['content']==update['content']
        assert signal==teaching("changes")
        assert evidence()[0]['excluded']
        assert teaching("review",**outcome)["handled"]
        assert not teaching("review",**dict(outcome,pathId=peer))["handled"]
        assert not recommend()["available"]
        teaching("apply",409,field="pace",value="concise",**stale)
        assert history==teaching("inspect")["history"]
        assert teaching("changes")==signal
        print("Decline and dismissal survived volume restore. Stale application refused, other path unaffected.")
        hidden,restore=evidence()
        assert hidden['excluded'] and set(hidden)=={'token','excluded'}
        teaching('method-choice',409,**choice,excluded=False)
        signal = teaching('changes')
        assert teaching('inspect',watchChanges=True)['changeId'] == signal['changeId']
        assert teaching('method-choice',**restore,excluded=False)['changed']
        assert teaching('changes') != signal
        restored,old=evidence()
        assert restored['checks']==3 and restored['latest']=='miss'
        assert restored['progress']==row['progress']
        previous=compare()
        old_exercise=practice_for('Physics')
        assign(path,subjects['Geometry'])
        teaching("recommend",409,**old_exercise)
        practice_for('Geometry')
        teaching('compare',409,**previous)
        teaching('method-choice',409,**old,excluded=True)
        assert teaching("review",**outcome)["handled"]
        assert not recommend()["available"]
        same,_=evidence()
        def without_token(result):
            return {k:v for k,v in result.items() if k!='token'}
        assert without_token(same)==without_token(restored)
        assign(path,subjects['Physics'])
        teaching('compare',409,**previous)
        previous=compare()
        old_exercise=practice_for('Physics')
        def change_subject(action,**data):
            state=other("inspect")
            other(action,revision=state["revision"],accessRevision=state["accessRevision"],**data)
        before=teaching('state',**target)
        change_subject("save",subject=subjects["Physics"],name="Physics",values=dict(goal="exam",interest="history"))
        teaching("recommend",409,**old_exercise)
        teaching("compare",409,**previous)
        revised_state=teaching('state',**target)
        assert revised_state['values']==dict(goal="exam",interest="history")
        assert revised_state['values']==other('state',**target)['values']
        teaching('select',409,**target,subject='',**{k:before[k] for k in ('revision','accessRevision','pathVersion')})
        change_subject("undo")
        practice_for('Physics')
        assert not recommend()["available"]
        same,_=evidence()
        assert without_token(same)==without_token(restored)
        previous=compare()
        print('Restored goals and examples followed the current subject, correction and undo.')
        print('Reassignment kept native outcomes and decisions. Superseded comparisons stayed closed.')
        pending=practice_for('Physics')
        current=other('state',**target)
        record('correct')
        assert other('state',**target)['pathVersion']!=current['pathVersion']
        other('select',409,**target,subject='',**{k:current[k] for k in ('revision','accessRevision','pathVersion')})
        teaching('recommend',409,**pending)
        teaching('compare',409,**previous)
        compare()
        print('Separate teaching reports and grades across two restored subjects verified')
        teaching('method-choice',409,**old,excluded=True)
        revised,_=evidence()
        assert revised['method']=='example' and revised['report']=='not_helped'
        assert revised['checks']==0 and 'progress' not in revised
        assert teaching("review",**outcome)["handled"]
        assert not recommend()["available"]
        live = teaching('changes')
        # The correction and undo above are new, intentional journal entries.
        corrected_history=teaching("inspect")["history"]
        assert corrected_history==other("inspect")["history"] and corrected_history!=history
        previous = compare()
        set_access(False)
        assert teaching('changes') != live
        assert other('state',**target)['enabled'] is False
        for doc in originals:
            current=memory(device,doc)
            assert current['content']=='# Corrected locally\\n'
            forgotten=memory(device,doc,dict(current,content=''))
            memory(request,doc,current,409)
            assert forgotten==memory(request,doc) and forgotten['content']==''
        assert corrected_history==teaching("inspect")["history"]
        teaching('compare',409,**previous)
        assert teaching('window',**scope,methods=True)=={'available':False}
        print('Method exclusion, restore, correction, old decision rejection and opt-out passed')

    return after_restart
