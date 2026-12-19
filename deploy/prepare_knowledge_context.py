"""Prepare exact reviewed document dependencies for an explicit personal build."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["parsing", "knowledge", "questions", "mastery", "books", "reading"]


def reviewed_wheels(directory, inventory, lock_text):
    pins = {}
    for line in lock_text.splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([a-z0-9-]+)==([^ ]+) --hash=sha256:([a-f0-9]{64})", line)
        if not match or match[1] in pins:
            raise ValueError("Only unique exact reviewed pins are allowed")
        pins[match[1]] = (match[2], match[3])
    found = {}
    for row in inventory["packages"]:
        name = re.sub(r"[-_.]+", "-", row["name"]).lower()
        filename = row["wheel"]
        if not filename.endswith(".whl") or Path(filename).name != filename or "/" in filename or "\\" in filename:
            raise ValueError("Wheel must be a basename")
        if name in found or pins.get(name) != (row["version"], row["sha256"]):
            raise ValueError("Inventory and hash lock disagree")
        path = directory / filename
        if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Missing or modified reviewed wheel: " + name)
        found[name] = {"version": row["version"], "wheel": filename, "sha256": row["sha256"]}
    if set(found) != set(pins):
        raise ValueError("Lock includes unreviewed packages")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("--personal-only", action="store_true", required=True)
    args = parser.parse_args()
    inventory = json.loads((ROOT / "docs/execution/native-knowledge-candidate.json").read_text(encoding="utf-8"))
    lock = ROOT / "deploy/requirements.tutor-knowledge-personal.lock"
    pins = reviewed_wheels(args.wheels, inventory, lock.read_text(encoding="utf-8"))
    if len(pins) != 66 or {name: pins[name]["version"] for name in ("pymupdf", "numpy", "faiss-cpu", "reportlab", "setuptools")} != {"pymupdf": "1.26.7", "numpy": "2.4.6", "faiss-cpu": "1.16.0", "reportlab": "5.1.3", "setuptools": "80.9.0"}:
        raise RuntimeError("The approved candidate changed; review first")
    notices = json.loads((ROOT / "docs/execution/native-knowledge-notices.json").read_text(encoding="utf-8"))
    notice_file = ROOT / notices["noticeFile"]
    if hashlib.sha256(notice_file.read_bytes()).hexdigest() != notices["noticeFileSha256"]:
        raise RuntimeError("Reviewed supplemental notices changed")
    out = Path(subprocess.check_output([sys.executable, "-B", str(ROOT / "deploy/prepare_tutor_modules_context.py")], cwd=ROOT, text=True).strip())
    inputs = json.loads((out / "source-inputs.json").read_text(encoding="utf-8"))
    for name in ("THIRD_PARTY_NOTICES.md",):
        source = ROOT / "upstream/deeptutor" / name
        shutil.copyfile(source, out / name)
        inputs["files"][name] = hashlib.sha256(source.read_bytes()).hexdigest()
    (out / "wheels").mkdir()
    for row in pins.values():
        shutil.copyfile(args.wheels / row["wheel"], out / "wheels" / row["wheel"])
    inputs.update(modules=MODULES, dependencyWheels=pins, localPersonalUseOnly=True)
    inputs["buildInputs"] = {}
    for source, target in [("deploy/Dockerfile.deeptutor-knowledge-personal", "Dockerfile"), ("deploy/install_native_knowledge.py", "install_native_knowledge.py"), ("deploy/requirements.tutor-knowledge-personal.lock", "requirements.lock"), ("docs/execution/native-knowledge-notices.json", "notice-inputs.json"), (notices["noticeFile"], "NOTICES.txt")]:
        shutil.copyfile(ROOT / source, out / target)
        inputs["buildInputs"][target] = hashlib.sha256((out / target).read_bytes()).hexdigest()
    (out / "source-inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
