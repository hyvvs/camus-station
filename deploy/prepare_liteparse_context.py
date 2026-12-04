"""Prepare the exact approved original LiteParse delta and unchanged notices."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["parser-liteparse"]


from prepare_knowledge_context import reviewed_wheels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("--personal-only", action="store_true", required=True)
    args = parser.parse_args()
    inventory = json.loads((ROOT / "docs/execution/native-liteparse-candidate.json").read_text(encoding="utf-8"))
    lock = ROOT / "deploy/requirements.tutor-liteparse-personal.lock"
    pins = reviewed_wheels(args.wheels, {"packages":[inventory["package"]]}, lock.read_text(encoding="utf-8"))
    if set(pins) != {"liteparse"} or pins["liteparse"]["version"] != "2.14.2" or inventory["ownerApproval"]["response"] != "Approve this local LiteParse profile":
        raise RuntimeError("The exact approved LiteParse profile changed")
    for name, digest in inventory["noticeFiles"].items():
        if hashlib.sha256((ROOT / "docs/licenses/native-liteparse" / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Reviewed LiteParse notice changed")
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
    sources = [("deploy/Dockerfile.deeptutor-liteparse-personal", "Dockerfile"), ("deploy/install_native_liteparse.py", "install_native_liteparse.py"), ("deploy/requirements.tutor-liteparse-personal.lock", "requirements.lock"), ("docs/execution/native-liteparse-candidate.json", "dependency-inputs.json")]
    for name in inventory["noticeFiles"]:
        sources.append(("docs/licenses/native-liteparse/" + name, "notices/" + name))
    for source, target in sources:
        (out / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, out / target)
        inputs["buildInputs"][target] = hashlib.sha256((out / target).read_bytes()).hexdigest()
    (out / "source-inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
