"""Seed disposable GitHub runners with recognizable desktop state before installing.

Use the actual local app-data layout. These inert files only test installer
preservation. The native WebView probe has its own isolated runtime.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys


def fixture_files():
    marker = secrets.token_hex(16)
    state = {
        "compose.json": json.dumps({"name": "camus-check-" + marker, "services": {}}).encode(),
        "native-auth.json": json.dumps({"fixture": marker}).encode(),
        "runtime.env": b"MERGE_PROXY_PORT='18099'\n",
    }
    receipt = {"version": 1, "installationId": marker, "stage": "ready", "platform": sys.platform,
               "fileSha256": {name: hashlib.sha256(data).hexdigest() for name, data in state.items()}}
    state["installation.json"] = json.dumps(receipt, sort_keys=True).encode()
    return state


@contextmanager
def seeded_runtime(directory):
    if directory.resolve() != directory or directory.exists():
        raise RuntimeError("Installer check requires an unused local runtime path")
    directory.mkdir(parents=True, exist_ok=False)
    created = {}
    try:
        for name, data in fixture_files().items():
            file = directory / name
            with file.open("xb") as stream:
                stream.write(data)
            created[file] = data
        yield
        for file, data in created.items():
            if file.resolve() != file or file.read_bytes() != data:
                raise RuntimeError("Installer changed an existing runtime file")
        print("PASS runtime recipe, environment, native identity and receipt preserved")
    finally:
        # Never recursively remove a runtime folder or unlink changed data.
        for file, data in created.items():
            if file.resolve() == file and file.is_file() and file.read_bytes() == data:
                file.unlink()
        if directory.resolve() == directory and directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


@contextmanager
def hosted_runtime():
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
        yield
        return
    if sys.platform == "win32":
        base = Path(os.environ["LOCALAPPDATA"])
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        raise RuntimeError("Unsupported installer platform")
    with seeded_runtime(base.resolve() / "app.camus.station" / "runtime"):
        yield
