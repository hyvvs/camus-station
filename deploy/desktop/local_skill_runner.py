"""Opt-in development host only. Never mount a Docker socket in the app.

Only the two fixed entrypoints below consume data, on stdin after the container
configuration has been checked. No package argument becomes a command or path.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time

IMAGES = {
    "run.py": "python@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1",
    "run.mjs": "node@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb",
}
LIMIT = 128 * 1024
MEMORY = 128 * 1024 * 1024
SECONDS = 10

# Landlock on the pinned Linux amd64 platform. With EXECUTE handled and no
# allowed paths, the running interpreter cannot start another executable.
PYTHON = """
import ctypes, json, os, sys
lib = ctypes.CDLL(None)
rules = ctypes.c_uint64(1)
fd = lib.syscall(444, ctypes.byref(rules), ctypes.sizeof(rules), 0)
if fd < 0 or lib.prctl(38,1,0,0,0) or lib.syscall(446,fd,0):
    sys.exit(125)
os.close(fd)
value = json.load(sys.stdin)
scope = {'__name__':'__main__', 'text':value['text'], 'saved':value['saved']}
exec(compile(value['source'], 'run.py', 'exec'), scope)
"""
JAVASCRIPT = """
if (!process.permission || ['child','worker','addons','fs.read','fs.write'].some(k=>process.permission.has(k))) process.exit(125);
let body = '';
process.stdin.setEncoding('utf8');
for await (const chunk of process.stdin) body += chunk;
const {source,text,saved}=JSON.parse(body);
Object.assign(globalThis,{text,saved});
await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
"""


class ContainerError(Exception):
    """Fixed status only. Never forward a program traceback or raw Docker output."""


class LocalSkillRunner:
    def __init__(self):
        self.binary = shutil.which("docker")
        if not self.binary:
            raise ContainerError("unavailable")
        # Never inherit a remote Docker context, custom registry credentials
        # or a provider environment into a job. Use a standard local pipe.
        if os.name == "nt":
            endpoint = "npipe:////./pipe/dockerDesktopLinuxEngine"
        else:
            endpoint = "unix:///var/run/docker.sock"
        self.command = [self.binary, "--host", endpoint]
        self.env = {k: os.environ[k] for k in ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP") if k in os.environ}
        self.busy = threading.Lock()
        self.closed = False

    def _docker(self, *args):
        try:
            return subprocess.run([*self.command,*args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, env=self.env, timeout=6, check=True).stdout
        except (OSError, subprocess.SubprocessError):
            raise ContainerError("unavailable") from None

    def _create(self, entry, name):
        image = IMAGES[entry]
        interpreter = (["/usr/local/bin/python","-ISB","-c",PYTHON] if entry=="run.py" else
                       ["/usr/local/bin/node","--permission","--no-addons","--input-type=module","-e",JAVASCRIPT])
        data = self._docker("create","--rm","--interactive","--pull=never","--platform=linux/amd64","--name",name,
            "--label","camus.local-trial=true","--user=65534:65534","--network=none",
            "--ipc=none","--cgroupns=private","--read-only","--cap-drop=ALL",
            "--security-opt=no-new-privileges","--pids-limit=32","--memory=128m",
            "--memory-swap=128m","--cpus=1","--ulimit","core=0:0","--ulimit","nofile=64:64",
            "--log-driver=none","--no-healthcheck","--workdir=/","--entrypoint=/usr/bin/env",
            image,"-i","/usr/bin/timeout","-s","KILL",str(SECONDS),*interpreter)
        cid = data.decode("ascii").strip()
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise ContainerError("unavailable")
        return cid

    def _verify(self, cid, entry):
        image, = json.loads(self._docker("image","inspect",IMAGES[entry]))
        row, = json.loads(self._docker("container","inspect",cid))
        if (image["Os"] != "linux" or image["Architecture"] != "amd64" or
                IMAGES[entry] not in image["RepoDigests"] or row["Image"] != image["Id"]):
            raise ContainerError("unavailable")
        host, config = row["HostConfig"], row["Config"]
        if not (row["Id"] == cid and config["Image"] == IMAGES[entry] and
                row["State"]["Status"] == "created" and not row["Mounts"] and not host.get("Binds") and
                not host.get("Devices") and config["User"] == "65534:65534" and
                host["AutoRemove"] and host["ReadonlyRootfs"] and not host["Privileged"] and
                host["NetworkMode"] == "none" and host["IpcMode"] == "none" and
                host["PidMode"] in ("","private") and host["CapDrop"] == ["ALL"] and
                not host.get("CapAdd") and "no-new-privileges" in host["SecurityOpt"] and
                host["Memory"] == host["MemorySwap"] == MEMORY and host["PidsLimit"] == 32 and
                host["NanoCpus"] == 1000000000 and host["LogConfig"]["Type"] == "none"):
            raise ContainerError("unavailable")

    def __call__(self, entry, source, text, saved, stopped, handoff):
        if entry not in IMAGES or not self.busy.acquire(False):
            raise ContainerError("unavailable")
        try:
            if self.closed:
                raise ContainerError("unavailable")
            return self._isolated(entry, source, text, saved, stopped, handoff)
        finally:
            self.busy.release()

    def _isolated(self, entry, source, text, saved, stopped, handoff):
        if stopped.is_set():
            raise ContainerError("cancelled")
        if not all(isinstance(s,str) and len(s.encode()) <= LIMIT for s in (source,text,saved or "")):
            raise ContainerError("limit")
        packet = json.dumps(dict(source=source,text=text,saved=saved),ensure_ascii=False).encode()
        name = "camus-local-skill-" + secrets.token_hex(16)
        cid = None
        process = None
        threads = []
        output = bytearray()
        overflow = threading.Event()
        failed = threading.Event()

        def feed():
            try:
                with process.stdin as stream:
                    stream.write(packet)
            except (OSError, ValueError):
                failed.set()

        def drain():
            try:
                with process.stdout as stream:
                    while block := stream.read1(8192):
                        if len(block) + len(output) > LIMIT:
                            overflow.set()
                            return
                        output.extend(block)
            except (OSError, ValueError):
                failed.set()

        try:
            cid = self._create(entry, name)
            self._verify(cid, entry)
            handoff()
            if stopped.is_set():
                raise ContainerError("cancelled")
            deadline = time.monotonic() + SECONDS
            process = subprocess.Popen([*self.command,"start","--attach","--interactive",cid],
                env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            threads = [threading.Thread(target=target,daemon=True) for target in (feed,drain)]
            for thread in threads:
                thread.start()
            while process.poll() is None or any(t.is_alive() for t in threads):
                if overflow.is_set() or time.monotonic() >= deadline:
                    raise ContainerError("limit")
                if stopped.wait(.025):
                    raise ContainerError("cancelled")
            if overflow.is_set() or process.returncode == 137:
                raise ContainerError("limit")
            if failed.is_set() or process.returncode:
                raise ContainerError("failed")
            return output.decode("utf-8")
        except (OSError, ValueError, KeyError, TypeError):
            raise ContainerError("failed") from None
        finally:
            # Remove only this invocation's container. Docker also auto-removes
            # after /usr/bin/timeout, including when the client disconnects.
            try:
                target = cid or name
                if cid is None:
                    # An interrupted create might have succeeded. Confirm ownership.
                    found = self._docker("ps","-aq","--no-trunc","--filter","name=^/"+name+"$",
                                         "--filter","label=camus.local-trial=true").decode().strip()
                    target = found if re.fullmatch("[0-9a-f]{64}", found) else None
                if target:
                    # An auto-remove can already be in progress on overflow.
                    # Confirm disappearance even when the attach process exited.
                    for attempt in range(12):
                        if not self._docker("ps","-aq","--filter","id="+target).strip():
                            break
                        if attempt == 0:
                            try:
                                self._docker("rm","-f",target)
                            except ContainerError:
                                pass
                        time.sleep(.1)
                    else:
                        raise ContainerError("cleanup")
            except ContainerError:
                self.closed = True
                raise ContainerError("cleanup") from None
            finally:
                if process is not None and process.poll() is None:
                    process.kill()
                    process.wait(timeout=3)
                for thread in threads:
                    thread.join(timeout=1)
