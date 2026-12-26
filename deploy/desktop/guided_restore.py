"""Exercise cold recovery only on the synthetic fresh-runtime project."""
import hashlib
import io
import json
import re
import secrets
import subprocess
import tarfile

from check_restored_providers import ROOT, VOLUMES, docker, hold_volumes, require, restore
from prepare_continuous_context import guard_local_desktop_storage
from prepare_guided_site import IMAGES


def names(keys):
    run = secrets.token_hex(6)
    prefix = "camus-restored-" + run
    return run, prefix, {k: prefix + "-" + k for k in sorted(keys)}


def storage(stack, config, archives=None):
    guard_local_desktop_storage()
    run, prefix, mapping = names(VOLUMES)
    image = config["services"]["gateway"]["image"]
    # Headroom for the indexer's 2 GiB safety floor. tmpfs allocates only written pages.
    sizes = {"tutor-data": 3072}
    if archives is None:
        require(config["volumes"] == {k: {} for k in VOLUMES}, "Unexpected storage")
        hold_volumes(stack, run, prefix, mapping, image, sizes=sizes)
    else:
        require(set(archives) == VOLUMES, "Incomplete recovery")
        restore(stack, run, prefix, mapping, archives, image, sizes=sizes)
    config["volumes"].update({k: {"external": True, "name": v} for k, v in mapping.items()})
    return mapping


def cold_copy(stack, out, config, mapping, compose, file):
    """Stop writers. Keep both sets of isolated volumes until teardown."""
    require(re.fullmatch("camus-runtime-smoke-[0-9a-f]{10}", out.name)
            and out.parent == ROOT / ".phase0-artifacts", "Not a synthetic test")
    require(set(mapping) == VOLUMES, "Incomplete source set")
    compose("down", timeout=140)
    image = config["services"]["gateway"]["image"]
    archives = {}
    for key, name in mapping.items():
        require(re.fullmatch(r"camus-restored-[0-9a-f]{12}-" + key, name)
                and config["volumes"][key] == {"external": True, "name": name}, "Unexpected source")
        row, = json.loads(docker("volume", "inspect", name).stdout)
        require(row["Options"]["type"] == "tmpfs", "Synthetic RAM storage only")
        data = docker("run", "--rm", "--pull=never", "--network=none", "--read-only",
                      "--user=0:0", "--log-driver=none",
                      "--mount", f"type=volume,source={name},target=/src,readonly,volume-nocopy",
                      "--entrypoint", "python", image, "-IB", "-c",
                      "import sys,tarfile\nwith tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as t: t.add('/src',arcname='.')").stdout
        print("Archived", key, len(data), flush=True)
        target = out / (key + ".private.tar.gz")
        with target.open("xb") as f:
            f.write(data)
        stack.callback(target.unlink)
        archives[key] = (target, hashlib.sha256(data).hexdigest())
    restored = storage(stack, config, archives)
    require(set(mapping.values()).isdisjoint(restored.values()), "Reused old storage")
    file.write_text(json.dumps(config), encoding="utf-8")
    compose("up", "-d", "--no-build", "--pull", "never", timeout=180)
    return restored


def private_sites(stack, config, directories):
    """Use offline compiled test builds without rebuilding multi-GB image layers."""
    image = config["services"]["gateway"]["image"]
    run, prefix, volumes = names(["shell", "classroom", "gateway"])
    helper = hold_volumes(stack, run, prefix, volumes, image, size=1024)
    hashes = {}
    for key, directory in zip(("shell", "classroom", "gateway"), [*directories, None], strict=True):
        if directory is not None:
            require(re.fullmatch("camus-ram-" + key + "-[0-9a-f]{10}", directory), "Unexpected site directory")
            folder = ROOT / ".phase0-artifacts" / directory
            receipt = json.loads((folder / "receipt.json").read_bytes())
            site = folder / "site.tgz"
            require(site.resolve(strict=True) == site and receipt["mode"] == key
                    and receipt["base"] == IMAGES[key], "Unexpected test build")
            sha = receipt["sha256"]
            source = site.open("rb")
        else:
            source = io.BytesIO()
            with tarfile.open(fileobj=source, mode="w:gz") as t:
                for file in sorted((ROOT / "services/gateway").glob("*.py")):
                    t.add(file, arcname=file.name)
            sha = hashlib.sha256(source.getvalue()).hexdigest()
            source.seek(0)
            # Derive the build inventory from the tested stream, never from
            # a second read of a working tree that can change mid-rehearsal.
            with tarfile.open(fileobj=source, mode="r:gz") as archive:
                modules = {}
                for member in archive:
                    require(member.isfile() and re.fullmatch(r"[a-zA-Z0-9_]+\.py", member.name)
                            and member.name not in modules, "Unexpected gateway source")
                    modules[member.name] = hashlib.sha256(archive.extractfile(member).read()).hexdigest()
                hashes["gatewayModules"] = modules
            source.seek(0)
        hashes[key] = sha
        volume = volumes[key]
        with source:
            result = subprocess.run(["docker", *helper, "-i", "--user=0:0",
                "--mount", f"type=volume,source={volume},target=/upload,volume-nocopy",
                "--entrypoint", "python", image, "-IB", "-c",
                "import sys,shutil,hashlib\nwith open('/upload/site.tgz','xb') as f: "
                "shutil.copyfileobj(sys.stdin.buffer,f)\nwith open('/upload/site.tgz','rb') as f: "
                "assert hashlib.file_digest(f,'sha256').hexdigest()==sys.argv[1]", sha],
                stdin=source if key != "gateway" else None,
                input=source.getvalue() if key == "gateway" else None, capture_output=True, timeout=160)
        require(result.returncode == 0, "Test build checksum failed for " + key)
        logical = "candidate-" + key
        config["volumes"][logical] = {"external": True, "name": volume}
        service = config["services"][key]
        service.setdefault("volumes", []).append({"type": "volume", "source": logical,
                                                  "target": "/candidate", "read_only": True})
        if key == "gateway":
            service["command"] = ["sh", "-ec",
                "mkdir /tmp/gateway; cp -R /gateway/. /tmp/gateway; cd /tmp/gateway; "
                "python -B -c \"import tarfile; tarfile.open('/candidate/site.tgz').extractall(filter='data')\"; "
                "exec python -m uvicorn app:create_app --factory --host 0.0.0.0 --port 8000 "
                "--no-access-log --no-proxy-headers"]
        else:
            folder = "/scratch" if key == "classroom" else "/repo/.phase0-artifacts/continuous-app"
            service.setdefault("tmpfs", []).append(folder + ":exec,size=3g,mode=1777")
            start = ("ln -s /app/data data; ln -s /app/public public; exec node server.js" if key == "classroom"
                     else "exec node /repo/upstream/deeptutor/web/node_modules/next/dist/bin/next "
                     "start . --hostname 0.0.0.0 --port 4100")
            service["command"] = ["sh", "-ec", "cd " + folder + "; mkdir site; cd site; tar -xzf /candidate/site.tgz; " + start]
    return hashes
