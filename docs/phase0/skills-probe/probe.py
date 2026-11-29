import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import Request, urlopen

ROOT = Path("/workspace/outputs")
ROOT.mkdir(exist_ok=True)
home = ROOT / "home"
home.mkdir(exist_ok=True)
am_home = ROOT / "am-data"
am_home.mkdir(exist_ok=True)
env = {"HOME": str(home), "AM_HOME": str(am_home), "AM_NO_UPDATE_CHECK": "1", "TMPDIR": "/tmp"}
print("uid:", os.getuid(), "root mount read-only:", not os.access("/", os.W_OK), flush=True)
print("routing table:", Path("/proc/net/route").read_text().strip(), flush=True)
try:
    socket.create_connection(("192.0.2.1", 443), timeout=2).close()
    raise AssertionError("network was reachable")
except OSError as exc:
    print("network probe denied:", type(exc).__name__, str(exc), flush=True)
try:
    Path("/skill/probe-write").write_text("no")
    raise AssertionError("skill directory was writable")
except OSError as exc:
    print("skill write denied:", str(exc), flush=True)
server = subprocess.Popen([sys.executable, "/runner/server.py"])
try:
    for _ in range(50):
        try:
            with urlopen("http://127.0.0.1:8900/health", timeout=1) as response:
                print("runner /health:", response.status, response.read().decode(), flush=True)
                break
        except OSError:
            time.sleep(.1)
    else:
        raise RuntimeError("runner unavailable")

    def run(label, argv, mem=512):
        body = {"command": "argv invocation", "argv": argv, "workdir": str(ROOT), "env": env,
                "mounts": [], "limits": {"timeout_s": 30, "memory_mb": mem, "cpu_seconds": 30, "max_output_chars": 4000}}
        req = Request("http://127.0.0.1:8900/exec", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=40) as response:
            data = json.load(response)
        print(label, json.dumps(data, ensure_ascii=False), flush=True)
        return data

    # The default address-space cap may prevent a modern V8 process from starting.
    result = run("default 512 MiB / node --version", ["node", "--version"])
    if result["exit_code"] != 0 or result["error"]:
        raise RuntimeError("Node failed under runner limits")
    assert int(result["stdout"].strip().lstrip("v").split(".")[0]) >= 20
    script = "/skill/am.mjs"
    for mem in (4096,):
        result = run(f"{mem} MiB address-space cap / am config set update_check false", ["node", "--disable-wasm-trap-handler", script, "config", "set", "update_check", "false"], mem)
        if result["exit_code"] == 0 and not result["error"]:
            break
    else:
        raise RuntimeError("Node CLI failed at all tested address-space caps")
    for args in (["config", "set", "update_check", "false"], ["config", "set", "open", "off"], ["config", "get", "update_check"], ["config", "get", "open"]):
        result = run("am " + " ".join(args), ["node", "--disable-wasm-trap-handler", script, *args], mem)
        assert result["exit_code"] == 0 and not result["error"], result
    draft = ROOT / "draft.md"
    draft.write_text("---\ntitle: Offline skills smoke\nlang: en\n---\n## A How it works\n```flow\nDraft -> Runner: render\nRunner -> Page: HTML\n```\n## B Result\nA page explains the flow.\n", encoding="utf-8")
    for render_mem in (mem, 2048, 4096):
        result = run(f"{render_mem} MiB address-space cap / am render --no-open", ["node", "--disable-wasm-trap-handler", script, "render", str(draft), "--no-open", "-o", str(ROOT / "page.html")], render_mem)
        if result["exit_code"] == 0 and not result["error"]:
            break
    assert result["exit_code"] == 0 and not result["error"], result
    page = ROOT / "page.html"
    assert page.is_file() and page.stat().st_size > 1000
    print("OUTPUT", page, page.stat().st_size, "bytes", flush=True)
finally:
    server.terminate()
    server.wait(timeout=5)
