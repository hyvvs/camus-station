"""Install original disjoint module wheels without altering external packages.

Executed only at image build time on reviewed tracked input and an immutable
core image. Native runtime catalog, routes, formats and permissions stay native.
"""
from importlib import metadata, util
from pathlib import Path
import hashlib
import json
import subprocess
import sys

MODULES = ("memory", "notebook", "solve", "visualize")
SOURCE = Path("/module-source")
RECEIPT = Path("/usr/share/camus/native-module-build.json")


def external_packages():
    return {dist.metadata["Name"].lower().replace("_", "-"): dist.version
            for dist in metadata.distributions()
            if not dist.metadata["Name"].lower().replace("_", "-").startswith("deeptutor")}


def install():
    # Inspect the frozen runtime, not the build script's neighbouring source.
    sys.path[:] = [entry for entry in sys.path if Path(entry).resolve() != SOURCE]
    from deeptutor.modules.catalog import installed, manifests, module_statuses, source_checkout
    if source_checkout() or {name for name in manifests() if installed(name)} != {"core", "server"}:
        raise RuntimeError("Expected the frozen core/server runtime, not a source checkout or expanded image")
    inputs = json.loads((SOURCE / "source-inputs.json").read_text(encoding="utf-8"))
    if inputs["modules"] != list(MODULES):
        raise RuntimeError("Unexpected native module set")
    for name, digest in inputs["buildInputs"].items():
        if hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Integration build input changed")
    for name, digest in inputs["files"].items():
        source = SOURCE / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Native module build input changed")
        target = Path("/app") / name
        if name.startswith(("deeptutor/", "deeptutor_cli/")) and target.is_file():
            if source.read_bytes().replace(b"\r\n", b"\n") != target.read_bytes().replace(b"\r\n", b"\n"):
                raise RuntimeError("Native source does not match the frozen base runtime: " + name)
    for name in MODULES:
        value = json.loads((SOURCE / "deeptutor/modules/manifests" / (name + ".json")).read_text(encoding="utf-8"))
        if value["requirements"] or value["requires"] or value["executables"]:
            raise RuntimeError("Native dependencies changed; review before installation")
    before = external_packages()
    wheels = Path("/tmp/camus-native-module-wheels")
    command = [sys.executable, str(SOURCE / "scripts/build_modules.py"), "--output", str(wheels)]
    for name in MODULES:
        command.extend(["--module", name])
    subprocess.run(command, cwd=SOURCE, check=True)
    artifacts = sorted(wheels.glob("*.whl"))
    if len(artifacts) != len(MODULES):
        raise RuntimeError("Unexpected native wheel inventory")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", *map(str, artifacts)], check=True)
    if external_packages() != before:
        raise RuntimeError("External dependency inventory changed")
    if util.find_spec("pymupdf") is not None or util.find_spec("fitz") is not None:
        raise RuntimeError("PyMuPDF must remain absent in this profile")
    statuses = module_statuses()
    expected = {"core", "server", *MODULES}
    if {row["id"] for row in statuses if row["installed"]} != expected:
        raise RuntimeError("Native installation inventory did not match")
    if {row["id"] for row in statuses if row["ready"]} != expected:
        raise RuntimeError("Native runtime is not ready")
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps({
        "sourceCommit": inputs["sourceCommit"], "modules": list(MODULES),
        "sourceHashes": inputs["files"], "buildInputs": inputs["buildInputs"], "externalPackagesUnchanged": True,
        "pymupdfAbsent": True, "nativeStatuses": statuses,
    }, indent=2) + "\n", encoding="utf-8")
    print("PASS original native module wheels installed offline; external packages unchanged; 6/25 ready")


if __name__ == "__main__":
    install()
