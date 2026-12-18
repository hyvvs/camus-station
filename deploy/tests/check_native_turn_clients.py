"""Run against the pinned native API with no network or persistent data."""
import asyncio
import hashlib
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch


def source_hashes(root):
    return [hashlib.sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for name in ("runtime/agentic/client.py", "agents/loop/pipeline.py")]


async def exercise():
    from deeptutor.runtime.agentic import client as pool

    class Fake:
        closed = 0

        async def close(self):
            self.closed += 1

    def build(model="one"):
        return pool.build_openai_client(pool.LLMClientConfig(
            binding="openai", model=model, api_key="fixture", base_url="https://example.test/v1"
        ))

    # Two turns share the old client. One is cancelled, the other still needs
    # a second model round. Fresh turns must never reuse the retired client.
    ready = asyncio.Event()

    async def cancel_me():
        with pool.acquire_turn_client(build) as client:
            assert client is original
            ready.set()
            await asyncio.Event().wait()

    with (
        patch.object(pool, "_build_openai_client", side_effect=lambda *a, **k: Fake()),
        patch("deeptutor.services.llm.metrics.instrument_client", side_effect=lambda client, **k: client),
        patch.object(pool, "load_system_settings", return_value={"disable_ssl_verify": False}),
    ):
        with pool.acquire_turn_client(build) as original:
            pending = asyncio.create_task(cancel_me())
            await ready.wait()
            pool.reset_agentic_client_pool()
            await asyncio.sleep(0)
            assert pool.agentic_client_pool_size() == 0
            fresh = build()
            assert fresh is not original
            pending.cancel()
            result, = await asyncio.gather(pending, return_exceptions=True)
            assert isinstance(result, asyncio.CancelledError)
            assert original.closed == fresh.closed == 0
        await asyncio.sleep(0)
        assert original.closed == 1 and fresh.closed == 0

        # Eviction is independent of settings changes. A failed turn must
        # also release its client, without closing unrelated cached clients.
        try:
            with pool.acquire_turn_client(build) as active:
                assert active is fresh
                for index in range(pool._AGENTIC_CLIENT_POOL_MAXSIZE):
                    newest = build(f"model-{index}")
                await asyncio.sleep(0)
                assert active.closed == 0
                raise ValueError("synthetic turn failure")
        except ValueError as exc:
            assert str(exc) == "synthetic turn failure"
        await asyncio.sleep(0)
        assert fresh.closed == 1 and newest.closed == 0
        with pool.acquire_turn_client(lambda: build("shutdown")) as last:
            await pool.close_agentic_client_pool()
            assert newest.closed == 1 and last.closed == 0
        await asyncio.sleep(0)
        assert last.closed == 1
        assert not pool._turn_users and not pool._retired_clients
    print("PASS concurrent turns, cancellation, reset, eviction, error and shutdown release")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        import deeptutor
        assert source_hashes(Path(deeptutor.__file__).parent) == sys.argv[2:], "Wrong Chat runtime"
        asyncio.run(exercise())
    else:
        root = Path(__file__).resolve().parents[2]
        sys.path.insert(0, str(root / "deploy"))
        from native_rollout import API_IMAGE

        subprocess.run([
            "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
            "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m",
            "--tmpfs", "/app/data:rw,noexec,nosuid,size=32m,mode=1777",
            "-i", "--entrypoint", "python", API_IMAGE, "-B", "-", "--inside",
            *source_hashes(root / "upstream/deeptutor/deeptutor"),
        ], input=Path(__file__).read_bytes(), check=True, timeout=60)
