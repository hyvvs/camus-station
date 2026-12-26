"""Build the original Calendar wheel over the exact six-module native image."""
from importlib import metadata, util
from pathlib import Path
import hashlib
import json
import subprocess
import sys

SOURCE = Path("/calendar-source")
BASE_MODULES = {"core", "server", "memory", "notebook", "solve", "visualize"}


def external_packages():
    return {d.metadata["Name"].lower().replace("_", "-"): d.version for d in metadata.distributions()
            if not d.metadata["Name"].lower().replace("_", "-").startswith("deeptutor")}


def install():
    sys.path[:] = [p for p in sys.path if Path(p).resolve() != SOURCE]
    from deeptutor.modules.catalog import installed, manifests, module_statuses, source_checkout
    if source_checkout() or {name for name in manifests() if installed(name)} != BASE_MODULES:
        raise RuntimeError("Expected the exact six-module native base")
    inputs = json.loads((SOURCE / "source-inputs.json").read_text(encoding="utf-8"))
    if inputs["modules"] != ["calendar"]:
        raise RuntimeError("Unexpected native module set")
    for name, digest in {**inputs["files"], **inputs["buildInputs"]}.items():
        if hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Native Calendar input changed")
        target = Path("/app") / name
        if name.startswith(("deeptutor/", "deeptutor_cli/")) and target.is_file() and (SOURCE / name).read_bytes().replace(b"\r\n", b"\n") != target.read_bytes().replace(b"\r\n", b"\n"):
            raise RuntimeError("Native source differs from the frozen base: " + name)
    manifest = json.loads((SOURCE / "deeptutor/modules/manifests/calendar.json").read_text(encoding="utf-8"))
    if manifest["requires"] or manifest["executables"] or manifest["requirements"] != ["croniter>=6.0.0,<7.0.0", "python-dateutil>=2.9.0,<3.0.0"]:
        raise RuntimeError("Original Calendar dependency closure changed")
    before = external_packages()
    if before.get("six") != "1.17.0" or any(name in before for name in ("croniter", "python-dateutil", "pytz")):
        raise RuntimeError("Frozen external base changed")
    expected = {"croniter": "6.0.0", "python-dateutil": "2.9.0.post0", "six": "1.17.0", "pytz": "2026.6"}
    if {name: row["version"] for name, row in inputs["dependencyWheels"].items()} != expected:
        raise RuntimeError("Reviewed Calendar pins changed")
    for row in inputs["dependencyWheels"].values():
        if hashlib.sha256((SOURCE / "wheels" / row["wheel"]).read_bytes()).hexdigest() != row["sha256"]:
            raise RuntimeError("Reviewed dependency wheel changed")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", "--require-hashes", "--find-links", str(SOURCE / "wheels"), "-r", str(SOURCE / "requirements.lock")], check=True)
    output = Path("/tmp/native-calendar-wheel")
    subprocess.run([sys.executable, str(SOURCE / "scripts/build_modules.py"), "--module", "calendar", "--output", str(output)], cwd=SOURCE, check=True)
    wheels = list(output.glob("deeptutor_calendar-*.whl"))
    if len(wheels) != 1 or len(list(output.glob("*.whl"))) != 1:
        raise RuntimeError("Unexpected native Calendar wheel inventory")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", str(wheels[0])], check=True)
    if external_packages() != {**before, "croniter": "6.0.0", "python-dateutil": "2.9.0.post0", "pytz": "2026.6"}:
        raise RuntimeError("An unreviewed external distribution changed")
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
    if util.find_spec("pymupdf") is not None or util.find_spec("fitz") is not None:
        raise RuntimeError("PyMuPDF must remain absent")
    states = module_statuses()
    if {row["id"] for row in states if row["installed"]} != BASE_MODULES | {"calendar"} or {row["id"] for row in states if row["ready"]} != BASE_MODULES | {"calendar"}:
        raise RuntimeError("Original Calendar runtime is not ready")
    receipt = {"sourceCommit": inputs["sourceCommit"], "modules": ["calendar"], "sourceHashes": inputs["files"], "buildInputs": inputs["buildInputs"], "dependencyWheels": inputs["dependencyWheels"], "existingExternalVersionsUnchanged": True, "newExternalDistributions": {"croniter": "6.0.0", "python-dateutil": "2.9.0.post0", "pytz": "2026.6"}, "pipCheckPassed": True, "pymupdfAbsent": True, "nativeStatuses": states}
    Path("/usr/share/camus/native-calendar-build.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("PASS original Calendar wheel and reviewed offline dependencies; existing external versions unchanged; 7/25 ready")


if __name__ == "__main__":
    install()
