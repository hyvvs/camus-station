"""Native progress projection: scoped, read-only, non-migrating and protected."""
import contextvars
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from fastapi import APIRouter,FastAPI,Header,HTTPException
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"native-engine"))
from progress_route import PATH,read_records,install_progress_route

def seed(root,id):
    root.mkdir(parents=True)
    with closing(sqlite3.connect(root/"mastery.sqlite3")) as c:
        c.execute("CREATE TABLE reading_progress(material_id TEXT,latest_locator INTEGER,latest_percentage REAL,furthest_locator INTEGER,furthest_percentage REAL,updated_at REAL)")
        c.execute("CREATE TABLE reading_activities(activity_id TEXT,material_id TEXT,extension_id TEXT,action TEXT,locator INTEGER,result_type TEXT,created_at REAL)")
        c.execute("INSERT INTO reading_progress VALUES(?,2,.4,3,.6,100)",(id,))
        c.execute("INSERT INTO reading_activities VALUES('activity',?,'tutor','explain',2,'card',101)",(id,))
        c.commit()
class ProgressTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
    def test_empty_store_does_not_create_any_files(self):
        missing=self.root/"missing"
        self.assertEqual(read_records(missing),{"progress":[],"activities":[]});self.assertFalse(missing.exists())
    def test_reads_v1_and_v2_without_rewriting_or_migrating(self):
        for name in ("v1","v2"):
            root=self.root/name;store=root if name=="v1" else root/"mastery";seed(store,name)
            before=(store/"mastery.sqlite3").read_bytes();value=read_records(root)
            self.assertEqual(value["progress"][0]["material_id"],name);self.assertEqual(value["progress"][0]["furthest_percentage"],.6)
            self.assertEqual(value["activities"][0]["material_id"],name);self.assertEqual(before,(store/"mastery.sqlite3").read_bytes())
            self.assertFalse((root/"archive").exists())
    def test_legacy_and_in_progress_migration_refuse_without_modification(self):
        (self.root/"old.json").write_text("{}")
        with self.assertRaises(ValueError):read_records(self.root)
        self.assertEqual((self.root/"old.json").read_text(),"{}");(self.root/"old.json").unlink()
        (self.root/".v1-migration-in-progress").mkdir()
        with self.assertRaises(ValueError):read_records(self.root)
    def test_auth_scopes_each_request_and_ignores_caller_owner_selection(self):
        seed(self.root/"a/mastery","algebra-a");seed(self.root/"b/mastery","algebra-b")
        current=contextvars.ContextVar("synthetic-progress-root")
        async def auth(authorization:str=Header(default="")):
            if authorization not in {"Bearer a","Bearer b"}:raise HTTPException(401,"Sign in required")
            current.set(self.root/authorization[-1])
        app=FastAPI();install_progress_route(app,current.get,auth,lambda value:value)
        with patch.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":"1"}),TestClient(app) as client:
            self.assertEqual(client.get(PATH).status_code,401)
            for owner in ("a","b"):
                response=client.get(PATH+"?owner=another",headers={"Authorization":"Bearer "+owner})
                self.assertEqual(response.status_code,200);self.assertEqual(response.json()["progress"][0]["material_id"],"algebra-"+owner)
                self.assertEqual(response.headers["cache-control"],"no-store")
        with patch.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":"0"}),TestClient(app) as client:
            self.assertEqual(client.get(PATH,headers={"Authorization":"Bearer a"}).status_code,404)
    def test_native_handler_is_never_overridden(self):
        app=FastAPI()
        @app.get(PATH)
        def original():return {"native":True}
        install_progress_route(app,lambda:self.root,lambda:None,lambda v:v)
        with TestClient(app) as client:self.assertEqual(client.get(PATH).json(),{"native":True})
    def test_native_included_router_is_never_duplicated(self):
        router=APIRouter()
        @router.get("/reading/records")
        def original():return {"native":True}
        app=FastAPI();app.include_router(router,prefix="/api/mastery-paths")
        before=len(app.routes)
        install_progress_route(app,lambda:self.root,lambda:None,lambda v:v)
        self.assertEqual(len(app.routes),before)
        self.assertEqual(TestClient(app).get(PATH).json(),{"native":True})
    def test_corrupt_store_returns_sanitized_error_without_changing_data(self):
        (self.root/"mastery.sqlite3").write_bytes(b"invalid database")
        app=FastAPI();install_progress_route(app,lambda:self.root,lambda:None,lambda v:v)
        with patch.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":"1"}),TestClient(app) as client:
            response=client.get(PATH);self.assertEqual(response.status_code,503);self.assertNotIn(str(self.root),response.text)
        self.assertEqual((self.root/"mastery.sqlite3").read_bytes(),b"invalid database")

    def test_projection_refuses_an_auth_disabled_runtime(self):
        app=FastAPI();install_progress_route(app,lambda:self.root,lambda:None,lambda v:v,auth_enabled=lambda:False)
        with patch.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":"1"}),TestClient(app) as client:
            self.assertEqual(client.get(PATH).status_code,404)
