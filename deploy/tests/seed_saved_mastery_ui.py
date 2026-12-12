"""Saved native Mastery path/session in the disposable UI stack; no teaching."""
import asyncio,json,os
from deeptutor.learning.models import KnowledgePoint,LearningModule,TopicMetadata
from deeptutor.learning.storage import LearningStore
from deeptutor.learning.service import LearningService
from deeptutor.services.session import get_session_store
assert os.environ.get('CAMUS_SAVED_MASTERY_FIXTURE')=='isolated-native-ui'
pid='topic_22222222222222222222222222222222';sid='camus-saved-mastery-ui'
store=LearningStore();assert not store.exists(pid)
modules=[]
for i,(title,points) in enumerate([('Claims and reasons',['Identify a claim','Connect reasons to claims']),('Testing an explanation',['Compare supporting evidence','Recognize an alternative explanation'])]):
 mid=pid+'_m'+str(i)
 modules.append(LearningModule(id=mid,name=title,order=i,objective='Explain how each conclusion is supported.',knowledge_points=[KnowledgePoint(id=mid+'_kp'+str(j),module_id=mid,name=name,type='concept') for j,name in enumerate(points)]))
LearningService(store).create_topic(pid,name='Reasoning with evidence',modules=modules,metadata=TopicMetadata(path_id=pid,goal='Evaluate an explanation using its reasons and evidence.'),sources=[])
async def seed():
 sessions=get_session_store();assert await sessions.get_session(sid) is None
 await sessions.create_session(title='A saved study conversation',session_id=sid)
 await sessions.update_session_preferences(sid,{'workspace_mode':'mastery_path','capability':'mastery_path','mastery_path_id':pid,'mastery_session_mode':'study'})
 store.bind_session(pid,sid)
asyncio.run(seed())
print(json.dumps({'pathId':pid,'sessionId':sid,'nativeStorage':True,'modules':2,'objectives':4,'teachingOrAssessmentPerformed':False,'modelCalls':False}))
