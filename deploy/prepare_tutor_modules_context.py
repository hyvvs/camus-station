"""Prepare tracked native source for an offline, opt-in module-wheel build."""
from pathlib import Path
import hashlib
import json
import secrets
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("memory", "notebook", "solve", "visualize")


def main():
    out = ROOT / ".phase0-artifacts" / ("tutor-modules-context-" + secrets.token_hex(5))
    out.mkdir(parents=True)
    tracked = subprocess.check_output(["git", "ls-files", "-z", "upstream/deeptutor"], cwd=ROOT).decode().split("\0")
    hashes = {}
    for name in tracked:
        if not name:
            continue
        relative = Path(name).relative_to("upstream/deeptutor")
        if relative.parts[0] not in ("deeptutor", "deeptutor_cli") and relative.as_posix() not in (
            "build_support.py", "build_metadata.py", "pyproject.toml", "scripts/build_modules.py", "LICENSE"
        ):
            continue
        source = ROOT / name
        if source.is_symlink() or not source.is_file():
            raise RuntimeError("Native build input must be an ordinary tracked file")
        destination = out / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        hashes[relative.as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    for module in MODULES:
        manifest = json.loads((out / "deeptutor/modules/manifests" / (module + ".json")).read_text(encoding="utf-8"))
        if manifest["requirements"] or manifest["requires"] or manifest["executables"]:
            raise RuntimeError("Native module dependency closure changed; review before building")
    build_inputs = {}
    for source, target in [("Dockerfile.deeptutor-modules", "Dockerfile"), ("install_native_modules.py", "install_native_modules.py")]:
        shutil.copyfile(ROOT / "deploy" / source, out / target)
        build_inputs[target] = hashlib.sha256((out / target).read_bytes()).hexdigest()
    (out / "source-inputs.json").write_text(json.dumps({
        "sourceCommit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "modules": MODULES, "files": hashes, "buildInputs": build_inputs,
    }, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
