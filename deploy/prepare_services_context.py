"""Prepare the approved exact native service SDK delta for an explicit personal build."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["audio-overview", "co-writer", "partners", "providers", "research", "video-lesson"]


from prepare_knowledge_context import reviewed_wheels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("--personal-only", action="store_true", required=True)
    args = parser.parse_args()
    inventory = json.loads((ROOT / "docs/execution/native-services-candidate.json").read_text(encoding="utf-8"))
    lock = ROOT / "deploy/requirements.tutor-services-personal.lock"
    pins = reviewed_wheels(args.wheels, inventory, lock.read_text(encoding="utf-8"))
    if len(pins) != 32 or {n: pins[n]["version"] for n in ("httpx", "python-telegram-bot", "edge-tts")} != {"httpx":"0.28.1", "python-telegram-bot":"22.8", "edge-tts":"7.4.2"}:
        raise RuntimeError("Reviewed service candidate changed")
    if inventory["completeProfileApproval"]["ownerResponse"] != "Approve the exact local service profile":
        raise RuntimeError("Exact complete local profile requires recorded approval")
    notice_file = ROOT / "docs/licenses/native-services/NOTICES.txt"
    if hashlib.sha256(notice_file.read_bytes()).hexdigest() != inventory["noticeSha256"]:
        raise RuntimeError("Reviewed service notices changed")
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
    for source, target in [("deploy/Dockerfile.deeptutor-services-personal", "Dockerfile"), ("deploy/install_native_services.py", "install_native_services.py"), ("deploy/requirements.tutor-services-personal.lock", "requirements.lock"), ("docs/execution/native-services-candidate.json", "dependency-inputs.json"), ("docs/licenses/native-services/NOTICES.txt", "NOTICES.txt"), ("deploy/native-media.types", "native-media.types")]:
        shutil.copyfile(ROOT / source, out / target)
        inputs["buildInputs"][target] = hashlib.sha256((out / target).read_bytes()).hexdigest()
    (out / "source-inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
