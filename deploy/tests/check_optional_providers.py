"""Exercise optional SDK adapters in disposable, offline test environments.

Provide the private cache described in SETTINGS-ROUTING-02. Only named,
hash-verified files are mounted. Never use these partial SDK test overlays
as application dependencies.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from report_provider_requirements import groups_for
from check_native_rag_pipeline import IMAGE


CASES = {
    "matrix": ["tests/services/partners/test_matrix_delivery_retry.py"],
    "light": ["tests/services/rag/test_lightrag*.py"],
    "graph": [
        "tests/services/rag/test_graphrag_completion_adapter.py",
        "tests/services/rag/test_graphrag_pipeline.py",
        "tests/services/rag/test_graphrag_pandas_compat.py",
    ],
}
TOKENIZER = "fb374d419588a4632f3f557e76b4b70aebbca790"
TOKENIZER_SHA256 = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"

CHECK = r'''
import glob
import hashlib
import os
from pathlib import Path
import subprocess
import sys

# Record the unmodified interpreter view before exposing the profile. A
# second, independent interpreter must still see it after the adapter tests.
inventory = """
import importlib.metadata as md, json
print(json.dumps(sorted((d.name, d.version, str(d.locate_file(''))) for d in md.distributions())))
"""
clean_env = os.environ.copy()
def original_packages():
    return subprocess.check_output([sys.executable, "-B", "-c", inventory], env=clean_env)

baseline = original_packages()
wheels = []
for name, digest in hashes.items():
    path = Path("/inputs") / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    if name.endswith(".whl"):
        wheels.append(str(path))
subprocess.run([
    sys.executable, "-B", "-m", "pip", "install", "--no-index", "--only-binary=:all:",
    "--no-deps", "--no-cache-dir", "--no-compile", "--disable-pip-version-check",
    "--target", "/sdk/deps", *wheels,
], check=True, stdout=subprocess.DEVNULL, env={**os.environ, "TMPDIR": "/sdk"})
sys.path.insert(0, "/sdk/deps")
# Upstream also checks imports in a fresh Python process.
os.environ["PYTHONPATH"] = os.pathsep.join(["/sdk/deps", "/native-tests", os.environ.get("PYTHONPATH", "")])
# Prove the conflicting packages actually resolve to this profile's wheels.
# Merely mounting a wheel does not establish which client is exercised.
probe = """
from importlib import import_module, metadata
from pathlib import Path
import sys
for wheel in sys.argv[1:]:
    name, version = Path(wheel).name.split("-")[:2]
    dist = metadata.distribution(name)
    assert dist.version == version and Path(dist.locate_file("")).resolve() == Path("/sdk/deps"), name
for name in %r:
    assert Path(import_module(name).__file__).resolve().is_relative_to("/sdk/deps"), name
""" % {"matrix": ["Crypto", "aiofiles"], "light": ["tenacity"], "graph": ["aiofiles", "pyarrow"]}[profile]
subprocess.run([sys.executable, "-B", "-c", probe, *wheels], check=True)

if complete:
    subprocess.run([sys.executable, "-B", "-m", "pip", "check"], check=True)
    if profile == "graph":
        operation = """
from pathlib import Path
import tempfile
import graphrag.api
import graphrag_llm
import graspologic_native
import spacy
from graphrag_vectors.lancedb import LanceDBVectorStore
from graphrag_vectors.vector_store import VectorStoreDocument

with tempfile.TemporaryDirectory() as directory:
    def connect():
        store = LanceDBVectorStore(db_uri=directory, index_name="excerpts", vector_size=3)
        store.connect()
        return store
    store = connect()
    store.create_index()
    store.load_documents([
        VectorStoreDocument("p3", [1., 0., 0.]),
        VectorStoreDocument("p750", [0., 1., 0.]),
        VectorStoreDocument("p1498", [0., 0., 1.]),
    ])
    reopened = connect()
    assert reopened.count() == 3
    for i, key in enumerate(("p3", "p750", "p1498")):
        result = reopened.similarity_search_by_vector([float(i == j) for j in range(3)], k=1)
        assert len(result) == 1 and result[0].document.id == key
    reopened.remove(["p750"])
    assert connect().count() == 2
    print("PASS GraphRAG native LanceDB save, reopen, three ranked queries and removal")
"""
        subprocess.run([sys.executable, "-B", "-c", operation], check=True)

from deeptutor.services.setup.init import init_user_directories
init_user_directories()
import pytest


class RequireExecution:
    def pytest_sessionfinish(self, session, exitstatus):
        reporter = session.config.pluginmanager.getplugin("terminalreporter")
        if reporter.stats.get("skipped") or not reporter.stats.get("passed"):
            session.exitstatus = 1


files = []
for pattern in patterns:
    matches = sorted(glob.glob(pattern))
    assert matches, pattern
    files.extend(matches)
status = pytest.main(["-q", "-rs", "-p", "no:cacheprovider", *files], plugins=[RequireExecution()])
assert original_packages() == baseline, "Original interpreter package set changed"
print("PASS", profile, "profile resolution and unchanged base interpreter")
sys.exit(status)
'''


def run(cache, groups, profile, complete=False):
    files = {}
    for group in groups_for(profile, complete):
        for name, (digest, _) in groups[group].items():
            if Path(name).name != name or not name.endswith(".whl"):
                raise ValueError("Unexpected provider wheel name")
            files[name] = (cache / group / name, digest)
    if profile == "light":
        files[TOKENIZER] = (cache / "encodings" / TOKENIZER, TOKENIZER_SHA256)
    mounts = []
    hashes = {}
    for name, (path, digest) in files.items():
        path = path.resolve(strict=True)
        if not path.is_relative_to(cache) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unverified test file {name}")
        hashes[name] = digest
        mounts.extend(["--mount", f"type=bind,source={path},target=/inputs/{name},readonly"])
    print(f"Testing {profile} with {len(files)} verified inputs", flush=True)
    config = f"complete = {complete!r}\nprofile = {profile!r}\nhashes = {hashes!r}\npatterns = {CASES[profile]!r}\n"
    subprocess.run([
        "docker", "run", "--rm", "--label", "com.docker.compose.project=camus-provider-fixture",
        "--pull=never", "--read-only", "--network=none",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=448m",
        "--tmpfs", "/sdk:rw,exec,nosuid,nodev,size=768m,mode=1777",
        "--tmpfs", "/native-tests/data:rw,noexec,nosuid,size=128m,mode=1777",
        "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PIP_NO_INDEX=1",
        "-e", "LITELLM_LOCAL_MODEL_COST_MAP=True", "-e", "RAYON_NUM_THREADS=2",
        "-e", "HF_HUB_OFFLINE=1", "-e", "TIKTOKEN_CACHE_DIR=/inputs",
        *mounts, "-i", "--entrypoint", "python", IMAGE, "-B", "-",
    ], input=(config + CHECK).encode(), timeout=180, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--complete", action="store_true", help="Test each full isolated worker including GraphRAG storage")
    parser.add_argument("--profile", choices=CASES, help="Run one worker only")
    args = parser.parse_args()
    lock = Path(__file__).with_name("optional-provider-wheels.json")
    groups = json.loads(lock.read_text(encoding="utf-8"))
    for profile in ([args.profile] if args.profile else CASES):
        run(args.cache.resolve(strict=True), groups, profile, args.complete)
