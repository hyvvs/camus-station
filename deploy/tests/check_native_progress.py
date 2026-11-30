"""Read-only projection contract against the real pinned native SDK; disposable only."""
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[2]
SCRIPT="""from pathlib import Path
import tempfile,hashlib
from progress_route import read_records
from deeptutor.learning.storage import LearningStore
from deeptutor.learning.models import ReadingLearningRecords
with tempfile.TemporaryDirectory() as temp:
 for version in ("v1","v2"):
  parent=Path(temp)/version
  store=LearningStore(parent if version=="v1" else parent/"mastery")
  store.record_reading_position("algebra-"+version,locator=2,percentage=.4)
  store.record_reading_activity("algebra-"+version,extension_id="tutor",action="explain",locator=2,result_type="card")
  expected=store.list_reading_records().model_dump(mode="json")
  before=hashlib.sha256(store.db_path.read_bytes()).hexdigest()
  actual=ReadingLearningRecords.model_validate(read_records(parent)).model_dump(mode="json")
  assert actual==expected
  assert hashlib.sha256(store.db_path.read_bytes()).hexdigest()==before
  assert not (parent/"archive").exists()
 print("PASS read-only projection equals actual native LearningStore records for V1/V2; DB bytes unchanged; no migration")
from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from deeptutor.api.routers.memory import router
from deeptutor.utils.config_manager import ConfigManager
from settings_routes import install_memory_settings
import os
with tempfile.TemporaryDirectory() as temp:
 ConfigManager._instance=None
 config=ConfigManager(Path(temp))
 config.save_config({"unrelated":{"keep":True}})
 app=FastAPI()
 async def guard(authorization:str=Header(default="")):
  if authorization!="test":raise HTTPException(401)
 install_memory_settings(app,router,guard,lambda:True)
 os.environ["CAMUS_LOCAL_WORKSPACE"]="1"
 client=TestClient(app);headers={"Authorization":"test"}
 assert client.get("/api/memory/settings").status_code==401
 before=client.get("/api/memory/settings",headers=headers).json()
 changed={**before,"update":{"l2_budget":31,"l3_budget":12}}
 assert client.put("/api/memory/settings",headers=headers,json=changed).json()==changed
 assert client.get("/api/memory/settings",headers=headers).json()==changed
 assert config.load_config(force_reload=True)["unrelated"]=={"keep":True}
 ConfigManager._instance=None
 assert ConfigManager(Path(temp)).load_config()["memory"]==changed
 assert client.delete("/api/memory/doc/L2/chat",headers=headers).status_code==404
 assert not any(p.name in ("memory","archive","backup") for p in Path(temp).rglob("*"))
 print("PASS original native Memory settings GET/PUT, actual YAML persistence and unrelated configuration retained; no memory migration or optional module enabled")
from deeptutor.api.routers.video_learning import settings_router as video_router
from deeptutor.api.routers.settings import router as settings_router
from settings_routes import install_native_settings, VIDEO_CONTRACTS, PARSING_CONTRACTS
from deeptutor.modules.catalog import module_enabled
async def denied():raise HTTPException(401)
for native,prefix,contracts in ((video_router,"/api/settings/video-learning",VIDEO_CONTRACTS),(settings_router,"/api/settings",PARSING_CONTRACTS)):
 app=FastAPI();install_native_settings(app,native,prefix,contracts,denied,lambda:True)
 client=TestClient(app)
 for method,path in contracts:
  assert client.request(method,prefix+path,json={} if method!="GET" else None).status_code==401
assert not module_enabled("reading") and not module_enabled("parsing") and not module_enabled("memory")
print("PASS all 18 original Video/Parsing configuration/readiness/job routes mount with access denial; no optional module activation or external calls")
"""
def main():
 command=["docker","run","--rm","-i","--network","none","--read-only","--tmpfs","/tmp:rw,size=128m","--cap-drop","ALL","--security-opt","no-new-privileges","--mount","type=bind,src="+str(ROOT/"services/native-engine")+",dst=/bridge,readonly","--env","PYTHONPATH=/bridge:/app","merge-kit-desktop-tutor-api:local","python","-B","-"]
 result=subprocess.run(command,input=SCRIPT,text=True)
 return result.returncode
if __name__=="__main__":sys.exit(main())
