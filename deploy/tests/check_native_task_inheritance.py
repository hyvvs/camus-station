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
print(json.dumps({'nativeTaskSourceHash':hashlib.sha256(Path(tasks.__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),'originalInheritedScopeIsNoOp':True,'perTaskReferenceStillConfigured':True,'catalogUnchanged':True,'modelRequestsMade':False}))
'''
r=subprocess.run(['docker','run','--rm','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true','--tmpfs','/tmp:rw,noexec,nosuid,size=32m','--tmpfs','/app/data:rw,noexec,nosuid,size=32m,mode=1777','--entrypoint','python',API_IMAGE,'-B','-c',code],capture_output=True,timeout=60)
if r.returncode:raise RuntimeError('Isolated original task contract failed: '+r.stderr.decode(errors='replace')[-1800:])
proof=json.loads(r.stdout.decode().strip().splitlines()[-1]);expected=hashlib.sha256((ROOT/'upstream/deeptutor/deeptutor/services/model_selection/tasks.py').read_bytes().replace(b'\r\n',b'\n')).hexdigest();assert proof.pop('nativeTaskSourceHash')==expected
print('PASS unchanged pinned native task implementation: inherited scope remains a no-op, per-task reference works, catalog retained; no network/model/owner data')
