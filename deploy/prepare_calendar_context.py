"""Prepare original Calendar source plus reviewed, universal dependency wheels."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path, help="Directory populated with the exact hash-locked wheels")
    args = parser.parse_args()
    # Reuse the tracked native input inventory; no owner state or ambient env.
    out = Path(subprocess.check_output([sys.executable, "-B", str(ROOT / "deploy/prepare_tutor_modules_context.py")], cwd=ROOT, text=True).strip())
    inputs = json.loads((out / "source-inputs.json").read_text(encoding="utf-8"))
    for name in ("THIRD_PARTY_NOTICES.md",):
        source = ROOT / "upstream/deeptutor" / name
        shutil.copyfile(source, out / name)
        inputs["files"][name] = hashlib.sha256(source.read_bytes()).hexdigest()
    wheels = out / "wheels"
    wheels.mkdir()
    requirements = ROOT / "deploy/requirements.tutor-calendar.lock"
    expected = {}
    for line in requirements.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([a-z0-9-]+)==([^ ]+) --hash=sha256:([a-f0-9]{64})", line)
        if not match:
            raise RuntimeError("Use exact reviewed dependency pins and hashes")
        name, version, digest = match.groups()
        candidates = [p for p in args.wheels.glob("*.whl") if p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest() == digest]
        if len(candidates) != 1 or not candidates[0].name.endswith("none-any.whl"):
            raise RuntimeError("Missing or ambiguous reviewed universal wheel: " + name)
        shutil.copyfile(candidates[0], wheels / candidates[0].name)
        expected[name] = {"version": version, "wheel": candidates[0].name, "sha256": digest}
    if {name: value["version"] for name, value in expected.items()} != {"croniter": "6.0.0", "python-dateutil": "2.9.0.post0", "six": "1.17.0", "pytz": "2026.6"}:
        raise RuntimeError("Calendar dependency set changed; review first")
    inputs.update(modules=["calendar"], dependencyWheels=expected)
    inputs["buildInputs"] = {}
    for source, target in [("Dockerfile.deeptutor-calendar", "Dockerfile"), ("install_native_calendar.py", "install_native_calendar.py"), ("requirements.tutor-calendar.lock", "requirements.lock")]:
        shutil.copyfile(ROOT / "deploy" / source, out / target)
        inputs["buildInputs"][target] = hashlib.sha256((out / target).read_bytes()).hexdigest()
    (out / "source-inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
