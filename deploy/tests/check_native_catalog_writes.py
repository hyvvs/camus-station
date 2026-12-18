"""Native compare-and-save tests. Disposable Chat data, no network or user credentials."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deploy"))
from native_rollout import API_IMAGE

CHECK = r"""
import ast
import asyncio
import hashlib
import inspect
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from catalog_writes import install_catalog_writes, reviewed_catalog, settings
from deeptutor.api.routers import partners

for handler in (settings.apply_catalog_service, settings.apply_registry_edit, settings.apply_provider_edit):
    assert not any(isinstance(n, (ast.Await, ast.AsyncFor, ast.AsyncWith))
                   for n in ast.walk(ast.parse(inspect.getsource(handler)))), "Recheck the lock before allowing yields"

service = settings.get_model_catalog_service()
enabled = True
allowed = True

async def admin():
    if not allowed:
        raise HTTPException(403)

app = FastAPI()
install_catalog_writes(app, admin, lambda: enabled)

def review():
    public = reviewed_catalog(service.load())
    payload = json.dumps(public, sort_keys=True, separators=(",", ":")).encode()
    return {"If-Match": '"' + hashlib.sha256(payload).hexdigest() + '"'}

async def run():
    global enabled, allowed
    base = "/api/settings/camus/apply/"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://tutor") as client:
        before = service.load()
        headers = review()
        profile = {"id":"test-source", "name":"Source", "binding":"openai",
                   "api_key":"synthetic-only","base_url":"https://example.invalid/v1",
                   "models":[{"id":"one","model":"test-model"}]}
        body = {"service":"llm","profile":profile,"activate":True,"active_model_id":"one"}
        managed = {"X-Camus-Managed": hashlib.sha256(b"synthetic-only").hexdigest()}
        async def submit(action, data, expected, token=headers):
            extra = managed if action == "service" else {}
            response = await client.post(base + action, json=data, headers={**token, **extra})
            assert response.status_code == expected, (action, response.status_code, expected)
            assert "synthetic-only" not in response.text

        url = "/api/settings/camus/review"
        enabled = False
        assert (await client.get(url)).status_code == 404
        await submit("provider",body,404)
        enabled, allowed = True, False
        assert (await client.get(url)).status_code == 403
        await submit("provider",body,403)
        allowed = True
        assert service.load() == before
        # The same catalog lock must cover each handler's actual persistence.
        save = service.apply
        def save_locked(data):
            def try_other_thread():
                if service._lock.acquire(blocking=False):
                    service._lock.release()
                    return True
                return False
            with ThreadPoolExecutor(max_workers=1) as pool:
                assert not pool.submit(try_other_thread).result()
            return save(data)
        with patch.object(service,"apply",side_effect=save_locked):
            await submit("provider",body,200)
            updated = service.load()
            assert updated["services"]["llm"]["active_profile_id"] == "test-source"
            current = review()
            registry = {"kind":"default","service":"llm","profile_id":"test-source","model_id":"one"}
            clear = {"service":"llm","config":before["services"]["llm"]}
            for action, data in [("registry",registry), ("provider",body), ("service",clear)]:
                await submit(action,data,412)
                assert service.load() == updated
            original = await client.get(url, headers=managed)
            assert original.status_code == 200 and "synthetic-only" not in original.text
            assert original.json()["catalog"] == reviewed_catalog(updated)
            rotated = deepcopy(body)
            rotated["profile"]["api_key"] = "synthetic-next"
            await submit("provider",rotated,200,current)
            changed = service.load()
            assert changed != updated
            refreshed = await client.get(url)
            assert refreshed.status_code == 200 and "synthetic-next" not in refreshed.text
            assert original.json()["catalog"]["_camus_revision"] != refreshed.json()["catalog"]["_camus_revision"]
            assert (await client.get(url, headers=managed)).status_code == 412
            await submit("service",clear,412,review())
            assert settings.redact_catalog_secrets(changed) == settings.redact_catalog_secrets(updated)
            for action, data in [("registry",registry), ("provider",body), ("service",clear)]:
                await submit(action,data,412,current)
                assert service.load() == changed
            await submit("provider",body,200,review())
            assert service.load() == updated
            await submit("registry",registry,200,current)
            for field in ("llm_selection","backup_llm_selection"):
                with patch.object(partners,"visible_partners",return_value=[{field:{"profile_id":"test-source"}}]):
                    await submit("service",clear,412,review())
            draft = deepcopy(updated)
            draft["services"]["llm"]["profiles"][0]["name"] = "Unsaved name"
            store = settings.get_settings_draft_service()
            with patch.object(store,"load",return_value={"catalog":draft}):
                await submit("service",clear,412,review())
            assert service.load() == updated
            await submit("service",clear,200,review())
            assert service.load()["services"]["llm"] == before["services"]["llm"]
    print("PASS native admin, lock ownership, stale edits, Partner references, draft and safe restore")

asyncio.run(run())
"""


if __name__ == "__main__":
    subprocess.run([
        "docker", "run", "--rm", "--label", "com.docker.compose.project=camus-provider-fixture",
        "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m,mode=1777",
        "--tmpfs", "/app/data:rw,noexec,nosuid,size=64m,mode=1777",
        "--mount", f"type=bind,source={ROOT / 'services/native-engine'},target=/bridge,readonly",
        "-e", "PYTHONPATH=/bridge:/app", "-i", "--entrypoint", "python", API_IMAGE, "-B", "-",
    ], input=CHECK.encode(), check=True, timeout=70)
