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
if phase=='seed':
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
service.record_learner_profile(path,fields={},session_id='fixture-'+phase,turn_id='report-'+phase,
    expected_revision=saved.version,learner_message=quote,teaching_updates=[
       dict(kind='observation',key='fixture',op='upsert',basis='learner_report',
            knowledge_point_id='method-demo',text='Private synthetic feedback',evidence=quote,
            outcome='helped' if positive else 'not_helped',strategy='analogy' if positive else 'example')])
if positive:
    with store.transaction(path) as tx:
        for i in range(3):
            service._apply_grade(tx.progress,question_id='test-'+str(i),knowledge_point_id='method-demo',
                module_id='module',user_answer='B' if i==2 else 'A',expected_answer='A',
                question_type='single_choice',assistance_used=i==1,session_id='graded-'+str(i),
                verdict={'result':'incorrect' if i==2 else 'correct'})
        tx.touch()
else:
    current=store.load(path)
    assert original.quiz_attempts==current.quiz_attempts
    assert original.learning_evidence==current.learning_evidence
"""


def prepare_review(project, request, compose):
    if not re.fullmatch('camus-runtime-smoke-[0-9a-f]{10}', project):
        raise ValueError('Use the disposable runtime check')

    def post(path, payload, expected=200):
        status, body = request('GET','/gateway/auth/csrf')
        assert status == 200
        headers = {'X-CSRF-Token':json.loads(body)['csrfToken']}
        status, body = request('POST', path, json.dumps(payload).encode(),headers)
        assert status == expected, (path,status,expected)
        return json.loads(body)

    def teaching(action, expected=200, **values):
        return post('/gateway/study-context/teaching/'+action,values,expected)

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
    row,choice=evidence()
    assert row['method']=='analogy' and row['report']=='helped'
    assert (row['checks'],row['independent'],row['misses'],row['latest'])==(3,1,1,'miss')
    assert teaching('method-choice',**choice,excluded=True)['changed']
    print('Native method feedback and later checks verified before restart')

    def after_restart():
        assert post('/gateway/workspace/open',{})['authenticated']
        hidden,restore=evidence()
        assert hidden['excluded'] and set(hidden)=={'token','excluded'}
        assert teaching('method-choice',**restore,excluded=False)['changed']
        restored,old=evidence()
        assert restored['checks']==3 and restored['latest']=='miss'
        record('correct')
        teaching('method-choice',409,**old,excluded=True)
        revised,_=evidence()
        assert revised['method']=='example' and revised['report']=='not_helped'
        assert revised['checks']==0
        set_access(False)
        assert teaching('window',**scope,methods=True)=={'available':False}
        print('Method exclusion, restore, correction, old decision rejection and opt-out passed')

    return after_restart
