"""Package tested desktop sites into new private layers, without mounting owner state."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import secrets
import shutil
import subprocess
import sys
import tempfile

from prepare_guided_site import ROOT, IMAGES
from prepare_runtime import inventory

sys.path.insert(0, str(ROOT / "deploy"))
from prepare_continuous_context import guard_local_desktop_storage

SCRATCH = ROOT / ".phase0-artifacts"
COMMANDS = {
    "gateway": 'COPY --chown=10001:10001 *.py /gateway/\n',
    "shell": """WORKDIR /repo/.phase0-artifacts/continuous-app/site
ADD --chown=node:node site.tgz ./
CMD ["node","/repo/upstream/deeptutor/web/node_modules/next/dist/bin/next","start",".","--hostname","0.0.0.0","--port","4100"]
""",
    "classroom": """ADD --chown=nextjs site.tgz /camus-site/
WORKDIR /camus-site
RUN ln -s /app/data data && ln -s /app/public public
CMD ["node","server.js"]
""",
}


def exact(condition):
    if not condition:
        raise ValueError("Check the verified private desktop inputs and storage reserve.")


def docker(*args):
    return subprocess.check_output(["docker", *args], cwd=ROOT, timeout=360).decode().strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rehearsal")
    parser.add_argument("shell")
    parser.add_argument("classroom")
    args = parser.parse_args()
    exact(re.fullmatch("camus-runtime-smoke-[0-9a-f]{10}", args.rehearsal))
    report = json.loads((SCRATCH / args.rehearsal / "report.private.json").read_bytes())
    exact(report["ok"] and report["cleanupVerified"] and report["methodColdRestore"]
          and report["publicRedistributionCleared"] is False and not report["realModelOrLoginCalls"])
    before = inventory()
    build = "camus-skills-" + secrets.token_hex(5)
    result = {}
    for key, commands in COMMANDS.items():
        guard_local_desktop_storage()
        exact(shutil.disk_usage(ROOT).free > 24 * 2**30)
        if sys.platform == "win32":
            exact(shutil.disk_usage("C:/").free > 20 * 2**30)
        base = report["images"][key]
        exact(re.fullmatch("sha256:[0-9a-f]{64}", base))
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            context = Path(tmp)
            if key == "gateway":
                files = sorted((ROOT / "services/gateway").glob("*.py"))
                exact(all(f.resolve() == f for f in files) and len(files) >= 50)
                for file in files:
                    shutil.copyfile(file, context / file.name)
                exact({f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in context.iterdir()}
                      == report["privateSiteHashes"].get("gatewayModules"))
            else:
                folder = getattr(args, key)
                exact(re.fullmatch("camus-ram-" + key + "-[0-9a-f]{10}", folder))
                path = SCRATCH / folder
                receipt = json.loads((path / "receipt.json").read_bytes())
                exact(receipt["base"] == IMAGES[key] and receipt["mode"] == key)
                if key == "shell":
                    exact(receipt.get("workbench"))
                shutil.copyfile(path / "site.tgz", context / "site.tgz")
                with (context / "site.tgz").open("rb") as site:
                    exact(hashlib.file_digest(site, "sha256").hexdigest() == receipt["sha256"]
                          == report["privateSiteHashes"][key])
            parent = json.loads(docker("image", "inspect", base))[0]
            alias = build + "-" + key + ":base"
            docker("tag", base, alias)
            exact(json.loads(docker("image", "inspect", alias))[0]["Id"] == base)
            (context / "Dockerfile").write_text("FROM " + alias + "\n" + commands, encoding="utf-8")
            tag = build + ":" + key
            docker("build", "--pull=false", "--network=none", "-t", tag, str(context))
            built = json.loads(docker("image", "inspect", tag))[0]
            layers = parent["RootFS"]["Layers"]
            exact(built["RootFS"]["Layers"][:len(layers)] == layers)
            for field in ("User", "Env", "Entrypoint", "ExposedPorts", "Healthcheck", "Volumes"):
                exact(parent["Config"].get(field) == built["Config"].get(field))
            result[key] = built["Id"]
    exact(inventory() == before)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
