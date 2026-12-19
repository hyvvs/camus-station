"""Run the original Classroom tests without loading local provider/database secrets.

Uses installed upstream dev dependencies; never installs or changes native source.
Windows uses Git Bash rather than the system WSL shim. Reports stay ignored.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    root = Path(__file__).resolve().parents[2]
    app = root / "upstream/openmaic"
    node = shutil.which("node")
    vitest = app / "node_modules/vitest/vitest.mjs"
    if not node or not vitest.is_file():
        parser.error("Install the pinned upstream dev dependencies first; Node and native Vitest are required")
    keys = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE",
            "APPDATA", "LOCALAPPDATA", "HOMEDRIVE", "HOMEPATH", "HOME", "COMSPEC",
            "PROGRAMFILES", "PROGRAMFILES(X86)", "NUMBER_OF_PROCESSORS"}
    env = {key: value for key, value in os.environ.items() if key.upper() in keys}
    env.update(TEST_LOAD_LOCAL_ENV="0", FORCE_COLOR="0")
    if os.name == "nt":
        git_bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin"
        if not (git_bash / "bash.exe").is_file():
            parser.error("Git Bash is required for original upstream publishing-script tests")
        env["PATH"] = str(git_bash) + os.pathsep + env.get("PATH", "")
    out = root / ".phase0-artifacts" / ("classroom-baseline-" + uuid.uuid4().hex[:10])
    out.mkdir(parents=True)
    config = out / "vitest-isolated.config.ts"
    native_config = (app / "vitest.config.ts").as_posix()
    config.write_text("import config from " + json.dumps(native_config) + ";\n" +
                      "export default {...config, root:" + json.dumps(app.as_posix()) +
                      ", envDir:false};\n", encoding="utf-8")
    command = [node, str(vitest), "run", *args.files, "--config", str(config),
               "--maxWorkers=" + str(args.workers), "--reporter=default", "--reporter=json",
               "--outputFile=" + str(out / "report.json")]
    with (out / "run.log").open("wb") as log:
        result = subprocess.run(command, cwd=app, env=env, stdout=log, stderr=subprocess.STDOUT)
    print("Native Classroom baseline exit:", result.returncode)
    print("Reports:", out)
    if (out / "report.json").is_file():
        report = json.loads((out / "report.json").read_text(encoding="utf-8"))
        print(json.dumps({key: report.get(key) for key in ["numTotalTests", "numPassedTests",
                         "numFailedTests", "numPendingTests", "success"]}))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
