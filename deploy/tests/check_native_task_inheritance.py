"""Verify native task inheritance without changing source or contacting a model."""
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'deploy'))
from native_rollout import API_IMAGE
code=r'''
from copy import deepcopy
from types import SimpleNamespace
import hashlib,json
from pathlib import Path
import deeptutor.services.model_selection.tasks as tasks
catalog={'services':{'llm':{'profiles':[{'id':'chat','models':[{'id':'chat-model','model':'synthetic-model'}]}],'active_profile_id':'chat','active_model_id':'chat-model'},'task':{'mode':'inherit','active_profile_id':'old','profiles':[],'overrides':{'reading_quiz':{'mode':'reference','selection':{'profile_id':'chat','model_id':'chat-model'}}}}}}
before=deepcopy(catalog)
assert tasks.task_service_configured(catalog) is False
assert tasks.task_service_configured(catalog,kind=tasks.TaskKind.READING_QUIZ) is True
original=tasks.get_model_catalog_service
try:
 tasks.get_model_catalog_service=lambda:SimpleNamespace(load=lambda:catalog)
 with tasks.task_llm_scope(tasks.TaskKind.SESSION_TITLE) as config:assert config is None
finally:tasks.get_model_catalog_service=original
assert catalog==before

# Resolve the same provider-specific edit sent by Camus through the original
# registry, then exercise the actual scoped client config of every native task.
from deeptutor.services.settings.registry_edit import merge_registry_edit
from deeptutor.services.llm.config import get_llm_config
chat = catalog['services']['llm']
chat['profiles'][0].update(binding='openai',api_key='chat-only',base_url='https://chat.invalid/v1')
chat['profiles'].append(dict(id='study',binding='openai',base_url='https://study.invalid/v1',
                            api_key='task-only',models=[dict(id='chat-model',model='synthetic-model')]))
catalog['services']['task'].pop('overrides')
baseline = deepcopy(catalog)
for spec in tasks.TASK_KINDS:
    def edit(mode, **extra):
        return merge_registry_edit(catalog,dict(kind='task_choice', task=dict(task_kind=str(spec.kind),mode=mode, **extra)))
    catalog = edit('reference',selection=dict(profile_id='study',model_id='chat-model'))
    tasks.get_model_catalog_service = lambda: SimpleNamespace(load=lambda:catalog)
    try:
        with tasks.task_llm_scope(spec.kind) as config:
            assert config and config.model=='synthetic-model' and config.api_key=='task-only', spec.kind
            assert get_llm_config().api_key=='task-only'
        other=next(t.kind for t in tasks.TASK_KINDS if t.kind!=spec.kind)
        with tasks.task_llm_scope(other) as config:assert config is None
        catalog = edit('global')
        assert catalog==baseline
    finally:
        tasks.get_model_catalog_service=original
assert len(tasks.TASK_KINDS)>=10
print(json.dumps({'nativeTaskSourceHash':hashlib.sha256(Path(tasks.__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),'originalInheritedScopeIsNoOp':True,'perTaskReferenceStillConfigured':True,'catalogUnchanged':True,'modelRequestsMade':False}))
'''
r=subprocess.run(['docker','run','--rm','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true','--tmpfs','/tmp:rw,noexec,nosuid,size=32m','--tmpfs','/app/data:rw,noexec,nosuid,size=32m,mode=1777','--entrypoint','python',API_IMAGE,'-B','-c',code],capture_output=True,timeout=60)
if r.returncode:raise RuntimeError('Isolated original task contract failed: '+r.stderr.decode(errors='replace')[-1800:])
proof=json.loads(r.stdout.decode().strip().splitlines()[-1]);expected=hashlib.sha256((ROOT/'upstream/deeptutor/deeptutor/services/model_selection/tasks.py').read_bytes().replace(b'\r\n',b'\n')).hexdigest();assert proof.pop('nativeTaskSourceHash')==expected
print('PASS unchanged pinned native task implementation: inherited scope remains a no-op, all native task scopes resolve the right provider with duplicate model IDs and restore, catalog retained; no network/model/owner data')
