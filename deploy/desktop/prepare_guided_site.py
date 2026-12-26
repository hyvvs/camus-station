"""Compile an offline test site against the paired, immutable private images.

Run separately for classroom and shell. Pass both directory names to
check_fresh_runtime.py --guided-restore --private-sites SHELL CLASSROOM.
No Docker build cache, new image layers, network or owner volumes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / ".phase0-artifacts"
BASE = "ddb77a58cd7a46b541f3f059a3a462d520da6061"
IMAGES = {
    "classroom": 'sha256:620943a061c5b14ab3cd7f932afb2e5169fe15bda7f12149a33366d04c627800',
    "shell": 'sha256:442b20d4c9b72fd71a260075543d1995e48d1c25c3a614a0d8c30cd9e0799d0d',
}
SCRIPTS = {
    "classroom": """set -eu
{
cd /app
node -e 'const fs=require("fs"),c=require("crypto"),m=require("/receipt.json");for(const [p,h] of Object.entries(m.sourceHashes)){if((!p.startsWith("lib/")&&!["instrumentation.ts","app/api/chat/pi/route.ts","app/api/agent/sessions/route.ts","app/api/agent/sessions/[id]/messages/route.ts"].includes(p))||p.includes("..")||c.createHash("sha256").update(fs.readFileSync(p,"utf8").replace(/\\r\\n/g,"\\n")).digest("hex")!==h)throw Error("Changed native source: "+p);}'
mkdir /scratch/app
tar --exclude='./.next' -cf - . | tar -xf - -C /scratch/app
cd /scratch/app
cp -R /input/. .
pnpm run build
cp -R .next/static .next/standalone/.next/static
cd .next/standalone
test -f server.js
test -f .next/server/app/api/camus-source/route.js
} >&2
tar -czf - .
""",
    "shell": """set -eu
{
cd /repo/.phase0-artifacts/continuous-app
mkdir /scratch/site
tar --exclude='./.next' -cf - . | tar -xf - -C /scratch/site
cd /repo
node upstream/deeptutor/web/node_modules/next/dist/bin/next build /scratch/site --webpack
cd /scratch/site
test -f .next/BUILD_ID
} >&2
tar --exclude='./.next/cache' -czf - .
""",
}


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, timeout=90, text=True).strip()


def inputs(mode, out):
    def bind(source, target):
        if source.resolve(strict=True) != source or not source.is_relative_to(out):
            raise RuntimeError("Only this private build directory may be mounted")
        return ["--mount", f"type=bind,src={source},dst={target},readonly"]

    source = out / "source"
    source.mkdir()
    if mode == "classroom":
        context = Path(run(sys.executable, "-B", "deploy/prepare_classroom_identity_context.py", "--source-course"))
        if context.parent != ARTIFACTS or not context.name.startswith("classroom-identity-context-"):
            raise RuntimeError("Unexpected Classroom test context")
        shutil.copytree(context / "overlay", source, dirs_exist_ok=True)
        receipt = out / "identity-receipt.json"
        shutil.copyfile(context / receipt.name, receipt)
        return bind(source, "/input") + bind(receipt, "/receipt.json")

    # The shell base includes the generated routes, both original engines,
    # dependencies and public resources. Never silently omit a change to them.
    files = run("git", "diff", "--name-only", BASE, "--", "apps/shell", "upstream").splitlines()
    args = []
    for path in files:
        if path.startswith("apps/shell/tests/") or path in {
                "apps/shell/scripts/prepare-classroom-identity.cjs",
                "apps/shell/scripts/classroom-skill-admission.cjs"}:
            continue
        if path == "apps/shell/.gitignore":
            continue
        if path in {"apps/shell/public/desktop/station.css",
                    "apps/shell/public/desktop/fonts/SpaceGrotesk.ttf",
                    "apps/shell/public/desktop/fonts/IBMPlexMono-Regular.ttf",
                    "apps/shell/public/desktop/fonts/SpaceGrotesk-OFL.txt",
                    "apps/shell/public/desktop/fonts/IBMPlexMono-OFL.txt"}:
            # The normal release process copies public/ at preparation time.
            # Supply these files to the prebuilt private test tree as well.
            file = source / path
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, file)
            args.extend(bind(file, "/repo/.phase0-artifacts/continuous-app/" + path.removeprefix("apps/shell/")))
            continue
        # The existing @shell/skills route re-exports this page. Its route
        # table is unchanged, so mount the implementation with its components.
        if path != "apps/shell/app/skills/page.jsx" and not path.startswith(
                ("apps/shell/continuous/", "apps/shell/components/", "apps/shell/lib/")):
            raise RuntimeError("Refresh the private base before testing changes to " + path)
        file = source / path
        file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, file)
        args.extend(bind(file, "/repo/" + path))
    for value in ("NEXT_PUBLIC_MAIC_EDITOR_ENABLED=true", "CAMUS_CONTINUOUS_FRONTEND=1",
                  "MERGE_DESKTOP=1", "NEXT_PUBLIC_AUTH_ENABLED=true", "NEXT_PUBLIC_API_BASE="):
        args.extend(["--env", value])
    return args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", choices=IMAGES)
    parser.add_argument("--workbench", action="store_true", help="Compile the optional Classroom picker into a private shell fixture")
    options = parser.parse_args()
    mode = options.site
    if options.workbench and mode != "shell":
        parser.error("Workbench is a private shell build flag")
    if ROOT.drive.upper() == "C:" or not ROOT.drive:
        raise RuntimeError("Use an off-system Windows checkout for this private Docker Desktop check")
    if shutil.disk_usage(ROOT).free < 15 * 2**30 or shutil.disk_usage("C:/").free < 10.25 * 2**30:
        raise RuntimeError("Insufficient disk reserve for a private site build")
    out = ARTIFACTS / ("camus-ram-" + mode + "-" + secrets.token_hex(5))
    out.mkdir()
    command = ["docker", "run", "--name", out.name, "--rm", "--pull", "never", "--network=none",
               "--read-only", "--log-driver=none", "--memory=18g", "--memory-swap=18g", "--cpus=7",
               "--tmpfs", "/tmp:exec,size=1800m", "--tmpfs", "/scratch:exec,size=11g",
               "--env", "NEXT_TELEMETRY_DISABLED=1", "--entrypoint", "sh", *inputs(mode, out),
               IMAGES[mode], "-c", SCRIPTS[mode]]
    if options.workbench:
        command[command.index("--entrypoint"):command.index("--entrypoint")] = ["--env", "NEXT_PUBLIC_WORKBENCH_ENABLED=true"]
    output = out / "site.tgz"
    with output.open("xb") as archive, (out / "compiler.log").open("xb") as log:
        proc = subprocess.Popen(command, stdout=archive, stderr=log, stdin=subprocess.DEVNULL)
        deadline = time.monotonic() + 950
        try:
            while proc.poll() is None:
                if shutil.disk_usage("C:/").free < 10.1 * 2**30 or time.monotonic() > deadline:
                    raise RuntimeError("Reached the disk reserve or build deadline")
                time.sleep(2)
        finally:
            if proc.poll() is None:
                subprocess.run(["docker", "stop", "-t", "5", out.name], timeout=30, check=True)
    if proc.returncode:
        raise RuntimeError("See " + str(out / "compiler.log"))
    with output.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    receipt = dict(mode=mode, sha256=sha, base=IMAGES[mode], branch=run("git", "rev-parse", "HEAD"))
    if options.workbench:
        receipt["workbench"] = True
    (out / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    print(out.name)


if __name__ == "__main__":
    main()
