"""Copy tracked original tests and reviewed dev wheels, excluding owner files."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("--source-baseline", action="store_true", help="Copy the complete tracked native repository for its original source-suite assumptions")
    args = parser.parse_args()
    out = ROOT / ".phase0-artifacts" / ("native-tests-context-" + secrets.token_hex(5))
    (out / "wheels").mkdir(parents=True)
    pins = {}
    lock = ROOT / "deploy/requirements.native-tests.lock"
    for line in lock.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([a-z0-9-]+)==([^ ]+) --hash=sha256:([a-f0-9]{64})", line)
        if not match:
            raise RuntimeError("Use exact reviewed test dependency pins and hashes")
        name, version, digest = match.groups()
        paths = [p for p in args.wheels.glob("*.whl") if p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest() == digest]
        if len(paths) != 1 or not paths[0].name.endswith("none-any.whl"):
            raise RuntimeError("Missing reviewed universal test wheel: " + name)
        shutil.copyfile(paths[0], out / "wheels" / paths[0].name)
        pins[name] = {"version": version, "wheel": paths[0].name, "sha256": digest}
    if {n: v["version"] for n, v in pins.items()} != {"pytest": "9.2.0", "pytest-asyncio": "1.5.0", "pluggy": "1.7.0", "iniconfig": "2.3.1"}:
        raise RuntimeError("Native test dependency set changed; review first")
    paths = ["upstream/deeptutor"] if args.source_baseline else ["upstream/deeptutor/tests", "upstream/deeptutor/pyproject.toml", "upstream/deeptutor/LICENSE", "upstream/deeptutor/THIRD_PARTY_NOTICES.md"]
    names = subprocess.check_output(["git", "ls-files", "-z", *paths], cwd=ROOT).decode().split("\0")
    archive = tarfile.open(fileobj=io.BytesIO(subprocess.check_output(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive", "HEAD", "upstream/deeptutor"], cwd=ROOT))) if args.source_baseline else None
    hashes = {}
    executables = []
    for name in filter(None, names):
        source = ROOT / name
        if source.is_symlink() or not source.is_file():
            raise RuntimeError("Native test input must be an ordinary tracked file")
        relative = Path(name).relative_to("upstream/deeptutor")
        target = out / "native-tests" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if archive is not None:
            member = archive.getmember(name)
            if not member.isfile():
                raise RuntimeError("Original source archive input must be an ordinary file")
            target.write_bytes(archive.extractfile(member).read())
            if member.mode & 0o111:
                executables.append(relative.as_posix())
        else:
            shutil.copyfile(source, target)
        hashes[relative.as_posix()] = hashlib.sha256(target.read_bytes()).hexdigest()
    build = {}
    for source, target in [("Dockerfile.native-tests", "Dockerfile"), ("requirements.native-tests.lock", "requirements.lock")]:
        shutil.copyfile(ROOT / "deploy" / source, out / target)
        build[target] = hashlib.sha256((out / target).read_bytes()).hexdigest()
    (out / "source-inputs.json").write_text(json.dumps({"sourceContent": "committed-git-archive" if args.source_baseline else "tracked-working-tree", "executables": executables, "baselineMode": "original-source" if args.source_baseline else "installed-runtime", "sourceCommit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(), "files": hashes, "devWheels": pins, "buildInputs": build}, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
