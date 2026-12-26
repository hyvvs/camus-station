"""Install original service wheels offline with the explicitly approved SDK delta."""
from importlib import metadata, util
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

SOURCE = Path("/service-source")
BASE = {"core", "server", "memory", "notebook", "solve", "visualize", "calendar", "parsing", "knowledge", "questions", "mastery", "books", "reading"}
MODULES = ["audio-overview", "co-writer", "partners", "providers", "research", "video-lesson"]


def external_packages():
    return {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in metadata.distributions()
            if not re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower().startswith("deeptutor")}


def install():
    sys.path[:] = [p for p in sys.path if Path(p).resolve() != SOURCE]
    from deeptutor.modules.catalog import installed, manifests, module_statuses, source_checkout
    if source_checkout() or {n for n in manifests() if installed(n)} != BASE:
        raise RuntimeError("Expected the exact thirteen-module document runtime")
    inputs = json.loads((SOURCE / "source-inputs.json").read_text(encoding="utf-8"))
    if inputs["modules"] != MODULES or inputs.get("localPersonalUseOnly") is not True:
        raise RuntimeError("Explicit reviewed personal document profile required")
    for name, digest in {**inputs["files"], **inputs["buildInputs"]}.items():
        if hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Reviewed document input changed: " + name)
        target = Path("/app") / name
        if name.startswith(("deeptutor/", "deeptutor_cli/")) and target.is_file() and (SOURCE / name).read_bytes().replace(b"\r\n", b"\n") != target.read_bytes().replace(b"\r\n", b"\n"):
            raise RuntimeError("Native source differs from frozen runtime: " + name)
    before = external_packages()
    if before.get("httpx") != "0.29.0" or before.get("setuptools") != "80.9.0" or metadata.version("pymupdf") != "1.26.7":
        raise RuntimeError("Frozen external base changed")
    pins = inputs["dependencyWheels"]
    if len(pins) != 32 or pins["httpx"]["version"] != "0.28.1" or pins["python-telegram-bot"]["version"] != "22.8" or pins["edge-tts"]["version"] != "7.4.2":
        raise RuntimeError("Reviewed dependency candidate changed")
    for row in pins.values():
        if hashlib.sha256((SOURCE / "wheels" / row["wheel"]).read_bytes()).hexdigest() != row["sha256"]:
            raise RuntimeError("Reviewed dependency wheel changed")
    expected = dict(before)
    for name, row in pins.items():
        if name in before and before[name] != row["version"] and name != "httpx":
            raise RuntimeError("Unapproved existing dependency upgrade: " + name)
        expected[name] = row["version"]
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", "--require-hashes", "--find-links", str(SOURCE / "wheels"), "-r", str(SOURCE / "requirements.lock")], check=True)
    output = Path("/tmp/native-service-wheels")
    cmd = [sys.executable, str(SOURCE / "scripts/build_modules.py"), "--output", str(output)]
    for name in MODULES:
        cmd.extend(["--module", name])
    subprocess.run(cmd, cwd=SOURCE, check=True)
    wheels = sorted(output.glob("*.whl"))
    if {p.name.split("-", 1)[0] for p in wheels} != {"deeptutor_" + n.replace("-", "_") for n in MODULES} or len(wheels) != len(MODULES):
        raise RuntimeError("Unexpected original native document wheels")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", *map(str, wheels)], check=True)
    if external_packages() != expected:
        raise RuntimeError("Unreviewed external distribution drift")
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
    assert subprocess.check_output(["node", "--version"], text=True).strip() == "v22.23.4"
    subprocess.run(["npm", "--version"], check=True)
    states = module_statuses()
    if {r["id"] for r in states if r["installed"]} != BASE | set(MODULES) or {r["id"] for r in states if r["ready"]} != BASE | set(MODULES):
        raise RuntimeError("Original native document module dependencies are not ready")
    Path("/usr/share/camus/native-service-build.json").write_text(json.dumps({"sourceCommit":inputs["sourceCommit"], "modules":MODULES,"localPersonalUseOnly":True,"sourceHashes":inputs["files"],"buildInputs":inputs["buildInputs"],"dependencyWheels":pins,"existingVersionChanges":{"httpx":{"before":"0.29.0","after":"0.28.1"}},"otherExistingExternalVersionsUnchanged":True,"pipCheckPassed":True,"nativeStatuses":states}, indent=2)+"\n",encoding="utf-8")
    print("PASS original service modules installed offline; pip check; 19/25 native modules ready; personal use only")


if __name__ == "__main__":
    install()
