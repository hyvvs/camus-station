"""Exercise the two reviewed upstream releases locally with synthetic inputs.

The caller supplies one architecture. No pulls, bind mounts, account files,
public ports, service changes, or model traffic outside the test network.
"""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from contextlib import ExitStack
from pathlib import Path

IMAGES = {
    "amd64": "sha256:58511db0cda062c1e90c3098d1def38dab32a556010afc6753376d119e87bea2",
    "arm64": "sha256:1d406f0055838c022b8b14aa6903a1453fe4917897b70d003905d1568370dd83",
}
REDIS = "sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe"
PYTHON = "sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1"
LABEL = "camus.registry-check"
ROOT = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def reserve():
    if os.name == "nt":
        require(
            ROOT.drive.upper() != "C:"
            and shutil.disk_usage("C:/").free >= 15 * 1024**3,
            "Preserve the Windows system drive reserve",
        )


def docker(*args, data=None, timeout=100, check=True):
    result = subprocess.run(
        ["docker", *args], input=data, capture_output=True, timeout=timeout, check=False
    )
    if check and result.returncode:
        # Never pass Docker's raw environment or diagnostics into a test report.
        raise RuntimeError(
            "Docker " + args[0] + " failed with exit " + str(result.returncode)
        )
    return result


def inspect(*args):
    return json.loads(docker(*args).stdout)[0]


def owner():
    result = docker(
        "ps",
        "-aq",
        "--no-trunc",
        "--filter",
        "label=com.docker.compose.project=merge-kit-local-owner",
    )
    return sorted(result.stdout.split())


FIXTURE = """
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
class Server(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def reply(self, body, status=200):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path == '/checks':
            return self.reply(self.server.seen)
        if self.path == '/v1/models':
            return self.reply({'object':'list','data':[{'id':k,'object':'model'} for k in ('study-a','study-b')]})
        self.reply({},404)
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        model = data.get('model')
        if self.path != '/v1/chat/completions' or model not in ('study-a','study-b'):
            return self.reply({},400)
        if self.headers.get("Authorization") == "Bearer synthetic-rejected":
            self.server.seen.append("rejected-"+model)
            return self.reply({"error":{"message":"Invalid test credential","type":"invalid_api_key"}},401)
        if self.headers.get("Authorization") != "Bearer synthetic-" + model:
            self.server.seen.append("unexpected")
            return self.reply({"error":{"message":"Wrong fixture selection"}},401)
        self.server.seen.append(model)
        self.reply({"id":"chatcmpl-local","object":"chat.completion","created":1000,"model":model,
                    "choices":[{"index":0,"message":{"role":"assistant","content":"checked-"+model},
                                "finish_reason":"stop"}],"usage":{"prompt_tokens":2,"completion_tokens":2,"total_tokens":4}})
server = ThreadingHTTPServer(('0.0.0.0',8901),Server)
server.seen=[]
server.serve_forever()
"""

TURN = """
import asyncio, sys
from deeptutor.services.llm import complete
from deeptutor.services.llm.exceptions import LLMAPIError
async def run():
    rejected=sys.argv[1].startswith("rejected-")
    try:
        result=await asyncio.wait_for(complete("Check this synthetic selection.",max_retries=0),30)
    except LLMAPIError as exc:
        # The shipped adapter retains the provider code but drops the HTTP status.
        if not rejected or "invalid_api_key" not in str(exc) or "synthetic-" in str(exc):
            raise
        return
    assert not rejected and result.strip()=="checked-"+sys.argv[1]
asyncio.run(run())
"""

CLIENT = """
import http.client, json, sys
host, port, path = sys.argv[1:]
body = sys.stdin.buffer.read()
conn = http.client.HTTPConnection(host,int(port),timeout=15)
conn.request('POST' if body else 'GET',path,body or None,
             {'Content-Type':'application/json','Origin':'http://localhost:3782'})
reply=conn.getresponse()
data=reply.read()
if path=='/chat':
    data=json.dumps({'html':b'<html' in data.lower()}).encode()
print(json.dumps([reply.status,data.decode()]))
"""


def local_container(stack, label, name, network, cmd):
    cid = (
        docker(
            "create",
            "--pull=never",
            "--name",
            name,
            "--label",
            label,
            "--label",
            "com.docker.compose.project=" + network,
            "--network",
            network,
            "--read-only",
            "--security-opt=no-new-privileges:true",
            "--cap-drop=ALL",
            "--log-driver=local",
            "--log-opt=max-size=1m",
            "--log-opt=max-file=2",
            "--pids-limit=384",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,nodev,size=160m,mode=1777",
            *cmd,
        )
        .stdout.decode()
        .strip()
    )
    require(re.fullmatch(r"[a-f0-9]{64}", cid), "Bad temporary container ID")
    stack.callback(docker, "rm", "-f", "-v", cid)
    docker("start", cid)
    info = inspect("inspect", cid)
    require(
        not info["HostConfig"]["PortBindings"]
        and set(info["NetworkSettings"]["Networks"]) == {network}
        and all(m["Type"] in {"volume", "tmpfs"} for m in info["Mounts"]),
        "Unexpected exposure",
    )
    return cid


