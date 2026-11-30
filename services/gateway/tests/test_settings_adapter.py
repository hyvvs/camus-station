"""Configuration passthrough preserves handlers, access checks and native precedence."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from fastapi import APIRouter, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "native-engine"))
from settings_routes import install_memory_settings

class SettingsAdapterTests(unittest.TestCase):
    def fixture(self, enabled=True):
        app=FastAPI(); native=APIRouter(); state={"budget":20}
        @native.get("/settings")
        async def get(): return state
        @native.put("/settings")
        async def put(payload:dict): state.update(payload); return state
        @native.delete("/doc")
        async def delete(): raise AssertionError("must not be mounted")
        async def guard(authorization:str=Header(default="")):
            if authorization!="native": raise HTTPException(401)
        install_memory_settings(app,native,guard,lambda:enabled)
        return app,native,guard
    def test_original_get_put_and_validation_with_native_guard(self):
        app,_,_=self.fixture(); client=TestClient(app)
        with patch.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":"1"}):
            self.assertEqual(client.get("/api/memory/settings").status_code,401)
            headers={"Authorization":"native"}
            self.assertEqual(client.put("/api/memory/settings",json={"budget":30},headers=headers).json(),{"budget":30})
            self.assertEqual(client.get("/api/memory/settings",headers=headers).json(),{"budget":30})
            self.assertEqual(client.put("/api/memory/settings",json=[1],headers=headers).status_code,422)
            self.assertEqual(client.delete("/api/memory/doc",headers=headers).status_code,404)
    def test_deployment_and_auth_flags_fail_closed(self):
        for flag,enabled in (("0",True),("1",False)):
            app,_,_=self.fixture(enabled)
            with patch.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":flag}):
                self.assertEqual(TestClient(app).get("/api/memory/settings",headers={"Authorization":"native"}).status_code,404)
    def test_existing_native_handler_wins_and_install_is_idempotent(self):
        app,native,guard=self.fixture()
        before=len(app.routes);install_memory_settings(app,native,guard,lambda:True)
        self.assertEqual(len(app.routes),before)
        original=FastAPI()
        @original.get("/api/memory/settings")
        async def existing():return {"original":True}
        install_memory_settings(original,native,guard,lambda:True)
        self.assertEqual(TestClient(original).get("/api/memory/settings").json(),{"original":True})
    def test_changed_native_contract_fails_startup(self):
        with self.assertRaises(RuntimeError):install_memory_settings(FastAPI(),APIRouter(),lambda:None,lambda:True)
