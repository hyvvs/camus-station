"""Exercise manual edits inside the private native image with temporary Markdown only."""
import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from deeptutor.services.memory import get_memory_store, memory_path_service_override
from settings_routes import install_memory_editor


async def check(root):
    owner = SimpleNamespace(get_memory_dir=lambda: root / "owner")
    other = SimpleNamespace(get_memory_dir=lambda: root / "other")

    async def require_learning(authorization: str = Header(default="")):
        if authorization != "fixture":
            raise HTTPException(401)

    app = FastAPI()
    install_memory_editor(app, require_learning, lambda: True)
    url = "/api/memory/doc/L3/preferences/checked"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://fixture") as client:
        assert (await client.get(url)).status_code == 401
        client.headers["Authorization"] = "fixture"
        with patch.dict(os.environ, CAMUS_LOCAL_WORKSPACE="0"):
            assert (await client.get(url)).status_code == 404
        assert (await client.get("/api/memory/doc/L2/profile/checked")).status_code == 404
        assert (await client.get("/api/memory/doc/L1/chat/checked")).status_code == 400
        assert (await client.put(url, json={"content": "no revision"})).status_code == 400

        with memory_path_service_override(owner):
            original = (await client.get(url)).json()
            assert original["content"] == ""
            assert not (root/"owner").exists()
            # Simultaneous saves against one revision. Separate drafts must not
            # both succeed. Use the store's own lock to synchronize the start.
            store = get_memory_store()
            async with store._lock_for(store._path("L3", "preferences")):
                pending = [asyncio.create_task(client.put(url, json={
                    **original, "content": "# " + text + "\n"
                })) for text in ("One", "Two")]
                await asyncio.sleep(.05)
                assert not any(job.done() for job in pending)
            responses = await asyncio.gather(*pending)
            assert sorted(r.status_code for r in responses) == [200, 409]
            winner, = [r.json() for r in responses if r.status_code == 200]
            assert winner == (await client.get(url)).json()
            assert winner["content"] == store.read_raw("L3", "preferences")
            assert (await client.put(url, json=winner)).json() == winner
            # Existing native updates keep the same lock and file.
            await store.overwrite_doc("L3", "preferences", "# Corrected\n")
            assert (await client.put(url, json=winner)).status_code == 409
            assert store.read_raw("L3", "preferences") == "# Corrected\n"
            assert (await client.put("/api/memory/doc/L2/chat/checked", json=original)).status_code == 409

        with memory_path_service_override(other):
            assert (await client.put(url, json=original)).status_code == 409
            assert not (root/"other").exists()


if __name__ == "__main__":
    with TemporaryDirectory() as directory, patch.dict(os.environ, CAMUS_LOCAL_WORKSPACE="1"):
        asyncio.run(check(Path(directory)))
    print("PASS native Memory access, simultaneous saves, independent document scopes and stale corrections")