def storage(stack, name, label):
    require(
        docker("volume", "inspect", name, check=False).returncode, "Storage collision"
    )
    docker(
        "volume",
        "create",
        "--label",
        label,
        "--opt",
        "type=tmpfs",
        "--opt",
        "device=tmpfs",
        "--opt",
        "o=size=192m,nosuid,nodev,uid=1000,gid=1000,mode=0700",
        name,
    )

    def remove():
        meta = inspect("volume", "inspect", name)
        require(
            meta["Labels"][LABEL] == label.split("=")[1]
            and meta["Options"]["type"] == "tmpfs",
            "Refusing to remove unrelated storage",
        )
        docker("volume", "rm", name)

    stack.callback(remove)
    return name


def exercise(stack, arch, reference, network, label):
    data = storage(stack, network + "-data", label)
    workspace = storage(stack, network + "-workspace", label)

    def mount(volume, path):
        return ["--mount", f"type=volume,source={volume},target={path},volume-nocopy"]

    # Shared mounts keep anonymous in-memory data alive across container replacement.
    helper = local_container(
        stack,
        label,
        network + "-fixture",
        network,
        [
            "--network-alias",
            "fixture",
            "--user",
            "1000:1000",
            "--memory=128m",
            "--memory-swap=128m",
            *mount(data, "/keep/data"),
            *mount(workspace, "/keep/workspace"),
            "--entrypoint",
            "python",
            PYTHON,
            "-IB",
            "-c",
            FIXTURE,
        ],
    )
    redis = local_container(
        stack,
        label,
        network + "-redis",
        network,
        [
            "--network-alias",
            "redis",
            "--user",
            "999:999",
            "--memory=128m",
            "--memory-swap=128m",
            "--tmpfs",
            "/data:rw,noexec,nosuid,nodev,size=32m,uid=999,gid=999",
            REDIS,
            "redis-server",
            "--appendonly",
            "yes",
            "--appendfsync",
            "everysec",
        ],
    )
    require(
        docker("exec", redis, "redis-cli", "ping").stdout.strip() == b"PONG",
        "Redis readiness",
    )
    init = """from pathlib import Path
assert all(any(r.split()[4] == folder and ' - tmpfs ' in r for r in Path('/proc/self/mountinfo').read_text().splitlines()) for folder in ['/keep/data','/keep/workspace'])
for root in ('data','workspace'):
    p=Path('/keep') / root / 'fixture.txt'
    assert not p.exists()
    p.write_text('study marker')
"""
    docker("exec", helper, "python", "-IB", "-c", init)

    def call(path, body=None, port=8001, retry=False, expected=200):
        result = docker(
            "exec",
            "-i",
            helper,
            "python",
            "-IB",
            "-c",
            CLIENT,
            "fixture" if port == 8901 else "study",
            str(port),
            path,
            data=json.dumps(body).encode() if body is not None else b"",
            check=False,
        )
        if retry and result.returncode:
            return False
        require(not result.returncode, "Request failed for " + path)
        status, response = json.loads(result.stdout)
        if retry and status != 200:
            return False
        require(status == expected, f"HTTP {status} on {path}")
        require("synthetic-" not in response, "Unmasked provider key")
        return json.loads(response)

    def ready(cid):
        deadline = time.monotonic() + (225 if arch == "arm64" else 85)
        while time.monotonic() < deadline:
            if call("/health/ready", retry=True) and call(
                "/chat", port=3782, retry=True
            ):
                require(call("/chat", port=3782)["html"], "Frontend unavailable")
                return
            require(
                inspect("inspect", cid)["State"]["Running"],
                "Registry service stopped early",
            )
            time.sleep(2)
        raise RuntimeError("Service readiness timeout")

    def catalog():
        return call("/api/settings/catalog")["catalog"]

    def choose(model, invalid=False):
        profile = {
            "id": model,
            "binding": "openai",
            "name": model,
            "base_url": "http://fixture:8901/v1",
            "api_key": "synthetic-rejected" if invalid else "synthetic-" + model,
            "models": [{"id": model, "model": model, "name": model}],
        }
        call(
            "/api/settings/apply/provider",
            {
                "service": "llm",
                "activate": True,
                "active_model_id": model,
                "profile": profile,
            },
        )
        current = catalog()["services"]["llm"]
        require(
            current["active_profile_id"] == model
            and current["active_model_id"] == model,
            "Selection did not persist",
        )

    seen = []

    def reply(cid, model):
        docker("exec", cid, "python", "-B", "-c", TURN, model)
        seen.append(model)
        require(
            call("/checks", port=8901) == seen,
            "Provider delivery count or selection changed",
        )

    for sequence in (1, 2):
        reserve()
        with ExitStack() as app:
            cid = local_container(
                app,
                label,
                network + "-api",
                network,
                [
                    "--platform",
                    "linux/" + arch,
                    "--network-alias",
                    "study",
                    "--user",
                    "1000:1000",
                    "--memory=3g",
                    "--memory-swap=3g",
                    "--tmpfs",
                    "/home/deeptutor:rw,noexec,nosuid,nodev,size=96m,uid=1000,gid=1000",
                    "--tmpfs",
                    "/app/web/.next/cache:rw,noexec,nosuid,nodev,size=64m,uid=1000,gid=1000",
                    *mount(data, "/app/data"),
                    *mount(workspace, "/workspace"),
                    "-e",
                    "DEEPTUTOR_WORKSPACE_ROOT=/workspace",
                    "-e",
                    "DEEPTUTOR_WORKSPACE_ALLOWED_ROOTS=/workspace",
                    "-e",
                    "NEXT_TELEMETRY_DISABLED=1",
                    "-e",
                    "OMP_NUM_THREADS=1",
                    "-e",
                    "OPENBLAS_NUM_THREADS=1",
                    reference,
                ],
            )
            require(
                inspect("inspect", cid)["Image"] == IMAGES[arch], "Unexpected image"
            )
            ready(cid)
            if sequence == 1:
                print(
                    "PASS",
                    arch,
                    "registry frontend, API and Redis on isolated network",
                    flush=True,
                )
                initial = catalog()
                choose("study-a")
                reply(cid, "study-a")
                saved = catalog()
                print(
                    "PASS",
                    arch,
                    "saved selection, redaction and native model operation",
                    flush=True,
                )
                docker("restart", "-t", "15", cid)
                ready(cid)
                require(catalog() == saved, "Restart changed catalog")
                reply(cid, "study-a")
                choose("study-b")
                reply(cid, "study-b")
                saved = catalog()
                print("PASS", arch, "restart and second provider selection", flush=True)
                call(
                    "/api/settings/apply/provider",
                    {"service": "llm", "profile": {}},
                    expected=400,
                )
                require(catalog() == saved, "Invalid edit changed catalog")
                choose("study-b", invalid=True)
                reply(cid, "rejected-study-b")
                choose("study-b")
                reply(cid, "study-b")
                require(
                    catalog() == saved, "Credential recovery changed public settings"
                )
                print(
                    "PASS",
                    arch,
                    "invalid save, rejected credential and recovery on the same model",
                    flush=True,
                )
            else:
                require(catalog() == saved, "Recreation changed catalog")
                reply(cid, "study-b")
                choose("study-a")
                reply(cid, "study-a")
                require(
                    all(
                        catalog()["services"][k] == v
                        for k, v in initial["services"].items()
                        if k != "llm"
                    ),
                    "Unrelated settings changed",
                )
                docker(
                    "exec",
                    cid,
                    "python",
                    "-IB",
                    "-c",
                    "from pathlib import Path; assert all(Path(d,'fixture.txt').read_text()=='study marker' for d in ('/app/data','/workspace'))",
                )
                print(
                    "PASS",
                    arch,
                    "recreation, return to first provider and saved workspace bytes",
                    flush=True,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=IMAGES)
    arch = parser.parse_args().arch
    reserve()
    require(
        not any(os.environ.get(k) for k in ("DOCKER_HOST", "DOCKER_CONTEXT")),
        "Use local Desktop",
    )
    endpoint = inspect("context", "inspect")["Endpoints"]["docker"]["Host"]
    require(
        endpoint
        in (
            "npipe:////./pipe/dockerDesktopLinuxEngine",
            "npipe:////./pipe/docker_engine",
            "unix:///var/run/docker.sock",
        ),
        "Local engine required",
    )
    require(
        docker("info", "--format", "{{.OperatingSystem}}").stdout.strip()
        == b"Docker Desktop",
        "Local Docker Desktop required",
    )
    reference = "ghcr.io/hkuds/deeptutor@" + IMAGES[arch]
    image = inspect("image", "inspect", reference)
    require(
        image["Architecture"] == arch
        and image["Os"] == "linux"
        and reference in image["RepoDigests"],
        "Review registry pin",
    )
    before = owner()
    run = secrets.token_hex(6)
    network = "camus-registry-" + run
    label = LABEL + "=" + run
    try:
        with ExitStack() as stack:
            nid = (
                docker("network", "create", "--internal", "--label", label, network)
                .stdout.decode()
                .strip()
            )
            require(re.fullmatch(r"[a-f0-9]{64}", nid), "Unexpected network ID")
            stack.callback(docker, "network", "rm", nid)
            require(
                inspect("network", "inspect", nid)["Internal"],
                "Unexpected network configuration",
            )
            exercise(stack, arch, reference, network, label)
    finally:
        require(before == owner(), "Owner containers changed")
        for group in ("container", "volume", "network"):
            require(
                not docker(
                    group,
                    "ls",
                    *(["-a"] if group == "container" else []),
                    "-q",
                    "--filter",
                    "label=" + label,
                ).stdout.strip(),
                "Fixture cleanup",
            )
        reserve()
    print("PASS", arch, "isolated resources removed, owner inventory unchanged")


if __name__ == "__main__":
    main()
