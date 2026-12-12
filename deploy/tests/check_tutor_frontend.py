"""Run pinned native frontend checks with isolated temp and no ambient credentials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid


def source_snapshot(root: Path) -> dict[str, str]:
    names = subprocess.check_output(["git", "ls-files", "-z", "upstream/deeptutor/web"], cwd=root).decode().split("\0")
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in names if name and not Path(name).name.startswith(".env")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", choices=["node", "unit", "typecheck"], action="append")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    root = Path(__file__).resolve().parents[2]
    app = root / "upstream/deeptutor/web"
    node = shutil.which("node")
    if not node or not (app / "node_modules/vitest/vitest.mjs").is_file():
        parser.error("Node and the pinned native dev dependencies must already be installed")
    out = root / ".phase0-artifacts" / ("tutor-frontend-" + uuid.uuid4().hex[:10])
    temp = out / "temp"
    temp.mkdir(parents=True)
    inputs = source_snapshot(root)
    (out / "source-inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    keys = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
            "HOMEDRIVE", "HOMEPATH", "HOME", "COMSPEC", "PROGRAMFILES", "NUMBER_OF_PROCESSORS"}
    env = {key: value for key, value in os.environ.items() if key.upper() in keys}
    env.update(TEMP=str(temp), TMP=str(temp))
    config = out / "vitest-isolated.config.mts"
    config.write_text("import config from " + json.dumps((app / "vitest.config.mts").as_posix()) +
                      ";\nexport default {...config, root:" + json.dumps(app.as_posix()) +
                      ", envDir:false};\n", encoding="utf-8")
    commands = {"node": [node, "scripts/run-node-tests.mjs"],
                "unit": [node, "node_modules/vitest/vitest.mjs", "run", "--config", str(config),
                         "--maxWorkers=" + str(args.workers)],
                "typecheck": [node, "scripts/typecheck.mjs"]}
    with (out / "run.log").open("wb") as log:
        for name in args.check or list(commands):
            result = subprocess.run(commands[name], cwd=app, env=env, stdout=log, stderr=subprocess.STDOUT)
            print("Native Tutor", name, "exit", result.returncode, flush=True)
            after = source_snapshot(root)
            if after != inputs:
                changed = sorted(key for key in inputs.keys() | after.keys() if inputs.get(key) != after.get(key))
                (out / "source-drift.json").write_text(json.dumps(changed, indent=2) + "\n", encoding="utf-8")
                print("Native source changed during validation; result is not a stable-source check. Reports:", out)
                return 1
            if result.returncode:
                print("Reports:", out)
                return result.returncode
    print("Reports:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
