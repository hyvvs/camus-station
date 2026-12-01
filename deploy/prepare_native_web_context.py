"""Prepare tracked native packaged-Web source, excluding owner files/dependencies."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    out = Path(subprocess.check_output([sys.executable,"-B",str(ROOT/"deploy/prepare_tutor_modules_context.py")],text=True).strip())
    record = json.loads((out/"source-inputs.json").read_text(encoding="utf-8"))
    names = subprocess.check_output(["git","ls-files","-z","--","upstream/deeptutor/web","upstream/deeptutor/deeptutor_web","upstream/deeptutor/scripts/prepare_web_package.py","upstream/deeptutor/THIRD_PARTY_NOTICES.md"],cwd=ROOT).decode().split("\0")
    for name in filter(None,names):
        source = ROOT/name
        if source.is_symlink() or not source.is_file():
            raise RuntimeError("Native Web input must be an ordinary tracked file")
        relative = source.relative_to(ROOT/"upstream/deeptutor")
        destination = out/relative
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,destination)
        record["files"][relative.as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    record["modules"] = ["web"]
    record["localPersonalUseOnly"] = True
    record["buildInputs"] = {}
    for source,target in [("Dockerfile.deeptutor-web-personal","Dockerfile"),("install_native_web.py","install_native_web.py"),("collect_native_web_notices.cjs","collect_native_web_notices.cjs")]:
        shutil.copyfile(ROOT/"deploy"/source,out/target)
        record["buildInputs"][target] = hashlib.sha256((out/target).read_bytes()).hexdigest()
    (out/"source-inputs.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    print(out)

if __name__ == "__main__":
    main()
