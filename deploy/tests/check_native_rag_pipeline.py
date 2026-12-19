"""Exercise the original opt-in retrieval pipeline using an offline provider.

The engine only sees loopback and disposable storage. No account or real
knowledge base is used. This verifies adapter execution, not model quality.
"""
from pathlib import Path
import subprocess

IMAGE = "sha256:a6ca471c6e11ec6a1e0320b9c64d3d4f1105a92a70a67ec7442243fbce34d242"

CHECK = r"""
from threading import Thread
from http.server import ThreadingHTTPServer
import os,sys,pytest
sys.path.insert(0,"/fixture")
from model_fixture import Handler
from deeptutor.services.setup.init import init_user_directories
from deeptutor.services.config import get_model_catalog_service

class Counted(Handler):
    embeddings = 0

    def do_POST(self):
        if self.path == "/v1/embeddings":
            Counted.embeddings += 1
        return super().do_POST()

init_user_directories()
with ThreadingHTTPServer(("127.0.0.1", 0), Counted) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_port}/v1"
        service = get_model_catalog_service()
        catalog = service.load()
        for kind, model, url in (("llm", "study-model", base),
                                 ("embedding", "notes-embedding", base + "/embeddings")):
            item = {"id": model, "name": model, "model": model}
            if kind == "embedding":
                item["dimension"] = 32
            profile = {"id": "test-" + kind, "name": "Offline " + kind,
                       "binding": "openai", "base_url": url, "api_key": "synthetic-fixture-key",
                       "models": [item]}
            bucket = catalog["services"][kind]
            bucket["profiles"].append(profile)
            bucket.update(active_profile_id=profile["id"], active_model_id=model)
        service.save(catalog)
        os.environ["RAG_INTEGRATION_TESTS"] = "1"
        result = pytest.main(["-p", "no:cacheprovider", "-q", "-rs", "--pipeline", "llamaindex",
                              "tests/services/rag/test_pipeline_integration.py"])
        if result:
            raise SystemExit(result)
        assert Counted.embeddings >= 2, "Indexing and search must invoke the fixture"
        print("PASS native LlamaIndex pipeline with local embedding requests", Counted.embeddings)
    finally:
        server.shutdown()
"""


def main():
    fixture = Path(__file__).with_name("model_fixture.py").resolve()
    subprocess.run([
        "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",
        "--tmpfs", "/native-tests/data:rw,noexec,nosuid,size=128m,mode=1777",
        "--mount", f"type=bind,source={fixture},target=/fixture/model_fixture.py,readonly",
        "-e", "HOME=/tmp", "-e", "PIP_NO_INDEX=1", "-e", "PYTHONDONTWRITEBYTECODE=1",
        "-i", "--entrypoint", "python", IMAGE, "-B", "-",
    ], input=CHECK.encode(), timeout=100, check=True)


if __name__ == "__main__":
    main()
