"""Offline build step. Expose each SDK only to its own subprocess."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PROBES = {"matrix": "import nio, Crypto, aiofiles, nh3, mistune",
          "light": "import lightrag, tenacity",
          "graph": "import graphrag.api, graphrag_llm, lancedb, pyarrow, spacy"}


def install(folder):
    target = ROOT / folder.name
    wheels = []
    hashes = json.loads((folder / "manifest.json").read_bytes())
    for name, digest in hashes.items():
        path = folder / name
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("Invalid worker input")
        if name.endswith(".whl"):
            wheels.append(str(path))
    env = dict(os.environ, HOME="/tmp", PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1",
               PYTHONDONTWRITEBYTECODE="1", LITELLM_LOCAL_MODEL_COST_MAP="True",
               HF_HUB_OFFLINE="1", PYTHONNOUSERSITE="1")
    subprocess.run([sys.executable, "-B", "-m", "pip", "install", "--no-cache-dir",
                    "--no-compile", "--no-deps", "--no-index", "--only-binary=:all:",
                    "--disable-pip-version-check", "--target", str(target), *wheels],
                   env=env, stdout=subprocess.DEVNULL, check=True)
    for name in hashes:
        if not name.endswith(".whl"):
            shutil.copyfile(folder / name, target / name)
    env.update(PYTHONPATH=str(target), TIKTOKEN_CACHE_DIR=str(target))
    subprocess.run([sys.executable, "-B", "-m", "pip", "check"], env=env, check=True)
    check = """
from importlib import metadata
from pathlib import Path
import sys
for path in sys.argv[2:]:
    name, version, *_ = Path(path).name.split("-")
    dist = metadata.distribution(name)
    if dist.version != version or Path(dist.locate_file("")).resolve() != Path(sys.argv[1]):
        raise RuntimeError("Incorrect worker dependency " + name)
"""
    subprocess.run([sys.executable, "-B", "-c", check + PROBES[folder.name], str(target), *wheels],
                   check=True, env=env)
    shutil.copyfile(folder / "manifest.json", target / "camus-profile.json")


if __name__ == "__main__":
    for name in PROBES:
        folder = Path("/inputs") / name
        if folder.is_dir():
            install(folder)
