"""Exercise native media and search while rapid Settings changes commit.

Only the test image's loopback and temporary catalog are used. No live providers.
"""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent.parent


def isolated():
    from provider_test_image import runtime

    image, mounts = runtime()
    subprocess.run([
        "docker", "run", "--rm", "--label", "com.docker.compose.project=camus-provider-fixture",
        "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m,mode=1777",
        "--tmpfs", "/app/data:rw,noexec,nosuid,size=64m,mode=1777",
        *mounts,
        "--mount", f"type=bind,source={ROOT / 'deploy/tests'},target=/tests,readonly",
        "-e", "CAMUS_TEST_MEDIA=ephemeral",
        "--entrypoint", "python", image, "-B", "/tests/check_media_switch.py", "--inside",
    ], check=True, timeout=100)


async def exercise():
    import asyncio
    from collections import Counter
    from contextlib import ExitStack
    import hashlib
    from http.server import ThreadingHTTPServer
    import json
    from threading import Event, Lock, Thread

    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    if os.environ.get("CAMUS_TEST_PROVIDERS") == "1":
        import camus_providers  # Load the same adapters as the optional API.
    from catalog_writes import install_catalog_writes, settings
    from deeptutor.services.imagegen import generate_image
    from deeptutor.services.search import web_search
    from deeptutor.services.setup.init import init_user_directories
    from deeptutor.services.videogen import generate_video
    from deeptutor.services.voice import synthesize_speech, transcribe_audio
    from model_fixture import Handler, audio_sample

    init_user_directories()
    app = FastAPI()

    async def fixture_admin():
        pass

    install_catalog_writes(app, fixture_admin, lambda: True)
    services = {"tts": "tts-1", "stt": "whisper-1", "imagegen": "gpt-image-1",
                "videogen": "doubao-seedance-test", "search": None}
    paths = {"/v1/audio/speech": "tts", "/v1/audio/transcriptions": "stt",
             "/v1/images/generations": "imagegen", "/v1/contents/generations/tasks": "videogen"}
    calls = Counter()
    release, all_started = Event(), Event()
    lock = Lock()

    class Endpoint(Handler):
        def record(self, name):
            slot = self.server.slot
            with lock:
                calls[slot, name] += 1
                if all(calls["first", key] for key in services):
                    all_started.set()
            if slot == "first" and not release.wait(25):
                raise TimeoutError("Settings switch did not finish")

        def do_POST(self):
            if self.headers.get("Authorization") != "Bearer synthetic-" + self.server.slot:
                return self.send({"error": "Wrong credential"}, 401)
            self.record(paths[self.path])
            self.headers.replace_header("Authorization", "Bearer synthetic-fixture-key")
            super().do_POST()

        def do_GET(self):
            if self.path.startswith("/search?"):
                self.record("search")
            elif self.path.endswith("/local-render"):
                if self.headers.get("Authorization") != "Bearer synthetic-" + self.server.slot:
                    return self.send({"error": "Wrong polling credential"}, 401)
                self.record("poll")
                self.headers.replace_header("Authorization", "Bearer synthetic-fixture-key")
            elif self.path == "/result.mp4":
                self.record("download")
            else:
                raise AssertionError(self.path)
            super().do_GET()

        def send(self, value, *args, **kwargs):
            if isinstance(value, dict) and value.get("status") == "succeeded":
                value["content"]["video_url"] = self.server.origin + "/result.mp4"
            super().send(value, *args, **kwargs)

    def launch():
        return asyncio.gather(
            synthesize_speech("Saffron beacon", response_format="wav", math_speak=False),
            transcribe_audio(audio_sample(), filename="sample.wav", content_type="audio/wav"),
            generate_image("Saffron beacon"), generate_video("Saffron beacon"),
            asyncio.to_thread(web_search, "optics"),
        )

    async def verify(pending):
        speech, text, images, video, results = await asyncio.wait_for(pending, 35)
        assert speech[0][:4] == b"RIFF" and text == "Saffron beacon"
        assert images[0][0][1:4] == b"PNG" and video[0] == b"camus-test-video-result"
        assert "https://example.test/optics" in json.dumps(results["citations"])

    service = settings.get_model_catalog_service()
    catalog = service.load()
    with ExitStack() as stack:
        for slot in ("first", "second"):
            server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Endpoint))
            server.slot = slot
            server.origin = f"http://127.0.0.1:{server.server_port}"
            Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            for name, model in services.items():
                bucket = catalog["services"][name]
                identifier = slot + "-" + name
                profile = {"id": identifier, "name": identifier, "base_url": server.origin}
                if name == "search":
                    profile["provider"] = "searxng"
                else:
                    profile.update(binding="volcengine" if name == "videogen" else "openai",
                                   api_key="synthetic-" + slot, base_url=server.origin + "/v1",
                                   models=[{"id": identifier, "name": model, "model": model}])
                if slot == "first":
                    bucket.update(profiles=[], active_profile_id=identifier)
                    if model:
                        bucket["active_model_id"] = identifier
                bucket["profiles"].append(profile)
        service.apply(catalog)
        held = launch()
        try:
            if not await asyncio.to_thread(all_started.wait, 12):
                release.set()
                await verify(held)
                raise AssertionError(dict(calls))
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                for name, model in services.items():
                    view = (await client.get("/api/settings/camus/review")).json()["catalog"]
                    encoded = json.dumps(view, sort_keys=True, separators=(",", ":")).encode()
                    identifier = "second-" + name
                    edit = {"kind": "default", "service": name, "profile_id": identifier}
                    if model:
                        edit["model_id"] = identifier
                    result = await client.post("/api/settings/camus/apply/registry", json=edit,
                                               headers={"If-Match": '"' + hashlib.sha256(encoded).hexdigest() + '"'})
                    assert result.status_code == 200, (name, result.status_code)
                    assert service.load()["services"][name]["active_profile_id"] == identifier
                assert not held.done()
        finally:
            release.set()
        await verify(held)
        await verify(launch())
        assert calls == Counter((slot, name) for slot in ("first", "second")
                                for name in (*services, "poll", "download")), dict(calls)
        print("PASS five active operations completed on the original provider, including video polling and download")
        print("PASS next speech, transcription, image, video and cited search used the new provider exactly once")


if __name__ == "__main__":
    if sys.argv[1:] != ["--inside"]:
        isolated()
    else:
        import asyncio
        if os.environ.get("CAMUS_TEST_MEDIA") != "ephemeral" or ROOT != Path("/"):
            raise SystemExit("Use the disposable runner")
        asyncio.run(exercise())
